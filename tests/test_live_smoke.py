"""Live smoke tests, run with `uv run pytest -m live`."""

from __future__ import annotations

from pathlib import Path

import pytest

from idsignpost.extract import extract_catalog
from idsignpost.http_checker import HTTPChecker
from idsignpost.models import CatalogEntry
from idsignpost.pre_resolver import PublisherPreResolver
from idsignpost.sampler import get_stratified_sample
from idsignpost.wayback import WaybackClient

HTML_DIR = Path(__file__).parent.parent / "idsignpost"


@pytest.mark.live
async def test_sampled_links_answer_http_and_wayback() -> None:
    if not HTML_DIR.is_dir():
        pytest.skip("legacy HTML corpus is not present")

    entries = extract_catalog(HTML_DIR)
    sample = get_stratified_sample(entries, 3)
    assert sample, "the corpus must yield verifiable entries"

    checker = HTTPChecker(timeout=20)
    wayback = WaybackClient(timeout=20)
    try:
        for entry in sample:
            assert entry.web_link is not None
            result = await checker.check(entry.web_link, entry_title=entry.title)
            assert result.state in {"ok", "broken", "blocked"}
        snapshot = await wayback.lookup(sample[0].web_link or "")
    finally:
        await checker.aclose()
        await wayback.aclose()

    assert snapshot is None or snapshot.startswith("https://web.archive.org/")


@pytest.mark.live
async def test_opal_pre_resolver_matches_live_survey_pdfs() -> None:
    resolver = PublisherPreResolver(timeout=20)
    try:
        duckweeds = await resolver.resolve(
            CatalogEntry(
                id="guide-duckweeds",
                filename="guide-duckweeds.html",
                title="Guide to duckweeds",
                description="Guide to six common duckweed species.",
                web_link="https://www.imperial.ac.uk/opal/",
            )
        )
        earthworms = await resolver.resolve(
            CatalogEntry(
                id="opal-key-common-british-earthworms",
                filename="opal-key-common-british-earthworms.html",
                title="OPAL Key to common British earthworms",
                description="Field key to common species of UK earthworms.",
                web_link="https://www.imperial.ac.uk/opal/",
            )
        )
    finally:
        await resolver.aclose()

    assert duckweeds and duckweeds[0].url.endswith(
        "water-survey-duckweed-guide-A5-2014.pdf"
    )
    assert earthworms and earthworms[0].url.endswith("SOIL-4pp-chart.pdf")
