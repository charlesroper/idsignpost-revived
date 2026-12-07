"""Async HTTP liveness checks, redirect analysis, and page metadata extraction."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import inspect
import re
from urllib.parse import parse_qs, urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag

from idsignpost.models import LinkState
from idsignpost.urls import clean_host, host_matches, sanitize_url, urls_equal

MAX_HTML_BYTES = 16 * 1024
SNIPPET_CHARS = 800
MAX_REDIRECTS = 10
DEFAULT_TIMEOUT = 10.0
OFFLINE_MIN_CHECKS = 10

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
BROWSER_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9",
}
PLAIN_HEADERS = {"User-Agent": USER_AGENT}

BROKEN_CODES = frozenset({404, 410})
BLOCKED_CODES = frozenset({400, 401, 403, 405, 451})
TRANSIENT_CODES = frozenset({429, 500, 502, 503, 504})
RETRY_CODES = frozenset({400, 403})

SOFT_404_PHRASES = ("404", "not found", "page not found", "error", "expired")
EXPLICIT_SOFT_404_PHRASES = ("404 not found", "page not found", "error 404")
_STANDALONE_404 = re.compile(r"\b404\b")
GENERIC_HUBS = frozenset(
    {
        "/shop",
        "/shop/publications",
        "/product-category",
        "/resources",
        "/search",
        "/category",
    }
)
LOGIN_PHRASES = ("login", "signin", "register", "subscribe", "consent", "cookie")
AUTH_HOSTS = ("accounts.google.com", "login.microsoftonline.com")
AUTH_PATH_PREFIXES = ("/v3/signin", "/servicelogin", "/login", "/signin")
YOUTUBE_HOSTS = ("youtube.com", "youtu.be")
YOUTUBE_OEMBED_URL = "https://www.youtube.com/oembed"
YOUTUBE_VIDEO_PREFIXES = ("/shorts/", "/live/", "/embed/")


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Outcome of one URL check, shaped for the URL cache tier."""

    status: str
    state: LinkState
    resolved_url: str | None = None
    is_suspicious_redirect: bool = False
    page_title: str | None = None
    page_h1: str | None = None
    page_snippet: str | None = None
    cacheable: bool = True


def _classify_code(code: int) -> tuple[LinkState, bool]:
    if 200 <= code < 400:
        return "ok", True
    if code in BROKEN_CODES:
        return "broken", True
    if code in BLOCKED_CODES:
        return "blocked", True
    if code in TRANSIENT_CODES:
        return "blocked", False
    if 400 <= code < 500:
        return "blocked", True
    return "blocked", False


def _text(node: Tag | None) -> str | None:
    if node is None:
        return None
    text = " ".join(node.get_text(" ", strip=True).split())
    return text or None


