"""Tests for deterministic publisher pre-resolution."""

from __future__ import annotations

import asyncio

import httpx
import pytest
import respx

from idsignpost.models import CatalogEntry
from idsignpost.pre_resolver import PublisherPreResolver


def make_entry(
    web_link: str | None,
    *,
    title: str = "Sample Guide",
    entry_id: str = "sample",
) -> CatalogEntry:
    return CatalogEntry(
        id=entry_id,
        filename=f"{entry_id}.html",
        title=title,
        web_link=web_link,
    )


@pytest.mark.parametrize(
    ("web_link", "expected_url"),
    [
        (
            "https://www.summerfieldbooks.com/sea-beans-and-nickar-nuts~263",
            "https://www.summerfieldbooks.com/product/sea-beans-and-nickar-nuts/",
        ),
        (
            "https://summerfieldbooks.com/colour-identification-guide-to-grasses%2C-sedges%2C-rushes-and-ferns~207",
            "https://www.summerfieldbooks.com/product/colour-identification-guide-to-grasses-sedges-rushes-and-ferns/",
        ),
        (
            "https://www.summerfieldbooks.com/seasearch%2C-observer%27s-guide-to-marine-life-of-britain-and-ireland%2C--2nd-edition~5960",
            "https://www.summerfieldbooks.com/product/seasearch-observers-guide-to-marine-life-of-britain-and-ireland-2nd-edition/",
        ),
        (
            "https://www.summerfieldbooks.com/hybrid-flora-of-the-british-isles.~4789",
            "https://www.summerfieldbooks.com/product/hybrid-flora-of-the-british-isles/",
        ),
        (
            "https://www.summerfieldbooks.com/les-myxomyc%C3%A8tes~3341",
            "https://www.summerfieldbooks.com/product/les-myxomycetes/",
        ),
        (
            "https://www.summerfieldbooks.com/myxomycetes-of-britain-and-ireland:-an-identification-handbook~504",
            "https://www.summerfieldbooks.com/product/myxomycetes-of-britain-and-ireland-an-identification-handbook/",
        ),
        (
            "https://www.summerfieldbooks.com/the-wild-flower-key%3A-how-to-identify-wild-flowers-trees-and-shrubs-in-britain-and-ireland~1578",
            "https://www.summerfieldbooks.com/product/the-wild-flower-key-how-to-identify-wild-flowers-trees-and-shrubs-in-britain-and-ireland/",
        ),
    ],
)
async def test_summerfield_legacy_urls_rewrite_deterministically(
    web_link: str, expected_url: str
) -> None:
    resolver = PublisherPreResolver()
    try:
        candidates = await resolver.resolve(make_entry(web_link))
    finally:
        await resolver.aclose()

    assert len(candidates) == 1
    assert candidates[0].url == expected_url
    assert candidates[0].probability == pytest.approx(0.85)
    assert (
        candidates[0].reasoning
        == "Summerfield Books updated its shop URL format; this is the current product page for the original link."
    )


@pytest.mark.parametrize(
    "web_link",
    [
        None,
        "https://www.summerfieldbooks.com/product/sea-beans-and-nickar-nuts/",
        "https://www.summerfieldbooks.com/",
        "https://example.org/sea-beans-and-nickar-nuts~263",
    ],
)
async def test_summerfield_ignores_non_legacy_or_other_hosts(
    web_link: str | None,
) -> None:
    resolver = PublisherPreResolver()
    try:
        candidates = await resolver.resolve(make_entry(web_link))
    finally:
        await resolver.aclose()

    assert candidates == []


