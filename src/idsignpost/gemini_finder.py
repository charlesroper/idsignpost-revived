"""Gemini-backed redirect verification and grounded alternative discovery."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from urllib.parse import urlsplit

from idsignpost.cost import GeminiOperation, SessionCostTracker
from idsignpost.models import CatalogEntry
from idsignpost.urls import host_matches

DEFAULT_MODEL = "gemini-3.1-flash-lite"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MIN_PROBABILITY = 0.40
MAX_ATTEMPTS = 4
BACKOFF = (1.0, 2.0, 4.0)
IMAGE_URL = re.compile(
    r"\.(?:jpe?g|png|gif|webp|svg|bmp|tiff?)(?:$|[?&#])", re.IGNORECASE
)

BLOCKED_HOSTS = (
    "fscbiodiversity.uk",
    "tombio.uk",
    "archive.org",
    "web.archive.org",
    "ebay.co.uk",
    "ebay.com",
    "zvab.com",
    "scribd.com",
    "amazon.co.uk",
    "amazon.com",
    "abebooks.co.uk",
    "abebooks.com",
    "alibris.co.uk",
    "alibris.com",
    "waterstones.com",
    "foyles.co.uk",
    "blackwells.co.uk",
    "wordery.com",
    "bookshop.org",
)

_DISCOVERY_INTRO = (
    "Verify using Google Search where the exact page hosting or offering this "
    "identification guide is located online right now ({current_date}). "
    "Return at most three candidate URLs from today's Google Search results, "
    "most likely first, each with a confidence probability between 0 and 1 and "
    "one concise, impersonal third-person sentence explaining what this page "
    "offers and why it replaces the broken link (state where it moved or how it "
    "relates to the original, without repeating the title or author, and never "
    "address the reader with 'we' or 'you').\n"
    "Do not suggest a site homepage (unless it is a dedicated standalone "
    "resource website), a search page, or a general category page.\n"
)
_DISCOVERY_FIELDS = (
    "Do not return general retail marketplaces or blocked hosts: "
    f"{', '.join(BLOCKED_HOSTS)}.\n"
    "Title: {title}\n"
    "Authors: {authors}\n"
    "Description: {description}\n"
    "Available as: {available_as}\n"
    "Keywords: {keywords}\n"
    "{link_label}: {web_link}"
)
DISCOVERY_PROMPT = (
    _DISCOVERY_INTRO
    + "Do not run site: search queries against the broken link's dead host "
    "({broken_host}); you may still find known migrated destinations without "
    "probing that dead host.\n" + _DISCOVERY_FIELDS
)
GENERIC_PAGE_DISCOVERY_PROMPT = (
    _DISCOVERY_INTRO
    + "The original link lands on a generic page on {broken_host}; search "
    "{broken_host} or partner hosts to find the specific guide page itself.\n"
    + _DISCOVERY_FIELDS
)

EXTRACTION_PROMPT = (
    "Extract the candidate replacement URLs recommended in the search notes below.\n"
    "Only include URLs explicitly recommended as live replacements in the notes "
    "(never invent URLs, and ignore any broken or excluded URLs mentioned only as inactive).\n"
    "Search notes:\n{notes}\n"
    'Reply as JSON: {{"candidates": [{{"url": "...", "probability": 0.0, '
    '"reasoning": "one concise, impersonal third-person sentence explaining '
    "what the page offers and why it replaces the broken link, without "
    'repeating the title or author or using we/you"}}]}}.\n'
    "Use a probability between 0 and 1 for each candidate."
)


@dataclass(frozen=True, slots=True)
class Candidate:
    url: str
    probability: float
    reasoning: str | None = None


@dataclass(frozen=True, slots=True)
class RedirectVerdict:
    is_match: bool
    reasoning: str | None = None
    alternative_reasoning: str | None = None


@dataclass(frozen=True, slots=True)
class Alternative:
    url: str
    probability: float
    reasoning: str | None = None


@dataclass(frozen=True, slots=True)
class DiscoveryOutcome:
    """Result of an alternative search, flagging transient failures."""

    alternative: Alternative | None = None
    transient: bool = False
    confirmed: bool = False
    note: str | None = None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    """Text and usage metadata returned by one model generation call."""

    text: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    thinking_tokens: int = 0
    tool_use_prompt_tokens: int = 0
    search_queries: int = 0


class Generator(Protocol):
    async def generate(
        self,
        prompt: str,
        *,
        model: str,
        json_mode: bool,
        search: bool,
        thinking_budget: int | None = None,
        thinking_level: str | None = None,
    ) -> GenerationResult: ...


class _GenAIGenerator:
    """Google GenAI SDK adapter producing GenerationResult payloads."""

    def __init__(self, *, api_key: str | None = None, client: Any = None) -> None:
        if client is not None:
            self._client = client
            return
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required for Gemini lookups")
        from google import genai

        self._client = genai.Client(api_key=api_key)

    @staticmethod
    def _config(
        json_mode: bool,
        search: bool = False,
        thinking_budget: int | None = None,
        thinking_level: str | None = None,
    ) -> Any:
        from google.genai import types

        options: dict[str, Any] = {
            "temperature": 0.2,
        }
        if search:
            options["tools"] = [types.Tool(google_search=types.GoogleSearch())]
        if json_mode and not search:
            options["response_mime_type"] = "application/json"
        if thinking_budget is not None and thinking_level is not None:
            raise ValueError("pass thinking_budget or thinking_level, not both")
        if thinking_budget is not None:
            options["thinking_config"] = types.ThinkingConfig(
                thinking_budget=thinking_budget
            )
        if thinking_level is not None:
            options["thinking_config"] = types.ThinkingConfig(
                thinking_level=types.ThinkingLevel(thinking_level.upper())
            )
        return types.GenerateContentConfig(**options)

    async def generate(
        self,
        prompt: str,
        *,
        model: str,
        json_mode: bool,
        search: bool,
        thinking_budget: int | None = None,
        thinking_level: str | None = None,
    ) -> GenerationResult:
        response = await self._client.aio.models.generate_content(
            model=model,
            contents=prompt,
            config=self._config(
                json_mode,
                search=search,
                thinking_budget=thinking_budget,
                thinking_level=thinking_level,
            ),
        )
        text = getattr(response, "text", "") or ""
        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = getattr(usage, "prompt_token_count", 0) or 0
        output_tokens = getattr(usage, "candidates_token_count", 0) or 0
        cached_tokens = getattr(usage, "cached_content_token_count", 0) or 0
        thinking_tokens = getattr(usage, "thoughts_token_count", 0) or 0
        tool_use_prompt_tokens = getattr(usage, "tool_use_prompt_token_count", 0) or 0

        search_queries = 0
        if search:
            candidates = getattr(response, "candidates", None)
            if candidates and len(candidates) > 0:
                first = candidates[0]
                grounding = getattr(first, "grounding_metadata", None)
                web_queries = getattr(grounding, "web_search_queries", None)
                if web_queries and isinstance(web_queries, list):
                    search_queries = len(web_queries)

        return GenerationResult(
            text=text,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            cached_tokens=cached_tokens,
            thinking_tokens=thinking_tokens,
            tool_use_prompt_tokens=tool_use_prompt_tokens,
            search_queries=search_queries,
        )


def is_blocked_host(url: str) -> bool:
    """Match blocked hosts by exact host or dot-suffix, never substring."""
    return host_matches(url, BLOCKED_HOSTS)


def is_unusable_alternative(url: str) -> bool:
    """Reject blocked hosts and direct image files as replacement pages."""
    return is_blocked_host(url) or bool(IMAGE_URL.search(url))


def _load_json(text: str) -> Any:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    for candidate in (cleaned, _slice_json(cleaned)):
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def _slice_json(text: str) -> str:
    starts = [index for index in (text.find("{"), text.find("[")) if index >= 0]
    if not starts:
        return ""
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    return text[start : end + 1] if end > start else ""


def parse_candidates(text: str) -> list[Candidate] | None:
    """Parse ranked candidates, returning None only for malformed JSON."""
    payload = _load_json(text)
    if payload is None:
        return None
    raw = payload.get("candidates") if isinstance(payload, dict) else payload
    if not isinstance(raw, list):
        return None

    candidates: list[Candidate] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        probability = item.get("probability")
        if not isinstance(url, str) or not url.strip():
            continue
        if not isinstance(probability, (int, float)) or isinstance(probability, bool):
            continue
        score = float(probability)
        if not 0.0 <= score <= 1.0:
            continue
        reasoning = item.get("reasoning")
        candidates.append(
            Candidate(
                url=url.strip(),
                probability=score,
                reasoning=reasoning if isinstance(reasoning, str) else None,
            )
        )
    return candidates


def parse_redirect_verdict(text: str) -> RedirectVerdict | None:
    payload = _load_json(text)
    if not isinstance(payload, dict):
        return None
    match = payload.get("is_match")
    if isinstance(match, str):
        normalized = match.strip().lower()
        if normalized in {"true", "yes", "1"}:
            match = True
        elif normalized in {"false", "no", "0"}:
            match = False
        else:
            return None
    if not isinstance(match, bool):
        return None
    reasoning = payload.get("reasoning")
    alternative_reasoning = payload.get("alternative_reasoning")
    return RedirectVerdict(
        is_match=match,
        reasoning=reasoning if isinstance(reasoning, str) else None,
        alternative_reasoning=(
            alternative_reasoning.strip()
            if isinstance(alternative_reasoning, str) and alternative_reasoning.strip()
            else None
        ),
    )


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, TimeoutError):
        return True
    for attribute in ("code", "status_code"):
        code = getattr(exc, attribute, None)
        if isinstance(code, int) and not isinstance(code, bool):
            return code == 429 or 500 <= code < 600
    message = str(exc)
    return any(token in message for token in ("429", "500", "502", "503", "504"))


class GeminiFinder:
    """Ask Gemini whether a redirect still fits, and where a guide moved."""

    def __init__(
        self,
        *,
        model: str | None = None,
        verification_model: str = DEFAULT_MODEL,
        discovery_model: str = DEFAULT_MODEL,
        api_key: str | None = None,
        generator: Generator | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        min_probability: float = DEFAULT_MIN_PROBABILITY,
        max_searches: int | None = None,
        tracker: SessionCostTracker | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if generator is None:
            generator = _GenAIGenerator(api_key=api_key)
        self._generator: Generator = generator
        if model is not None:
            verification_model = model
            discovery_model = model
        self.model = verification_model
        self.verification_model = verification_model
        self.discovery_model = discovery_model
        self.timeout = timeout
        self.min_probability = min_probability
        self.max_searches = max_searches
        self.total_searches = 0
        self.tracker: SessionCostTracker | None = tracker
        self._sleep = sleep

    async def _generate(
        self,
        prompt: str,
        *,
        model: str,
        operation: GeminiOperation,
        json_mode: bool,
        search: bool = False,
        thinking_budget: int | None = None,
    ) -> str | None:
        for attempt in range(MAX_ATTEMPTS):
            try:
                result = await asyncio.wait_for(
                    self._generator.generate(
                        prompt,
                        model=model,
                        json_mode=json_mode,
                        search=search,
                        thinking_budget=thinking_budget,
                    ),
                    timeout=self.timeout,
                )
                self._record_usage(
                    result, model=model, operation=operation, search=search
                )
                return result.text
            except Exception as exc:
                if not _retryable(exc) or attempt == MAX_ATTEMPTS - 1:
                    return None
                await self._sleep(BACKOFF[attempt])
        return None

    def _record_usage(
        self,
        result: GenerationResult,
        *,
        model: str,
        operation: GeminiOperation,
        search: bool,
    ) -> None:
        search_queries = result.search_queries if search else 0
        if search:
            self.total_searches += search_queries

        if self.tracker is not None:
            self.tracker.record_call(
                operation=operation,
                model=model,
                prompt_tokens=result.prompt_tokens,
                output_tokens=result.output_tokens,
                cached_tokens=result.cached_tokens,
                thinking_tokens=result.thinking_tokens,
                tool_use_prompt_tokens=result.tool_use_prompt_tokens,
                search_queries=search_queries,
            )

    async def verify_redirect(
        self,
        *,
        title: str,
        authors: str | None,
        description: str | None,
        web_link: str,
        resolved_url: str | None,
        page_title: str | None,
        page_h1: str | None,
        page_snippet: str | None = None,
    ) -> RedirectVerdict | None:
        """Decide whether a redirect or generic landing page hosts the guide."""
        lead = (
            "A catalogue entry lost its original link to a redirect. Decide whether "
            "the final page still offers the same guide."
            if resolved_url is not None
            else "A catalogue entry's link lands on a root, hub or shared page. "
            "Decide whether this page directly offers the specific guide itself "
            "(not merely a generic organisation homepage, journal archive or "
            "category hub)."
        )
        prompt = (
            f"{lead}\n"
            f"Entry title: {title}\n"
            f"Authors: {authors or 'unknown'}\n"
            f"Description: {description or 'unknown'}\n"
            f"Original link: {web_link}\n"
            f"Final link: {resolved_url or web_link}\n"
            f"Final page title: {page_title or 'unknown'}\n"
            f"Final page heading: {page_h1 or 'unknown'}\n"
            + (f"Final page snippet: {page_snippet}\n" if page_snippet else "")
            + 'Reply as JSON: {"is_match": true or false, "reasoning": "one sentence"}.'
        )
        text = await self._generate(
            prompt,
            model=self.verification_model,
            operation="redirect_verification",
            json_mode=True,
            search=False,
            thinking_budget=0,
        )
        return parse_redirect_verdict(text) if text is not None else None

    async def confirm_alternative(
        self,
        entry: CatalogEntry,
        *,
        url: str,
        page_title: str | None,
        page_h1: str | None,
        page_snippet: str | None = None,
    ) -> RedirectVerdict | None:
        """Decide whether a live candidate offers this guide, not something else."""
        prompt = (
            "A catalogue entry lost its link and a candidate replacement was found. "
            "Decide whether the candidate page offers the same guide. Reject a "
            "different publication, a category or index page, and an error page.\n"
            f"Entry title: {entry.title}\n"
            f"Authors: {entry.authors or 'unknown'}\n"
            f"Description: {entry.description or 'unknown'}\n"
            f"Broken original link: {entry.web_link or 'unknown'}\n"
            f"Candidate link: {url}\n"
            f"Page title: {page_title or 'unknown'}\n"
            f"Page heading: {page_h1 or 'unknown'}\n"
            f"Page text: {page_snippet or 'unknown'}\n"
            'Reply as JSON: {"is_match": true or false, '
            '"reasoning": "one sentence explaining why it matches or fails", '
            '"alternative_reasoning": "when is_match is true, one concise, impersonal '
            "third-person sentence explaining what the replacement page offers "
            "and how it relates to the broken original link (for example, "
            "republished by a society, moved to a new host, direct PDF, or "
            "publisher book page). Never use 'we' or 'you', do not repeat the "
            "title or author, and do not say 'matches the entry'; null when "
            'is_match is false"}.'
        )
        text = await self._generate(
            prompt,
            model=self.verification_model,
            operation="candidate_confirmation",
            json_mode=True,
            search=False,
            thinking_budget=0,
        )
        return parse_redirect_verdict(text) if text is not None else None

    async def discover(self, entry: CatalogEntry) -> list[Candidate] | None:
        """Ask for up to three ranked replacement URLs for a broken link."""
        if not entry.web_link:
            return None
        if self.max_searches is not None and self.total_searches >= self.max_searches:
            return None
        broken_host = urlsplit(entry.web_link).hostname or "unknown"
        is_generic = entry.web_link_status == "generic_page"
        template = GENERIC_PAGE_DISCOVERY_PROMPT if is_generic else DISCOVERY_PROMPT
        prompt = template.format(
            current_date=datetime.now(UTC).strftime("%d %B %Y"),
            broken_host=broken_host,
            title=entry.title,
            authors=entry.authors or "unknown",
            description=entry.description or "unknown",
            available_as=", ".join(entry.available_as) or "unknown",
            keywords=entry.keywords or "unknown",
            link_label="Generic landing link" if is_generic else "Broken link",
            web_link=entry.web_link,
        )
        # Keep json_mode=False and thinking_budget=0 on grounded search calls:
        # gemini-3.1-flash-lite skips google_search when JSON output or thinking
        # tokens are enabled alongside the tool.
        text = await self._generate(
            prompt,
            model=self.discovery_model,
            operation="candidate_discovery",
            json_mode=False,
            search=True,
            thinking_budget=0,
        )
        if text is None:
            return None
        candidates = parse_candidates(text)
        if candidates is None and re.search(r"https?://\S+", text):
            extracted = await self._generate(
                EXTRACTION_PROMPT.format(notes=text),
                model=self.verification_model,
                operation="candidate_discovery",
                json_mode=True,
                search=False,
                thinking_budget=0,
            )
            candidates = parse_candidates(extracted) if extracted is not None else None
        if candidates is None:
            return None
        return [c for c in candidates if c.probability >= self.min_probability]
