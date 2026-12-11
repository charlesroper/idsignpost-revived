"""Tests for removing repeated captures of the same legacy page."""

from __future__ import annotations

from pathlib import Path

from idsignpost.dedupe import canonical_url, dedupe_catalog, dedupe_entries
from idsignpost.models import CatalogEntry

SOURCE = "https://www.fscbiodiversity.uk/idsignpost/"


def page(canonical: str) -> str:
    return (
        f'<html><head><link rel="canonical" href="{canonical}" /></head>'
        '<body><div id="main"><h1>Guide</h1></div></body></html>'
    )


def entry(entry_id: str) -> CatalogEntry:
    return CatalogEntry(
        id=entry_id,
        filename=f"{entry_id}.html",
        title="Guide",
        web_link="https://example.org/resource",
    )


def test_canonical_url_resolves_relative_links_and_ignores_missing_links() -> None:
    assert canonical_url(page("guide.html")) == f"{SOURCE}guide.html"
    assert canonical_url(page("https://example.org/guide")) == (
        "https://example.org/guide"
    )
    assert canonical_url("<html><body>No canonical</body></html>") is None


def test_dedupe_prefers_the_canonical_filename_not_the_first_capture() -> None:
    entries = [entry("guide-2"), entry("guide")]
    canonical = {
        "guide-2.html": f"{SOURCE}guide.html",
        "guide.html": f"{SOURCE}guide.html",
    }

    kept, dropped = dedupe_entries(entries, canonical)

    assert [item.id for item in kept] == ["guide"]
    assert dropped == ["guide-2"]


def test_dedupe_falls_back_to_the_first_capture_when_no_filename_matches() -> None:
    entries = [entry("guide-2"), entry("guide-3")]
    canonical = {
        "guide-2.html": f"{SOURCE}guide.html",
        "guide-3.html": f"{SOURCE}guide.html",
    }

    kept, dropped = dedupe_entries(entries, canonical)

    assert [item.id for item in kept] == ["guide-2"]
    assert dropped == ["guide-3"]


def test_dedupe_matches_a_percent_decoded_non_ascii_filename() -> None:
    entries = [entry("guide"), entry("café")]
    canonical = {
        "guide.html": f"{SOURCE}caf%C3%A9.html",
        "café.html": f"{SOURCE}caf%C3%A9.html",
    }

    kept, dropped = dedupe_entries(entries, canonical)

    assert [item.id for item in kept] == ["café"]
    assert dropped == ["guide"]


def test_dedupe_keeps_distinct_pages_and_pages_without_a_canonical_link() -> None:
    entries = [entry("a"), entry("b"), entry("plain")]
    canonical = {
        "a.html": f"{SOURCE}a.html",
        "b.html": f"{SOURCE}b.html",
        "plain.html": None,
    }

    kept, dropped = dedupe_entries(entries, canonical)

    assert [item.id for item in kept] == ["a", "b", "plain"]
    assert dropped == []


def test_dedupe_catalog_reads_canonical_links_from_the_source(tmp_path: Path) -> None:
    (tmp_path / "guide.html").write_text(page("guide.html"), encoding="utf-8")
    (tmp_path / "guide-2.html").write_text(page("guide.html"), encoding="utf-8")
    (tmp_path / "other.html").write_text(page("other.html"), encoding="utf-8")

    kept, dropped = dedupe_catalog(
        [entry("guide-2"), entry("guide"), entry("other")], tmp_path
    )

    assert [item.id for item in kept] == ["guide", "other"]
    assert dropped == ["guide-2"]