@respx.mock
async def test_royensoc_resolves_pdf_via_media_api_with_stem_normalization() -> None:
    media_url = "https://www.royensoc.co.uk/wp-json/wp/v2/media"
    media_route = respx.get(media_url).mock(
        side_effect=[
            httpx.Response(
                200,
                json=[
                    {
                        "slug": "vol01_part1213",
                        "title": {"rendered": "Vol01_Part1213"},
                        "mime_type": "application/pdf",
                        "source_url": "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part1213.pdf",
                    }
                ],
            ),
            httpx.Response(
                200,
                json=[
                    {
                        "slug": "vol01_part07_0",
                        "title": {"rendered": "Vol01_Part07_0"},
                        "mime_type": "application/pdf",
                        "source_url": "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part07_0.pdf",
                    }
                ],
            ),
        ]
    )

    resolver = PublisherPreResolver()
    try:
        plus_candidates = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Vol01_Part12+13.pdf",
                title="RES Handbook Vol 1 Parts 12 & 13. Mecoptera Megaloptera Neuroptera",
                entry_id="res-12-13",
            )
        )
        archive_candidates = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Archive%204/Vol01_Part07.pdf",
                title="RES Handbook Vol 1 Part 7. Psocoptera",
                entry_id="res-7",
            )
        )
    finally:
        await resolver.aclose()

    assert media_route.call_count == 2
    assert media_route.calls[0].request.url.params["search"] == "Vol01_Part1213"
    assert media_route.calls[1].request.url.params["search"] == "Vol01_Part07"
    assert [c.url for c in plus_candidates] == [
        "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part1213.pdf"
    ]
    assert [c.url for c in archive_candidates] == [
        "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part07_0.pdf"
    ]


@respx.mock
async def test_royensoc_falls_back_to_product_api_and_ranks_matches() -> None:
    media_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/media").mock(
        return_value=httpx.Response(200, json=[])
    )
    product_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/product").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "slug": "unrelated-book",
                    "title": {"rendered": "Annual Report"},
                    "link": "https://www.royensoc.co.uk/shop/publications/annual-report/",
                },
                {
                    "slug": "thysanoptera",
                    "title": {"rendered": "Thysanoptera"},
                    "link": "https://www.royensoc.co.uk/shop/publications/out-of-print-handbooks/thysanoptera/",
                },
                {
                    "slug": "thysanoptera-notes",
                    "title": {"rendered": "Thysanoptera Notes"},
                    "link": "https://www.royensoc.co.uk/shop/publications/handbooks/thysanoptera-notes/",
                },
            ],
        )
    )

    resolver = PublisherPreResolver()
    try:
        candidates = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Vol01_Part11.pdf",
                title="RES Handbook Vol 1 Part 11. Thysanoptera",
                entry_id="res-11",
            )
        )
    finally:
        await resolver.aclose()

    assert media_route.call_count == 1
    assert product_route.call_count == 1
    assert product_route.calls[0].request.url.params["search"] == "Thysanoptera"
    assert candidates[0].url == (
        "https://www.royensoc.co.uk/shop/publications/out-of-print-handbooks/thysanoptera/"
    )
    assert all("unrelated-book" not in c.url for c in candidates)


@respx.mock
async def test_royensoc_caches_queries_across_concurrent_calls() -> None:
    media_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/media").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "slug": "vol01_part10",
                    "title": {"rendered": "Vol01_Part10"},
                    "mime_type": "application/pdf",
                    "source_url": "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part10.pdf",
                }
            ],
        )
    )

    resolver = PublisherPreResolver()
    try:
        first, second = await asyncio.gather(
            resolver.resolve(
                make_entry(
                    "https://www.royensoc.co.uk/sites/default/files/Vol01_Part10.pdf",
                    title="RES Handbook Vol 1 Part 10. Odonata",
                    entry_id="res-10-a",
                )
            ),
            resolver.resolve(
                make_entry(
                    "https://www.royensoc.co.uk/sites/default/files/Archive%202/Vol01_Part10.pdf",
                    title="RES Handbook Vol 1 Part 10. Odonata",
                    entry_id="res-10-b",
                )
            ),
        )
    finally:
        await resolver.aclose()

    assert media_route.call_count == 1
    assert [c.url for c in first] == [
        "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part10.pdf"
    ]
    assert [c.url for c in second] == [
        "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part10.pdf"
    ]


@respx.mock
async def test_royensoc_returns_empty_on_http_and_json_errors() -> None:
    respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/media").mock(
        return_value=httpx.Response(503)
    )
    respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/product").mock(
        return_value=httpx.Response(200, text="not-json")
    )

    resolver = PublisherPreResolver()
    try:
        candidates = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Vol01_Part10.pdf",
                title="RES Handbook Vol 1 Part 10. Odonata",
            )
        )
    finally:
        await resolver.aclose()

    assert candidates == []


