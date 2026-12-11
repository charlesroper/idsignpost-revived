"""Remove repeated captures of the same legacy HTML page."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from idsignpost.models import CatalogEntry
from idsignpost.urls import BASE_URL


def canonical_url(html_text: str) -> str | None:
    """Return the page's canonical URL, resolved against the legacy site."""
    soup = BeautifulSoup(html_text, "html.parser")
    link = soup.find("link", rel="canonical", href=True)
    if link is None:
        return None
    href = link.get("href")
    if not isinstance(href, str) or not href.strip():
        return None
    resolved = urljoin(BASE_URL, href.strip())
    parts = urlsplit(resolved)
    return urlunsplit(
        (parts.scheme, parts.netloc, unquote(parts.path), parts.query, parts.fragment)
    )


def _canonical_filename(canonical: str) -> str:
    return unquote(urlsplit(canonical).path).rsplit("/", 1)[-1]


def dedupe_entries(
    entries: Iterable[CatalogEntry],
    canonical_by_filename: Mapping[str, str | None],
) -> tuple[list[CatalogEntry], list[str]]:
    """Keep one capture per canonical URL, preferring the canonical filename."""
    ordered = list(entries)
    selected: dict[str, CatalogEntry] = {}
    for entry in ordered:
        canonical = canonical_by_filename.get(entry.filename)
        if canonical is None:
            continue
        current = selected.get(canonical)
        target = _canonical_filename(canonical)
        if current is None or (entry.filename == target and current.filename != target):
            selected[canonical] = entry

    kept: list[CatalogEntry] = []
    dropped: list[str] = []
    for entry in ordered:
        canonical = canonical_by_filename.get(entry.filename)
        if canonical is None or selected.get(canonical) is entry:
            kept.append(entry)
        else:
            dropped.append(entry.id)
    return kept, dropped


def canonical_map(
    filenames: Iterable[str], html_by_filename: Mapping[str, str]
) -> dict[str, str | None]:
    """Build the filename to canonical-URL map from already-read page text."""
    return {
        filename: canonical_url(html_by_filename[filename]) for filename in filenames
    }


def dedupe_catalog(
    entries: Iterable[CatalogEntry], html_dir: str | Path
) -> tuple[list[CatalogEntry], list[str]]:
    """Read canonical links from the source pages and drop repeated captures."""
    ordered = list(entries)
    root = Path(html_dir)
    html_by_filename = {
        entry.filename: (root / entry.filename).read_text(
            encoding="utf-8", errors="replace"
        )
        for entry in ordered
    }
    canonical_by_filename = canonical_map(
        (entry.filename for entry in ordered), html_by_filename
    )
    return dedupe_entries(ordered, canonical_by_filename)