def parse_page(body: bytes) -> tuple[str | None, str | None, str | None]:
    """Extract the page title, first heading, and leading text from HTML bytes."""
    if not body:
        return None, None, None
    soup = BeautifulSoup(body, "html.parser")
    title = _text(soup.find("title"))
    h1 = _text(soup.find("h1"))
    node = soup.find("main") or soup.find("article") or soup.body
    if node is not None:
        for tag in node.find_all(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
    text = _text(node) if node is not None else None
    return title, h1, text[:SNIPPET_CHARS] if text else None


class _BlockedURLError(Exception):
    """Raised when a URL fails the configured validation hook."""


class HTTPChecker:
    """Run bounded streaming checks and flag suspicious redirects."""

    def __init__(
        self,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        client: httpx.AsyncClient | None = None,
        url_validator: Callable[[str], bool | Awaitable[bool]] | None = None,
    ) -> None:
        self.timeout = timeout
        self._client = client
        self._url_validator = url_validator
        self.checks = 0
        self.network_failures = 0
        self.responses_seen = 0

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=False,
                max_redirects=MAX_REDIRECTS,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def should_abort(self) -> bool:
        """Detect a run where every check failed at the network level."""
        return (
            self.checks >= OFFLINE_MIN_CHECKS
            and self.responses_seen == 0
            and self.network_failures >= self.checks
        )

    async def check(self, url: str, *, entry_title: str | None = None) -> CheckResult:
        """Check one URL and classify the outcome."""
        self.checks += 1
        try:
            response, body = await self._streaming_get(url, BROWSER_HEADERS)
            if response.status_code in RETRY_CODES:
                response, body = await self._plain_get(url)
        except (_BlockedURLError, OSError, httpx.HTTPError, httpx.InvalidURL) as exc:
            return self._from_exception(exc)

        code = response.status_code
        if 200 <= code < 300 or 400 <= code < 500:
            self.responses_seen += 1

        state, cacheable = _classify_code(code)
        final_url = sanitize_url(str(response.url))
        resolved_url = None if urls_equal(url, final_url) else final_url
        page_title, page_h1, page_snippet = parse_page(body)
        if resolved_url is not None and is_auth_wall_redirect(url, final_url):
            return CheckResult(
                status="redirect_mismatch",
                state="broken",
                resolved_url=resolved_url,
                is_suspicious_redirect=True,
                page_title=page_title,
                page_h1=page_h1,
                page_snippet=page_snippet,
                cacheable=True,
            )
        if resolved_url is not None:
            suspicious = _is_suspicious(url, final_url, page_title, entry_title)
        elif state == "ok":
            suspicious = _has_soft_404(f"{page_title or ''} {page_h1 or ''}")
        else:
            suspicious = False
        result = CheckResult(
            status=str(code),
            state=state,
            resolved_url=resolved_url,
            is_suspicious_redirect=suspicious,
            page_title=page_title,
            page_h1=page_h1,
            page_snippet=page_snippet,
            cacheable=cacheable,
        )
        target_url = resolved_url or url
        if result.state == "ok" and is_youtube_video_url(target_url):
            return await self._check_youtube(target_url, result)
        return result

    async def _check_youtube(self, url: str, result: CheckResult) -> CheckResult:
        """Verify YouTube video availability and extract title via oEmbed."""
        try:
            response, _ = await self._get_following_safe_redirects(
                YOUTUBE_OEMBED_URL,
                headers=PLAIN_HEADERS,
                params={"url": url, "format": "json"},
            )
        except (_BlockedURLError, OSError, httpx.HTTPError, httpx.InvalidURL) as exc:
            return self._from_exception(
                exc,
                resolved_url=result.resolved_url,
                uncacheable_http_errors=True,
            )

        if response.status_code in BROKEN_CODES or response.status_code == 400:
            return CheckResult(
                status="404",
                state="broken",
                resolved_url=result.resolved_url,
                cacheable=True,
            )
        if response.status_code in TRANSIENT_CODES or response.status_code >= 500:
            return CheckResult(
                status=str(response.status_code),
                state="blocked",
                resolved_url=result.resolved_url,
                cacheable=False,
            )
        if response.status_code != 200:
            return result

        try:
            payload = response.json()
        except ValueError:
            return result
        if not isinstance(payload, dict):
            return result

        title = payload.get("title")
        author = payload.get("author_name")
        page_title = (
            title.strip()
            if isinstance(title, str) and title.strip()
            else result.page_title
        )
        snippet_author = (
            author.strip() if isinstance(author, str) and author.strip() else None
        )
        snippet = (
            f"{page_title} by {snippet_author}"
            if page_title and snippet_author
            else page_title or result.page_snippet
        )
        return CheckResult(
            status=result.status,
            state=result.state,
            resolved_url=result.resolved_url,
            is_suspicious_redirect=result.is_suspicious_redirect,
            page_title=page_title,
            page_h1=result.page_h1,
            page_snippet=snippet,
            cacheable=result.cacheable,
        )

    def _from_exception(
        self,
        exc: _BlockedURLError | OSError | httpx.HTTPError | httpx.InvalidURL,
        *,
        resolved_url: str | None = None,
        uncacheable_http_errors: bool = False,
    ) -> CheckResult:
        if isinstance(exc, _BlockedURLError):
            return CheckResult("invalid_url", "broken", resolved_url=resolved_url)
        if isinstance(exc, httpx.TimeoutException):
            self.network_failures += 1
            return CheckResult(
                "timeout",
                "blocked",
                resolved_url=resolved_url,
                cacheable=False,
            )
        if isinstance(exc, (OSError, httpx.ConnectError)):
            self.network_failures += 1
            return CheckResult(
                "connect_error",
                "broken",
                resolved_url=resolved_url,
                cacheable=False,
            )
        cacheable = not uncacheable_http_errors
        if isinstance(exc, httpx.TooManyRedirects):
            return CheckResult(
                "too_many_redirects",
                "broken",
                resolved_url=resolved_url,
                cacheable=cacheable,
            )
        if isinstance(exc, httpx.RemoteProtocolError):
            return CheckResult(
                "protocol_error",
                "broken",
                resolved_url=resolved_url,
                cacheable=cacheable,
            )
        if isinstance(exc, httpx.InvalidURL):
            return CheckResult(
                "invalid_url",
                "broken",
                resolved_url=resolved_url,
                cacheable=cacheable,
            )
        return CheckResult(
            "http_error",
            "blocked",
            resolved_url=resolved_url,
            cacheable=False,
        )

    async def _validate_url(self, url: str) -> bool:
        if self._url_validator is None:
            return True
        verdict = self._url_validator(url)
        if inspect.isawaitable(verdict):
            return bool(await verdict)
        return bool(verdict)

    async def _get_following_safe_redirects(
        self,
        url: str,
        *,
        headers: dict[str, str],
        params: dict[str, str] | None = None,
        read_html: bool = False,
    ) -> tuple[httpx.Response, bytes]:
        current_url = url
        current_params = params
        for redirects in range(MAX_REDIRECTS + 1):
            if not await self._validate_url(current_url):
                raise _BlockedURLError(current_url)
            async with self.client.stream(
                "GET",
                current_url,
                headers=headers,
                params=current_params,
                follow_redirects=False,
            ) as response:
                if not response.has_redirect_location:
                    body = (
                        await self._read_html(response)
                        if read_html
                        else await response.aread()
                    )
                    return response, body
                if redirects >= MAX_REDIRECTS:
                    raise httpx.TooManyRedirects(
                        "Exceeded maximum allowed redirects",
                        request=response.request,
                    )
                current_url = urljoin(str(response.url), response.headers["location"])
                current_params = None
        raise AssertionError("unreachable")

    async def _streaming_get(
        self, url: str, headers: dict[str, str]
    ) -> tuple[httpx.Response, bytes]:
        return await self._get_following_safe_redirects(
            url, headers=headers, read_html=True
        )

    async def _plain_get(self, url: str) -> tuple[httpx.Response, bytes]:
        return await self._streaming_get(url, PLAIN_HEADERS)

    @staticmethod
    async def _read_html(response: httpx.Response) -> bytes:
        content_type = response.headers.get("content-type", "").lower()
        if "text/html" not in content_type:
            return b""
        chunks: list[bytes] = []
        size = 0
        async for chunk in response.aiter_bytes():
            chunks.append(chunk)
            size += len(chunk)
            if size >= MAX_HTML_BYTES:
                break
        return b"".join(chunks)[:MAX_HTML_BYTES]


def is_youtube_video_url(url: str) -> bool:
    """Return True when a URL points to a YouTube video page or shortlink."""
    if not host_matches(url, YOUTUBE_HOSTS):
        return False
    parsed = urlsplit(url)
    path = parsed.path or "/"
    if host_matches(url, ("youtu.be",)):
        return len(path.strip("/")) > 0
    if path == "/watch":
        return bool(parse_qs(parsed.query).get("v"))
    return any(
        path.startswith(prefix) and len(path) > len(prefix)
        for prefix in YOUTUBE_VIDEO_PREFIXES
    )


def _matches_auth_host(url: str) -> bool:
    return host_matches(url, AUTH_HOSTS)


def _matches_auth_path(url: str) -> bool:
    path = (urlsplit(url).path or "/").lower()
    return any(path.startswith(prefix) for prefix in AUTH_PATH_PREFIXES)


def is_auth_wall_url(url: str) -> bool:
    """Return True when a URL points at a known authentication host or endpoint."""
    return _matches_auth_host(url) or _matches_auth_path(url)


def is_auth_wall_redirect(original_url: str, final_url: str) -> bool:
    """Return True when a redirect lands on a known auth host or login endpoint."""
    if _matches_auth_host(final_url):
        return True
    if _matches_auth_host(original_url):
        return False
    original_path = (urlsplit(original_url).path or "/").lower()
    final_path = (urlsplit(final_url).path or "/").lower()
    return any(
        final_path.startswith(prefix) and not original_path.startswith(prefix)
        for prefix in AUTH_PATH_PREFIXES
    )


def is_explicit_soft_404(title: str | None, h1: str | None = None) -> bool:
    """Return True only when page title or heading carries an explicit 404 message."""
    text = f"{title or ''} {h1 or ''}".lower()
    return any(phrase in text for phrase in EXPLICIT_SOFT_404_PHRASES) or bool(
        _STANDALONE_404.search(text)
    )


def _has_soft_404(text: str) -> bool:
    """Return True when text contains a known soft-404 indicator phrase."""
    lowered = text.lower()
    return any(phrase in lowered for phrase in SOFT_404_PHRASES)


def is_same_host_root_redirect(original_url: str, final_url: str) -> bool:
    """Return True when a non-root URL redirects to the root of the same host."""
    return (
        urlsplit(original_url).path not in {"", "/"}
        and urlsplit(final_url).path in {"", "/"}
        and clean_host(original_url) == clean_host(final_url)
    )


def _is_suspicious(
    original_url: str,
    final_url: str,
    page_title: str | None,
    entry_title: str | None,
) -> bool:
    final_path = urlsplit(final_url).path or "/"

    if clean_host(original_url) != clean_host(final_url):
        return True
    if is_same_host_root_redirect(original_url, final_url):
        return True

    haystack = f"{final_path} {page_title or ''}".lower()
    if _has_soft_404(haystack):
        return True
    if entry_title and final_path.rstrip("/").lower() in GENERIC_HUBS:
        return True
    return any(phrase in haystack for phrase in LOGIN_PHRASES)