@respx.mock
@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(503),
        httpx.Response(429),
        httpx.Response(200, text="not-json"),
        httpx.ConnectError("connection reset"),
    ],
)
async def test_royensoc_retries_after_transient_failure_and_recovers(
    failure: httpx.Response | Exception,
) -> None:
    media_url = "https://www.royensoc.co.uk/wp-json/wp/v2/media"
    recovered_payload = [
        {
            "slug": "vol01_part10",
            "title": {"rendered": "Vol01_Part10"},
            "mime_type": "application/pdf",
            "source_url": "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part10.pdf",
        }
    ]
    media_route = respx.get(media_url).mock(
        side_effect=[
            failure,
            httpx.Response(200, json=recovered_payload),
        ]
    )
    product_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/product").mock(
        return_value=httpx.Response(503)
    )

    resolver = PublisherPreResolver()
    try:
        first = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Vol01_Part10.pdf",
                title="RES Handbook Vol 1 Part 10. Odonata",
                entry_id="res-10-a",
            )
        )
        second = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Archive%202/Vol01_Part10.pdf",
                title="RES Handbook Vol 1 Part 10. Odonata",
                entry_id="res-10-b",
            )
        )
    finally:
        await resolver.aclose()

    assert first == []
    assert [c.url for c in second] == [
        "https://www.royensoc.co.uk/wp-content/uploads/2021/12/Vol01_Part10.pdf"
    ]
    assert media_route.call_count == 2
    assert product_route.call_count == 1


@respx.mock
async def test_royensoc_caches_empty_200_responses_while_retrying_product_errors() -> (
    None
):
    media_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/media").mock(
        return_value=httpx.Response(200, json=[])
    )
    product_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/product").mock(
        side_effect=[
            httpx.Response(429),
            httpx.Response(
                200,
                json=[
                    {
                        "slug": "thysanoptera",
                        "title": {"rendered": "Thysanoptera"},
                        "link": "https://www.royensoc.co.uk/shop/publications/out-of-print-handbooks/thysanoptera/",
                    }
                ],
            ),
        ]
    )

    resolver = PublisherPreResolver()
    try:
        first = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Vol01_Part11.pdf",
                title="RES Handbook Vol 1 Part 11. Thysanoptera",
                entry_id="res-11-a",
            )
        )
        second = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Archive%202/Vol01_Part11.pdf",
                title="RES Handbook Vol 1 Part 11. Thysanoptera",
                entry_id="res-11-b",
            )
        )
    finally:
        await resolver.aclose()

    assert first == []
    assert [c.url for c in second] == [
        "https://www.royensoc.co.uk/shop/publications/out-of-print-handbooks/thysanoptera/"
    ]
    assert media_route.call_count == 1
    assert product_route.call_count == 2


@respx.mock
async def test_royensoc_caches_genuine_empty_product_200_response() -> None:
    media_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/media").mock(
        return_value=httpx.Response(200, json=[])
    )
    product_route = respx.get("https://www.royensoc.co.uk/wp-json/wp/v2/product").mock(
        return_value=httpx.Response(200, json=[])
    )

    resolver = PublisherPreResolver()
    try:
        first = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Vol01_Part11.pdf",
                title="RES Handbook Vol 1 Part 11. Thysanoptera",
                entry_id="res-11-a",
            )
        )
        second = await resolver.resolve(
            make_entry(
                "https://www.royensoc.co.uk/sites/default/files/Archive%202/Vol01_Part11.pdf",
                title="RES Handbook Vol 1 Part 11. Thysanoptera",
                entry_id="res-11-b",
            )
        )
    finally:
        await resolver.aclose()

    assert first == []
    assert second == []
    assert media_route.call_count == 1
    assert product_route.call_count == 1


