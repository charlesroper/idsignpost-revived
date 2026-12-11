"""Tests for removing repeated captures of the same legacy page."""

from __future__ import annotations

from pathlib import Path

from idsignpost.dedupe import canonical_url, dedupe_catalog, dedupe_entries
from idsignpost.models import CatalogEntry

SOURCE = "https://www.fscbiodiversity.uk/idsignpost/"
FIXTURES = Path(__file__).parent / "fixtures"
AMPHIBIAN = (FIXTURES / "amphibian-guide.html").read_text(encoding="utf-8")


def page(canonical: str) -> str:
    return AMPHIBIAN.replace(
        'href="guide-british-amphibians.html" rel="canonical"',
        f'href="{canonical}" rel="canonical"',
    ).replace(
        'href="guide-british-amphibians.html" />',
        f'href="{canonical}" />',
    )


def entry(entry_id: str) -> CatalogEntry:
    return CatalogEntry(
        id=entry_id,
        filename=f"{entry_id}.html",
        title="Guide",
        web_link="https://example.org/resource",
    )


def test_canonical_url_resolves_relative_links_and_ignores_missing_links() -> None:
    assert canonical_url(page("guide-british-amphibians.html")) == (
        f"{SOURCE}guide-british-amphibians.html"
    )
    assert canonical_url(page("https://example.org/guide")) == (
        "https://example.org/guide"
    )
    assert canonical_url("<html><body>No canonical</body></html>") is None


def test_dedupe_prefers_the_canonical_filename_not_the_first_capture() -> None:
    entries = [entry("guide-british-amphibians-2"), entry("guide-british-amphibians")]
    canonical = {
        "guide-british-amphibians-2.html": f"{SOURCE}guide-british-amphibians.html",
        "guide-british-amphibians.html": f"{SOURCE}guide-british-amphibians.html",
    }

    kept, dropped = dedupe_entries(entries, canonical)

    assert [item.id for item in kept] == ["guide-british-amphibians"]
    assert dropped == ["guide-british-amphibians-2"]


def test_dedupe_falls_back_to_the_first_capture_when_no_filename_matches() -> None:
    entries = [entry("guide-british-amphibians-2"), entry("guide-british-amphibians-3")]
    canonical = {
        "guide-british-amphibians-2.html": f"{SOURCE}guide-british-amphibians.html",
        "guide-british-amphibians-3.html": f"{SOURCE}guide-british-amphibians.html",
    }

    kept, dropped = dedupe_entries(entries, canonical)

    assert [item.id for item in kept] == ["guide-british-amphibians-2"]
    assert dropped == ["guide-british-amphibians-3"]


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


def test_dedupe_groups_literal_and_encoded_canonical_hrefs(tmp_path: Path) -> None:
    literal = page("café.html")
    encoded = page("caf%C3%A9.html")
    (tmp_path / "café.html").write_text(literal, encoding="utf-8")
    (tmp_path / "guide.html").write_text(encoded, encoding="utf-8")

    kept, dropped = dedupe_catalog([entry("guide"), entry("café")], tmp_path)

    assert [item.id for item in kept] == ["café"]
    assert dropped == ["guide"]


def test_dedupe_catalog_reads_canonical_links_from_the_source(tmp_path: Path) -> None:
    guide = page("guide-british-amphibians.html")
    (tmp_path / "guide-british-amphibians.html").write_text(guide, encoding="utf-8")
    (tmp_path / "guide-british-amphibians-2.html").write_text(guide, encoding="utf-8")
    other = page("other.html")
    (tmp_path / "other.html").write_text(other, encoding="utf-8")

    kept, dropped = dedupe_catalog(
        [
            entry("guide-british-amphibians-2"),
            entry("guide-british-amphibians"),
            entry("other"),
        ],
        tmp_path,
    )

    assert [item.id for item in kept] == ["guide-british-amphibians", "other"]
    assert dropped == ["guide-british-amphibians-2"]