@respx.mock
async def test_mikes_insect_keys_resolves_from_404_home_nav_and_ranks_leaf_above_section() -> (
    None
):
    home_html = """
    <html>
      <title>Mikes Insect Keys</title>
      <body>
        <nav>
          <a href="/view/mikes-insect-keys/mikes-insect-keys">Mike&#39;s Insect Keys</a>
          <a href="/view/mikes-insect-keys/mikes-insect-keys/keys-for-the-identification-of-british-beetles-coleoptera">Keys for the identification of British beetles (Coleoptera)</a>
          <a href="/view/mikes-insect-keys/mikes-insect-keys/keys-for-the-identification-of-british-beetles-coleoptera/key-for-the-identification-of-british-buprestidae?authuser=0">Key for the identification of British Buprestidae</a>
          <a href="https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/keys-for-the-identification-of-british-beetles-coleoptera/keys-for-the-identification-of-british-elateridae">Keys for the identification of British Elateridae</a>
        </nav>
      </body>
    </html>
    """
    home_route = respx.get("https://sites.google.com/view/mikes-insect-keys/home").mock(
        return_value=httpx.Response(404, text=home_html)
    )

    resolver = PublisherPreResolver()
    try:
        buprestidae = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/buprestidae",
                title="A key to the British species of family Buprestidae (Coleoptera)",
                entry_id="mikes-buprestidae",
            )
        )
        elateridae = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys2/home/nematocera/keys-for-the-identification-of-british-elateridae",
                title="Keys for the identification of British Elateridae",
                entry_id="mikes-elateridae",
            )
        )
    finally:
        await resolver.aclose()

    # 404-only /home without any 2xx index page fetch remains uncached.
    assert home_route.call_count == 2
    assert buprestidae[0].url == (
        "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/"
        "keys-for-the-identification-of-british-beetles-coleoptera/"
        "key-for-the-identification-of-british-buprestidae"
    )
    assert [c.url for c in elateridae] == [
        (
            "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/"
            "keys-for-the-identification-of-british-beetles-coleoptera/"
            "keys-for-the-identification-of-british-elateridae"
        )
    ]


@respx.mock
async def test_mikes_insect_keys_falls_back_to_root_and_taxon_subindex() -> None:
    home_route = respx.get("https://sites.google.com/view/mikes-insect-keys/home").mock(
        return_value=httpx.Response(404, text="<html><body>Not found</body></html>")
    )
    root_route = respx.get(
        "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys"
    ).mock(
        return_value=httpx.Response(
            200,
            text=(
                '<a href="/view/mikes-insect-keys/mikes-insect-keys/coleoptera">'
                "Coleoptera keys</a>"
            ),
        )
    )
    sub_route = respx.get(
        "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/coleoptera"
    ).mock(
        return_value=httpx.Response(
            200,
            text=(
                '<a href="/view/mikes-insect-keys/mikes-insect-keys/coleoptera/'
                'key-for-the-identification-of-british-aderidae">'
                "Key for the identification of British Aderidae</a>"
            ),
        )
    )

    resolver = PublisherPreResolver()
    try:
        first, second = await asyncio.gather(
            resolver.resolve(
                make_entry(
                    "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                    title="Key to the British Species of Aderidae",
                    entry_id="mikes-aderidae-1",
                )
            ),
            resolver.resolve(
                make_entry(
                    "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                    title="Key to the British Species of Aderidae",
                    entry_id="mikes-aderidae-2",
                )
            ),
        )
    finally:
        await resolver.aclose()

    assert home_route.call_count == 1
    assert root_route.call_count == 1
    assert sub_route.call_count == 1
    expected = (
        "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/"
        "coleoptera/key-for-the-identification-of-british-aderidae"
    )
    assert [c.url for c in first] == [expected]
    assert [c.url for c in second] == [expected]


@respx.mock
async def test_mikes_insect_keys_ignores_other_sites_and_handles_errors() -> None:
    respx.get("https://sites.google.com/view/mikes-insect-keys/home").mock(
        side_effect=httpx.ConnectError("boom")
    )
    respx.get("https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys").mock(
        return_value=httpx.Response(503)
    )

    resolver = PublisherPreResolver()
    try:
        other = await resolver.resolve(
            make_entry("https://sites.google.com/site/otherproject/home")
        )
        already_migrated = await resolver.resolve(
            make_entry("https://sites.google.com/view/mikes-insect-keys/home")
        )
        failed = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
            )
        )
    finally:
        await resolver.aclose()

    assert other == []
    assert already_migrated == []
    assert failed == []


@respx.mock
@pytest.mark.parametrize(
    ("home_first", "root_first"),
    [
        (httpx.ConnectError("boom"), httpx.Response(503)),
        (httpx.Response(429), httpx.Response(429)),
        (httpx.Response(200, text=""), httpx.Response(200, text="")),
        (
            httpx.Response(200, text="<html><body>temporary notice</body></html>"),
            httpx.Response(503),
        ),
    ],
)
async def test_mikes_insect_keys_retries_index_after_transient_failure(
    home_first: httpx.Response | Exception,
    root_first: httpx.Response | Exception,
) -> None:
    root_html = (
        '<a href="/view/mikes-insect-keys/mikes-insect-keys/coleoptera/'
        'key-for-the-identification-of-british-aderidae">'
        "Key for the identification of British Aderidae</a>"
    )
    home_route = respx.get("https://sites.google.com/view/mikes-insect-keys/home").mock(
        side_effect=[
            home_first,
            httpx.Response(404, text="<html><body>Not found</body></html>"),
        ]
    )
    root_route = respx.get(
        "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys"
    ).mock(
        side_effect=[
            root_first,
            httpx.Response(200, text=root_html),
        ]
    )

    resolver = PublisherPreResolver()
    try:
        first = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
                entry_id="mikes-aderidae-1",
            )
        )
        second = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
                entry_id="mikes-aderidae-2",
            )
        )
        third = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
                entry_id="mikes-aderidae-3",
            )
        )
    finally:
        await resolver.aclose()

    expected = [
        (
            "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/"
            "coleoptera/key-for-the-identification-of-british-aderidae"
        )
    ]
    assert first == []
    assert [c.url for c in second] == expected
    assert [c.url for c in third] == expected
    assert home_route.call_count == 2
    assert root_route.call_count == 2


@respx.mock
async def test_mikes_insect_keys_404_home_sections_and_503_subindex_retries_until_200() -> (
    None
):
    home_html = (
        '<a href="/view/mikes-insect-keys/mikes-insect-keys/coleoptera">'
        "Coleoptera keys</a>"
    )
    sub_html = (
        '<a href="/view/mikes-insect-keys/mikes-insect-keys/coleoptera/'
        'key-for-the-identification-of-british-aderidae">'
        "Key for the identification of British Aderidae</a>"
    )
    home_route = respx.get("https://sites.google.com/view/mikes-insect-keys/home").mock(
        return_value=httpx.Response(404, text=home_html)
    )
    sub_route = respx.get(
        "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/coleoptera"
    ).mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(200, text=sub_html),
        ]
    )

    resolver = PublisherPreResolver()
    try:
        first = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
                entry_id="mikes-aderidae-1",
            )
        )
        second = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
                entry_id="mikes-aderidae-2",
            )
        )
        third = await resolver.resolve(
            make_entry(
                "https://sites.google.com/site/mikesinsectkeys/Home/keys-to-coleoptera/aderidae",
                title="Key to the British Species of Aderidae",
                entry_id="mikes-aderidae-3",
            )
        )
    finally:
        await resolver.aclose()

    expected = [
        (
            "https://sites.google.com/view/mikes-insect-keys/mikes-insect-keys/"
            "coleoptera/key-for-the-identification-of-british-aderidae"
        )
    ]
    assert first == []
    assert [c.url for c in second] == expected
    assert [c.url for c in third] == expected
    assert home_route.call_count == 2
    assert sub_route.call_count == 2


def _opal_survey_mocks() -> dict[str, respx.Route]:
    base = "https://www.imperial.ac.uk/a-z-research/opal/surveys"
    media = "https://www.imperial.ac.uk/media/imperial-college/research-centres-and-groups/opal"
    pages = {
        f"{base}/watersurvey/": (
            f'<a href="{media}/WATER-16pp-booklet_legacy.pdf">Water Survey Booklet Provides full instructions</a>'
            f'<a href="{media}/WATER-4pp-chart.pdf">Freshwater Invertebrate Identification Guide The freshwater invertebrate identification guide accompanying the Water Survey Booklet. Download PDF</a>'
            f'<a href="{media}/Water-Survey-4pp-chart-WELSH.pdf">Freshwater Invertebrate ID Guide Welsh version</a>'
            f'<a href="{media}/water-survey-dragonflies-guide-A5-2014.pdf">Dragonflies and Damselflies Identification Guide Guide to six easy-to-spot species</a>'
            f'<a href="{media}/water-survey-duckweed-guide-A5-2014.pdf">Duckweeds Identification Guide Guide to common duckweeds found in ponds</a>'
            f'<a href="{media}/Water-Centre-Monitoring-Report-2008-12.pdf">OPAL Water Centre Monitoring Report (2008-2012)</a>'
        ),
        f"{base}/airsurvey/": (
            f'<a href="{media}/AIR-16pp-booklet_legacy.pdf">Air Survey Booklet Provides full instructions</a>'
            f'<a href="{media}/AIR-4pp-chart.pdf">Lichen Identification Guide Guide to nine common lichen types growing on trees</a>'
            f'<a href="{media}/Air-Survey-4pp-chart-WELSH.pdf">Lichen Identification Guide Welsh language version</a>'
            f'<a href="{media}/Tree-Identification-guide-8pp-chart_corrected.pdf">Tree Guide The OPAL guide to common UK tree species</a>'
        ),
        f"{base}/biodiversitysurvey/": (
            f'<a href="{media}/Invertebrates-guide--UPDATED-FINAL-1.pdf">Invertebrate Identification Guide General terrestrial invertebrates</a>'
        ),
        f"{base}/bugscountsurvey/": (
            f'<a href="{media}/BUGS-16pp-booklet_legacy.pdf">Bugs Count Survey Booklet</a>'
        ),
        f"{base}/treehealthsurvey/": (
            f'<a href="{media}/Tree-Identification-guide-8pp-chart_corrected.pdf">Tree Identification Guide The OPAL guide to identifying common UK tree species</a>'
            f'<a href="{media}/TREE-8pp-chart.pdf">Tree Pest and Disease Identification Guide Pests and diseases</a>'
            f'<a href="{media}/Tree-Health-Survey-Tree-ID-guide-WEB.pdf">OPAL Tree Poster Printable poster</a>'
        ),
        f"{base}/soilsurvey/": (
            f'<a href="{media}/SOIL-16pp-booklet_legacy.pdf">Survey Booklet Soil and Earthworm Survey</a>'
            f'<a href="{media}/SOIL-4pp-chart.pdf">Earthworm Identification Guide The earthworm identification guide that accompanies the survey booklet. Download PDF</a>'
            f'<a href="{media}/Soil-Survey-4pp-chart-WELSH.pdf">Earthworm Identification Guide Welsh version</a>'
        ),
        f"{base}/pollinationsurvey/": (
            f'<a href="{media}/Pollination-chart-26Feb16-low-res-web-quality_0.pdf">Habitat, Plant and Pollinator Guide</a>'
        ),
    }
    return {
        url: respx.get(url).mock(return_value=httpx.Response(200, text=html))
        for url, html in pages.items()
    }


@respx.mock
async def test_opal_pre_resolver_matches_hosted_english_guides_and_caches_index() -> (
    None
):
    routes = _opal_survey_mocks()
    media = "https://www.imperial.ac.uk/media/imperial-college/research-centres-and-groups/opal"
    opal_home = "https://www.imperial.ac.uk/opal/"

    cases = [
        (
            CatalogEntry(
                id="guide-duckweeds",
                filename="guide-duckweeds.html",
                title="Guide to duckweeds",
                description="Guide to six common duckweed species.",
                web_link=opal_home,
            ),
            f"{media}/water-survey-duckweed-guide-A5-2014.pdf",
        ),
        (
            CatalogEntry(
                id="guide-indicator-lichens",
                filename="guide-indicator-lichens.html",
                title="Guide to Indicator Lichens",
                description="A simple guide to nine common UK lichens, part of the Opas Air Survey.",
                web_link=opal_home,
            ),
            f"{media}/AIR-4pp-chart.pdf",
        ),
        (
            CatalogEntry(
                id="guide-main-groups-pond-invertebrates",
                filename="guide-main-groups-pond-invertebrates.html",
                title="Guide to the main groups of pond invertebrates",
                description="Guide to the main groups of pond invertebrates.",
                keywords="ponds freshwater water",
                web_link=opal_home,
            ),
            f"{media}/WATER-4pp-chart.pdf",
        ),
        (
            CatalogEntry(
                id="opal-key-common-british-earthworms",
                filename="opal-key-common-british-earthworms.html",
                title="OPAL Key to common British earthworms",
                description="Field key to the common species of UK earthworms devised as part of the engaging Soil and Earthworm survey.",
                web_link=opal_home,
            ),
            f"{media}/SOIL-4pp-chart.pdf",
        ),
        (
            CatalogEntry(
                id="opal-tree-guide",
                filename="opal-tree-guide.html",
                title="Opal Tree Guide",
                description="Guide to 9 common UK tree species.",
                web_link=opal_home,
            ),
            f"{media}/Tree-Identification-guide-8pp-chart_corrected.pdf",
        ),
        (
            CatalogEntry(
                id="guide-dragonflies-and-damselflies",
                filename="guide-dragonflies-and-damselflies.html",
                title="Guide to Dragonflies and Damselflies",
                description="Guide to the most common UK dragon and damselflies.",
                web_link=opal_home,
            ),
            f"{media}/water-survey-dragonflies-guide-A5-2014.pdf",
        ),
    ]

    resolver = PublisherPreResolver()
    try:
        for item, expected_pdf in cases:
            candidates = await resolver.resolve(item)
            assert candidates, f"expected match for {item.id}"
            assert candidates[0].url == expected_pdf
            assert "welsh" not in candidates[0].url.lower()
    finally:
        await resolver.aclose()

    assert all(route.call_count == 1 for route in routes.values())


@respx.mock
async def test_opal_pre_resolver_rejects_unhosted_guides_and_retries_on_failure() -> (
    None
):
    _opal_survey_mocks()
    opal_home = "https://www.imperial.ac.uk/opal/"
    orchards_lichens = CatalogEntry(
        id="guide-epiphytic-lichens-orchards-east-england",
        filename="guide-epiphytic-lichens-orchards-east-england.html",
        title="Guide to epiphytic lichens in orchards in the East of England",
        description="Simple key to lichens found in UK orchards.",
        web_link=opal_home,
    )
    orchids = CatalogEntry(
        id="bee-orchids-and-their-relatives",
        filename="bee-orchids-and-their-relatives.html",
        title="Bee orchids and their relatives",
        description="Guide to UK bee orchids.",
        web_link=opal_home,
    )
    heathlands = CatalogEntry(
        id="heathlands-east-midlands",
        filename="heathlands-east-midlands.html",
        title="Heathlands in the East Midlands",
        description="A guide to the reptiles, invertebrates, birds and plants of heathland.",
        web_link=opal_home,
    )

    resolver = PublisherPreResolver()
    try:
        assert await resolver.resolve(orchards_lichens) == []
        assert await resolver.resolve(orchids) == []
        assert await resolver.resolve(heathlands) == []
    finally:
        await resolver.aclose()


@respx.mock
async def test_opal_pre_resolver_retries_index_when_all_survey_pages_fail() -> None:
    base = "https://www.imperial.ac.uk/a-z-research/opal/surveys"
    media = "https://www.imperial.ac.uk/media/imperial-college/research-centres-and-groups/opal"
    duckweed_html = (
        f'<a href="{media}/water-survey-duckweed-guide-A5-2014.pdf">'
        "Duckweeds Identification Guide</a>"
    )
    water_route = respx.get(f"{base}/watersurvey/").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, text=duckweed_html)]
    )
    for slug in (
        "airsurvey",
        "biodiversitysurvey",
        "bugscountsurvey",
        "treehealthsurvey",
        "soilsurvey",
        "pollinationsurvey",
    ):
        respx.get(f"{base}/{slug}/").mock(return_value=httpx.Response(503))

    entry = make_entry("https://www.imperial.ac.uk/opal/", title="Guide to duckweeds")
    resolver = PublisherPreResolver()
    try:
        first = await resolver.resolve(entry)
        second = await resolver.resolve(entry)
    finally:
        await resolver.aclose()

    assert first == []
    assert [c.url for c in second] == [
        f"{media}/water-survey-duckweed-guide-A5-2014.pdf"
    ]
    assert water_route.call_count == 2
