"""Tests for the verification pipeline state machine."""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from idsignpost.cache import CatalogCache
from idsignpost.gemini_finder import Candidate, GenerationResult, RedirectVerdict
from idsignpost.http_checker import CheckResult, HTTPChecker
from idsignpost.models import CatalogEntry
from idsignpost.pipeline import (
    OfflineRunError,
    Verifier,
    VerifyConfig,
    VerifyDeps,
    merge_verified,
    run_verification,
)

NOW = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
URL = "https://example.org/guide"


def public_resolver(host: str, port: Any) -> list[tuple[Any, ...]]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]


def entry(entry_id: str = "guide", **overrides: object) -> CatalogEntry:
    data: dict[str, object] = {
        "id": entry_id,
        "filename": f"{entry_id}.html",
        "title": "Bats in flight",
        "web_link": URL,
    }
    data.update(overrides)
    return CatalogEntry.model_validate(data)


class FakeChecker:
    def __init__(self, results: dict[str, CheckResult], *, abort: bool = False) -> None:
        self.results = results
        self.checked: list[str] = []
        self.abort = abort

    async def check(self, url: str, *, entry_title: str | None = None) -> CheckResult:
        self.checked.append(url)
        return self.results.get(url, CheckResult("404", "broken"))

    def should_abort(self) -> bool:
        return self.abort


class FakeFinder:
    def __init__(
        self,
        *,
        redirects: list[RedirectVerdict | None] | None = None,
        candidates: dict[str, list[Candidate] | None] | None = None,
        confirmations: dict[str, RedirectVerdict | None] | None = None,
    ) -> None:
        self.redirects = list(redirects or [])
        self.candidates = candidates or {}
        self.confirmations = confirmations or {}
        self.redirect_calls: list[dict[str, object]] = []
        self.discovery_calls: list[str] = []
        self.confirm_calls: list[tuple[str, str]] = []

    async def verify_redirect(self, **kwargs: object) -> RedirectVerdict | None:
        self.redirect_calls.append(kwargs)
        return self.redirects.pop(0) if self.redirects else None

    async def discover(self, entry: CatalogEntry) -> list[Candidate] | None:
        self.discovery_calls.append(entry.id)
        return self.candidates.get(entry.id, [])

    async def confirm_alternative(
        self,
        entry: CatalogEntry,
        *,
        url: str,
        page_title: str | None,
        page_h1: str | None,
        page_snippet: str | None = None,
    ) -> RedirectVerdict | None:
        self.confirm_calls.append((entry.id, url))
        if url in self.confirmations:
            return self.confirmations[url]
        if entry.id in self.confirmations:
            return self.confirmations[entry.id]
        return RedirectVerdict(True, None)


class FakeArchive:
    def __init__(
        self,
        snapshots: dict[str, str | None] | None = None,
        save_result: str | None = None,
    ) -> None:
        self.snapshots = snapshots or {}
        self.save_result = save_result
        self.lookups: list[str] = []
        self.saves: list[str] = []

    async def lookup(self, url: str) -> str | None:
        self.lookups.append(url)
        return self.snapshots.get(url)

    async def save(self, url: str) -> str | None:
        self.saves.append(url)
        return self.save_result


def make_verifier(
    tmp_path: object,
    checker: FakeChecker,
    *,
    finder: FakeFinder | None = None,
    archive: FakeArchive | None = None,
    cache: CatalogCache | None = None,
    save_archive: bool = False,
    refresh: bool = False,
    concurrency: int = 10,
    gemini_concurrency: int = 3,
    resolver: Callable[..., Any] | None = public_resolver,
) -> Verifier:
    if cache is None:
        cache = CatalogCache(
            path=tmp_path / "cache.json",  # type: ignore[operator]
            ttl_days=30,
            now=lambda: NOW,
        )
    return Verifier(
        cache=cache,
        checker=checker,
        finder=finder or FakeFinder(),
        wayback=archive or FakeArchive(),
        concurrency=concurrency,
        gemini_concurrency=gemini_concurrency,
        save_archive=save_archive,
        refresh=refresh,
        resolver=resolver,
    )


def live(resolved: str | None = None, *, suspicious: bool = False) -> CheckResult:
    return CheckResult(
        "200",
        "ok",
        resolved_url=resolved,
        is_suspicious_redirect=suspicious,
        page_title="Bats in flight",
    )


async def test_live_link_is_ok_and_gets_a_snapshot(tmp_path: object) -> None:
    checker = FakeChecker({URL: live()})
    archive = FakeArchive(
        {URL: "https://web.archive.org/web/2020/https://example.org/x"}
    )
    verifier = make_verifier(tmp_path, checker, archive=archive)

    result = await verifier.verify([entry()])

    updated = result[0]
    assert updated.web_link_state == "ok"
    assert updated.web_link_status == "200"
    assert updated.wayback_link == archive.snapshots[URL]
    assert updated.alternative_link is None
    assert updated.verified_at == NOW.isoformat()
    assert verifier.stats.checked == 1
    assert verifier.stats.states == {"ok": 1}


async def test_suspicious_redirect_confirmed_by_gemini_stays_ok(
    tmp_path: object,
) -> None:
    checker = FakeChecker({URL: live("https://other.example/guide", suspicious=True)})
    finder = FakeFinder(redirects=[RedirectVerdict(True, "Same guide.")])
    verifier = make_verifier(tmp_path, checker, finder=finder)

    updated = (await verifier.verify([entry()]))[0]

    assert updated.web_link_state == "ok"
    assert updated.web_link_resolved == "https://other.example/guide"
    assert finder.redirect_calls[0]["page_title"] == "Bats in flight"


async def test_redirect_mismatch_becomes_broken_with_alternative(
    tmp_path: object,
) -> None:
    alt_url = "https://new.example/guide"
    checker = FakeChecker(
        {
            URL: live("https://other.example/", suspicious=True),
            alt_url: live(alt_url),
        }
    )
    finder = FakeFinder(
        redirects=[RedirectVerdict(False, "Generic homepage.")],
        candidates={"guide": [Candidate(alt_url, 0.8, "Moved here.")]},
    )
    archive = FakeArchive()
    verifier = make_verifier(
        tmp_path, checker, finder=finder, archive=archive, save_archive=True
    )

    updated = (await verifier.verify([entry()]))[0]

    assert updated.web_link_state == "broken"
    assert updated.web_link_status == "redirect_mismatch"
    assert updated.alternative_link == alt_url
    assert updated.alternative_probability == 0.8
    assert updated.alternative_reasoning == "Moved here."
    assert archive.saves == [alt_url]
    assert verifier.stats.alternatives == 1


async def test_broken_link_discovers_a_replacement(tmp_path: object) -> None:
    alt_url = "https://new.example/guide"
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live(alt_url)})
    finder = FakeFinder(candidates={"guide": [Candidate(alt_url, 0.7)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.web_link_state == "broken"
    assert updated.web_link_status == "404"
    assert updated.alternative_link == alt_url
    assert finder.redirect_calls == []


async def test_blocked_link_gets_no_alternative(tmp_path: object) -> None:
    checker = FakeChecker({URL: CheckResult("403", "blocked")})
    finder = FakeFinder()
    archive = FakeArchive()
    verifier = make_verifier(
        tmp_path, checker, finder=finder, archive=archive, save_archive=True
    )

    updated = (await verifier.verify([entry()]))[0]

    assert updated.web_link_state == "blocked"
    assert updated.alternative_link is None
    assert finder.discovery_calls == []
    assert archive.lookups == [URL]
    assert archive.saves == []


async def test_shared_url_is_checked_once(tmp_path: object) -> None:
    checker = FakeChecker({URL: live()})
    archive = FakeArchive()
    verifier = make_verifier(tmp_path, checker, archive=archive)
    entries = [entry("a"), entry("b")]

    result = await verifier.verify(entries)

    assert checker.checked == [URL]
    assert archive.lookups == [URL]
    assert [item.web_link_state for item in result] == ["ok", "ok"]


async def test_transient_check_preserves_good_fields(tmp_path: object) -> None:
    checker = FakeChecker({URL: CheckResult("503", "blocked", cacheable=False)})
    cached = entry(
        web_link_state="ok",
        web_link_status="200",
        web_link_resolved="https://example.org/final",
        wayback_link="https://web.archive.org/web/2020/x",
        verified_at="2026-01-01T00:00:00+00:00",
    )

    updated = (await make_verifier(tmp_path, checker).verify([cached]))[0]

    assert updated.model_dump() == cached.model_dump()


async def test_transient_check_on_a_fresh_entry_is_recorded_but_not_cached(
    tmp_path: object,
) -> None:
    checker = FakeChecker({URL: CheckResult("timeout", "blocked", cacheable=False)})
    verifier = make_verifier(tmp_path, checker)

    updated = (await verifier.verify([entry()]))[0]
    verifier.cache.save()

    assert updated.web_link_state == "blocked"
    assert updated.web_link_status == "timeout"
    assert updated.verified_at is None

    second_checker = FakeChecker({URL: live()})
    second = make_verifier(
        tmp_path,
        second_checker,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await second.verify([entry()]))[0]

    assert second_checker.checked == [URL]
    assert second.stats.cache_hits == 0
    assert rerun.web_link_state == "ok"


async def test_second_run_reuses_the_url_cache(tmp_path: object) -> None:
    checker = FakeChecker({URL: live()})
    archive = FakeArchive({URL: "https://web.archive.org/web/2020/x"})
    first = make_verifier(tmp_path, checker, archive=archive)
    await first.verify([entry()])
    first.cache.save()

    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        archive=FakeArchive(),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]

    assert second.stats.checked == 0
    assert second.stats.cache_hits == 1
    assert updated.web_link_state == "ok"
    assert updated.wayback_link == "https://web.archive.org/web/2020/x"
    assert updated.verified_at is None


async def test_negative_discovery_is_cached(tmp_path: object) -> None:
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder()
    first = make_verifier(tmp_path, checker, finder=finder)
    await first.verify([entry()])
    first.cache.save()

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]

    assert len(finder.discovery_calls) == 1
    assert second_finder.discovery_calls == []
    assert second.stats.checked == 0
    assert updated.web_link_state == "broken"
    assert updated.alternative_link is None


async def test_transient_gemini_failure_keeps_previous_state(tmp_path: object) -> None:
    checker = FakeChecker({URL: live("https://other.example/", suspicious=True)})
    finder = FakeFinder(redirects=[None])
    cached = entry(
        web_link_state="ok",
        web_link_status="200",
        verified_at="2026-01-01T00:00:00+00:00",
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([cached]))[
        0
    ]

    assert updated.model_dump() == cached.model_dump()


async def test_alternative_is_cleared_when_the_link_recovers(tmp_path: object) -> None:
    stale = entry(
        alternative_link="https://old.example/guide",
        alternative_probability=0.9,
        alternative_reasoning="Old.",
    )

    updated = (
        await make_verifier(tmp_path, FakeChecker({URL: live()})).verify([stale])
    )[0]

    assert updated.web_link_state == "ok"
    assert updated.alternative_link is None
    assert updated.alternative_probability is None
    assert updated.alternative_reasoning is None


async def test_offline_guard_aborts_without_writing_the_cache(tmp_path: object) -> None:
    checker = FakeChecker({URL: CheckResult("connect_error", "broken")}, abort=True)
    verifier = make_verifier(tmp_path, checker)

    with pytest.raises(OfflineRunError):
        await verifier.verify([entry()])

    assert not (tmp_path / "cache.json").exists()  # type: ignore[operator]


def test_merge_updates_only_verified_entries() -> None:
    catalog = [entry("a"), entry("b"), entry("c")]
    verified = [entry("b", web_link_state="ok")]

    merged = merge_verified(catalog, verified)

    assert [item.web_link_state for item in merged] == [None, "ok", None]


def test_merge_is_fatal_for_unknown_ids() -> None:
    with pytest.raises(ValueError, match="not in catalog"):
        merge_verified([entry("a")], [entry("missing")])


def test_merge_is_fatal_for_duplicate_verified_ids() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        merge_verified([entry("a")], [entry("a"), entry("a")])


def test_merge_clears_verification_when_the_link_changed() -> None:
    catalog = [entry("a", web_link="https://example.org/new")]
    verified = [
        entry(
            "a",
            web_link="https://example.org/old",
            web_link_state="ok",
            web_link_status="200",
            verified_at="2026-01-01T00:00:00+00:00",
        )
    ]

    merged = merge_verified(catalog, verified)

    assert merged[0].web_link_state is None
    assert merged[0].web_link_status is None
    assert merged[0].verified_at is None


async def test_alternative_shared_by_three_entries_is_dropped(tmp_path: object) -> None:
    entries = [
        entry(f"guide-{index}", web_link=f"https://example.org/{index}")
        for index in range(3)
    ]
    shared_url = "https://hub.example/list"
    results = {item.web_link or "": CheckResult("404", "broken") for item in entries}
    results[shared_url] = live(shared_url)
    checker = FakeChecker(results)
    finder = FakeFinder(
        candidates={item.id: [Candidate(shared_url, 0.8)] for item in entries}
    )
    verifier = make_verifier(tmp_path, checker, finder=finder)

    result = await verifier.verify(entries)
    verifier.cache.save()

    assert all(item.alternative_link is None for item in result)
    assert all(
        item.alternative_note == "dropped: URL shared by three or more entries"
        for item in result
    )

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = await second.verify(entries)

    assert all(item.alternative_link is None for item in rerun)
    assert second_finder.discovery_calls == []


async def test_alternative_shared_by_two_entries_is_kept(tmp_path: object) -> None:
    entries = [
        entry(f"guide-{index}", web_link=f"https://example.org/{index}")
        for index in range(2)
    ]
    shared_url = "https://publisher.example/guide"
    results = {item.web_link or "": CheckResult("404", "broken") for item in entries}
    results[shared_url] = live(shared_url)
    checker = FakeChecker(results)
    finder = FakeFinder(
        candidates={item.id: [Candidate(shared_url, 0.9)] for item in entries}
    )

    result = await make_verifier(tmp_path, checker, finder=finder).verify(entries)

    assert [item.alternative_link for item in result] == [shared_url, shared_url]


async def test_cached_image_alternative_is_cleared(tmp_path: object) -> None:
    url = "https://example.org/guide"
    cache = CatalogCache(
        path=tmp_path / "cache.json",  # type: ignore[operator]
        now=lambda: NOW,
    )
    cache.update_entry(
        "Bats in flight",
        url,
        alternative_url="https://example.org/scan.jpg",
        alternative_probability=0.8,
        alternative_checked=True,
    )
    checker = FakeChecker({url: CheckResult("404", "broken")})
    verifier = make_verifier(tmp_path, checker, cache=cache)

    updated = (await verifier.verify([entry()]))[0]

    assert updated.alternative_link is None
    assert updated.alternative_probability is None
    assert updated.alternative_note == "ignored: blocked host or image file"
    assert checker.checked == [url]


async def test_discovery_tries_previous_alternative_before_searching(
    tmp_path: object,
) -> None:
    previous_url = "https://publisher.example/guide"
    cached = entry(
        alternative_link=previous_url,
        alternative_probability=0.7,
        alternative_reasoning="older result",
    )
    checker = FakeChecker({URL: CheckResult("404", "broken"), previous_url: live()})
    finder = FakeFinder(
        confirmations={previous_url: RedirectVerdict(True, "still matches")}
    )
    verifier = make_verifier(tmp_path, checker, finder=finder)

    updated = (await verifier.verify([cached]))[0]

    assert updated.alternative_link == previous_url
    assert updated.alternative_probability == 0.7
    assert updated.alternative_reasoning == "older result"
    assert updated.alternative_note == "confirmed: still matches"
    assert finder.discovery_calls == []
    assert finder.confirm_calls == [("guide", previous_url)]


async def test_cached_alternative_is_confirmed_before_reuse(tmp_path: object) -> None:
    alt_url = "https://publisher.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=FakeFinder(
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: None},
        ),
    )
    unconfirmed = (await first.verify([entry()]))[0]
    first.cache.save()
    assert unconfirmed.alternative_link == alt_url

    second_finder = FakeFinder(
        confirmations={alt_url: RedirectVerdict(True, "confirmed on rerun")}
    )
    second = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    confirmed = (await second.verify([entry()]))[0]
    second.cache.save()

    assert confirmed.alternative_link == alt_url
    assert confirmed.alternative_note == "confirmed: confirmed on rerun"
    assert second_finder.discovery_calls == []
    assert second_finder.confirm_calls == [("guide", alt_url)]

    third_finder = FakeFinder()
    third = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=third_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    reused = (await third.verify([entry()]))[0]

    assert reused.alternative_link == alt_url
    assert third_finder.confirm_calls == []


async def test_cached_alternative_is_dropped_when_confirmation_fails(
    tmp_path: object,
) -> None:
    alt_url = "https://publisher.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=FakeFinder(
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: None},
        ),
    )
    await first.verify([entry()])
    first.cache.save()

    second = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=FakeFinder(
            confirmations={alt_url: RedirectVerdict(False, "different book")}
        ),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]
    second.cache.save()

    assert updated.alternative_link is None
    assert updated.alternative_note == "rejected: different book"

    third_finder = FakeFinder()
    third = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=third_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await third.verify([entry()]))[0]

    assert rerun.alternative_link is None
    assert third_finder.confirm_calls == []
    assert third_finder.discovery_calls == []


async def test_confirmed_alternative_is_reused_without_another_call(
    tmp_path: object,
) -> None:
    alt_url = "https://publisher.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=FakeFinder(
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: RedirectVerdict(True, "official guide")},
        ),
    )
    await first.verify([entry()])
    first.cache.save()

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]

    assert updated.alternative_link == alt_url
    assert updated.alternative_note == "confirmed: official guide"
    assert second_finder.confirm_calls == []
    assert second_finder.discovery_calls == []


async def test_discovery_note_is_stored_with_the_alternative(tmp_path: object) -> None:
    alt_url = "https://publisher.example/guide"
    reasoning = "official product page for this handbook"
    finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.8)]},
        confirmations={alt_url: RedirectVerdict(True, reasoning)},
    )
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    verifier = make_verifier(tmp_path, checker, finder=finder)

    updated = (await verifier.verify([entry()]))[0]
    verifier.cache.save()

    assert updated.alternative_note == f"confirmed: {reasoning}"

    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await second.verify([entry()]))[0]
    assert rerun.alternative_note == f"confirmed: {reasoning}"


async def test_negative_search_note_is_stored(tmp_path: object) -> None:
    alt_url = "https://hub.example/list"
    finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.8)]},
        confirmations={alt_url: RedirectVerdict(False, "category index")},
    )
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    verifier = make_verifier(tmp_path, checker, finder=finder)

    updated = (await verifier.verify([entry()]))[0]
    verifier.cache.save()

    assert updated.alternative_link is None
    assert updated.alternative_note == "rejected: category index"

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await second.verify([entry()]))[0]

    assert rerun.alternative_link is None
    assert rerun.alternative_note == "rejected: category index"
    assert second_finder.discovery_calls == []


async def test_transient_discovery_preserves_existing_note(tmp_path: object) -> None:
    alt_url = "https://publisher.example/guide"
    existing = entry(
        web_link_state="broken",
        web_link_status="404",
        alternative_link=alt_url,
        alternative_probability=0.8,
        alternative_reasoning="Official guide.",
        alternative_note="confirmed: official product page",
        verified_at="2026-01-01T00:00:00+00:00",
    )
    finder = FakeFinder(candidates={"guide": None})
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            alt_url: CheckResult("503", "blocked", cacheable=False),
        }
    )
    verifier = make_verifier(tmp_path, checker, finder=finder)

    updated = (await verifier.verify([existing]))[0]
    verifier.cache.save()

    assert updated.alternative_link == alt_url
    assert updated.alternative_note == "confirmed: official product page"
    assert updated.verified_at == "2026-01-01T00:00:00+00:00"

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    await second.verify([existing])
    assert second_finder.confirm_calls == [("guide", alt_url)]


async def test_broken_link_with_alternative_falls_back_to_alternative_snapshot(
    tmp_path: object,
) -> None:
    alt_url = "https://new.example/guide"
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.9)]},
        confirmations={alt_url: RedirectVerdict(True, "matches")},
    )
    archive = FakeArchive(
        {
            URL: None,  # no original snapshot
            alt_url: "https://web.archive.org/web/2026/https://new.example/guide",
        }
    )
    verifier = make_verifier(tmp_path, checker, finder=finder, archive=archive)

    updated = (await verifier.verify([entry()]))[0]

    assert updated.web_link_state == "broken"
    assert updated.alternative_link == alt_url
    assert (
        updated.wayback_link
        == "https://web.archive.org/web/2026/https://new.example/guide"
    )
    assert verifier.cache.get_wayback(alt_url) == updated.wayback_link
    assert verifier.cache.get_wayback(URL) is None


async def test_broken_link_with_original_snapshot_keeps_original_wayback(
    tmp_path: object,
) -> None:
    alt_url = "https://new.example/guide"
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.9)]},
        confirmations={alt_url: RedirectVerdict(True, "matches")},
    )
    archive = FakeArchive(
        {
            URL: "https://web.archive.org/web/2020/https://example.org/guide",
            alt_url: "https://web.archive.org/web/2026/https://new.example/guide",
        }
    )
    verifier = make_verifier(tmp_path, checker, finder=finder, archive=archive)

    updated = (await verifier.verify([entry()]))[0]

    assert (
        updated.wayback_link
        == "https://web.archive.org/web/2020/https://example.org/guide"
    )
    assert alt_url not in archive.lookups


async def test_save_archive_captures_unarchived_alternative_link(
    tmp_path: object,
) -> None:
    alt_url = "https://new.example/guide"
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.9)]},
        confirmations={alt_url: RedirectVerdict(True, "matches")},
    )
    archive = FakeArchive(
        snapshots={URL: None, alt_url: None},
        save_result="https://web.archive.org/web/20261027/https://new.example/guide",
    )
    verifier = make_verifier(
        tmp_path, checker, finder=finder, archive=archive, save_archive=True
    )

    updated = (await verifier.verify([entry()]))[0]

    assert updated.wayback_link == archive.save_result
    assert archive.saves == [alt_url]
    assert verifier.stats.wayback_captures == 1
    assert verifier.cache.get_wayback(alt_url) == archive.save_result


async def test_entry_without_web_link_is_unchanged(tmp_path: object) -> None:
    checker = FakeChecker({})
    finder = FakeFinder()
    verifier = make_verifier(tmp_path, checker, finder=finder)
    unlinked = entry(web_link=None)

    updated = (await verifier.verify([unlinked]))[0]

    assert updated.model_dump() == unlinked.model_dump()
    assert checker.checked == []
    assert finder.discovery_calls == []


async def test_discovery_falls_back_when_first_candidate_is_dead(
    tmp_path: object,
) -> None:
    dead_url = "https://dead.example/guide"
    live_url = "https://live.example/guide"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            dead_url: CheckResult("404", "broken"),
            live_url: live(),
        }
    )
    finder = FakeFinder(
        candidates={
            "guide": [Candidate(dead_url, 0.9), Candidate(live_url, 0.8)],
        },
        confirmations={live_url: RedirectVerdict(True, "same guide")},
    )
    verifier = make_verifier(tmp_path, checker, finder=finder)

    updated = (await verifier.verify([entry()]))[0]

    assert updated.alternative_link == live_url
    assert updated.alternative_probability == 0.8
    assert updated.alternative_note == "confirmed: same guide"
    assert checker.checked == [URL, dead_url, live_url]
    assert verifier.stats.checked == 3


async def test_discovery_rejects_a_page_for_a_different_book(
    tmp_path: object,
) -> None:
    wrong_url = "https://shop.example/wrong-book"
    right_url = "https://shop.example/right-book"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            wrong_url: live(),
            right_url: live(),
        }
    )
    finder = FakeFinder(
        candidates={
            "guide": [Candidate(wrong_url, 0.9), Candidate(right_url, 0.8)],
        },
        confirmations={
            wrong_url: RedirectVerdict(False, "different title"),
            right_url: RedirectVerdict(True, "same guide"),
        },
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link == right_url
    assert updated.alternative_note == "confirmed: same guide"


async def test_discovery_falls_back_when_preferred_is_rejected(
    tmp_path: object,
) -> None:
    old_url = "https://old.example/guide"
    new_url = "https://new.example/guide"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            old_url: live(),
            new_url: live(),
        }
    )
    finder = FakeFinder(
        candidates={"guide": [Candidate(new_url, 0.8)]},
        confirmations={
            old_url: RedirectVerdict(False, "different page"),
            new_url: RedirectVerdict(True, "same guide"),
        },
    )
    cached = entry(alternative_link=old_url, alternative_probability=0.9)

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([cached]))[
        0
    ]

    assert updated.alternative_link == new_url
    assert finder.discovery_calls == ["guide"]
    assert finder.confirm_calls == [("guide", old_url), ("guide", new_url)]


async def test_discovery_keeps_live_candidate_when_confirmation_fails_transiently(
    tmp_path: object,
) -> None:
    alt_url = "https://shop.example/guide"
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.9)]},
        confirmations={alt_url: None},
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link == alt_url
    assert updated.alternative_note is None


async def test_discovery_rejects_private_addresses_without_checking(
    tmp_path: object,
) -> None:
    def private_dns(host: str, port: Any) -> list[tuple[Any, ...]]:
        if host == "intranet.example":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]
        return public_resolver(host, port)

    for private_url in ("http://127.0.0.1/guide", "https://intranet.example/guide"):
        checker = FakeChecker({URL: CheckResult("404", "broken")})
        finder = FakeFinder(candidates={"guide": [Candidate(private_url, 0.9)]})
        verifier = make_verifier(
            tmp_path,
            checker,
            finder=finder,
            cache=CatalogCache(
                path=tmp_path / f"cache-{hash(private_url)}.json",  # type: ignore[operator]
                now=lambda: NOW,
            ),
            resolver=private_dns,
        )

        updated = (await verifier.verify([entry()]))[0]

        assert updated.alternative_link is None
        assert updated.alternative_note == "ignored: private address"
        assert checker.checked == [URL]


@pytest.mark.parametrize(
    "candidate_url",
    [
        "https://example.org/",
        "https://example.org",
    ],
)
async def test_discovery_rejects_site_homepages(
    tmp_path: object, candidate_url: str
) -> None:
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder(candidates={"guide": [Candidate(candidate_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert updated.alternative_note == "ignored: site homepage"
    assert checker.checked == [URL]


@pytest.mark.parametrize(
    "candidate_url",
    [
        "https://example.org/guide.jpg",
        "https://example.org/image.aspx?File=guide.jpg&Size=400",
        "https://example.org/scan.PNG",
        "https://www.scribd.com/document/123",
    ],
)
async def test_discovery_rejects_blocked_hosts_and_image_urls(
    tmp_path: object, candidate_url: str
) -> None:
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder(candidates={"guide": [Candidate(candidate_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert updated.alternative_note == "ignored: blocked host or image file"
    assert checker.checked == [URL]


@pytest.mark.parametrize(
    ("candidate_url", "expected_note"),
    [
        ("https://user:secret@other.example/guide", "ignored: private address"),
        (URL, "ignored: same as the broken link"),
        (
            "https://www.example.org/guide/?utm_source=x#top",
            "ignored: same as the broken link",
        ),
        ("ftp://example.org/guide", "ignored: not an http link"),
    ],
)
async def test_discovery_rejects_unsafe_or_identical_urls(
    tmp_path: object, candidate_url: str, expected_note: str
) -> None:
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder(candidates={"guide": [Candidate(candidate_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert updated.alternative_note == expected_note
    assert checker.checked == [URL]


async def test_discovery_strips_tracking_and_uses_resolved_url(
    tmp_path: object,
) -> None:
    final_url = "https://example.org/final"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            "https://example.org/new": CheckResult("200", "ok", resolved_url=final_url),
        }
    )
    finder = FakeFinder(
        candidates={
            "guide": [
                Candidate(
                    "https://example.org/new?utm_source=gemini#top",
                    0.9,
                    "Official page.",
                )
            ]
        }
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link == final_url
    assert updated.alternative_probability == 0.9
    assert updated.alternative_reasoning == "Official page."
    assert checker.checked == [URL, "https://example.org/new"]


async def test_discovery_rejects_suspicious_redirects(tmp_path: object) -> None:
    hub_url = "https://example.org/hub"
    real_url = "https://example.org/real"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            hub_url: CheckResult(
                "200",
                "ok",
                resolved_url="https://example.org/shop",
                is_suspicious_redirect=True,
            ),
            real_url: live(),
        }
    )
    finder = FakeFinder(
        candidates={"guide": [Candidate(hub_url, 0.9), Candidate(real_url, 0.6)]},
        confirmations={real_url: RedirectVerdict(True, "same guide")},
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link == real_url
    assert updated.alternative_note == "confirmed: same guide"


@pytest.mark.parametrize(
    ("resolved_url", "expected_note"),
    [
        ("http://127.0.0.1/internal", "ignored: private address"),
        ("https://www.scribd.com/document/123", "ignored: blocked host or image file"),
        ("https://example.org/", "ignored: site homepage"),
        (URL, "ignored: same as the broken link"),
    ],
)
async def test_discovery_rejects_unsafe_redirect_targets(
    tmp_path: object, resolved_url: str, expected_note: str
) -> None:
    move_url = "https://example.org/move"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            move_url: CheckResult("200", "ok", resolved_url=resolved_url),
        }
    )
    finder = FakeFinder(candidates={"guide": [Candidate(move_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert updated.alternative_note == expected_note
    assert finder.confirm_calls == []


@respx.mock
async def test_primary_login_wall_redirect_marks_broken_without_confirm_redirect(
    tmp_path: object,
) -> None:
    source = "https://sites.google.com/site/mikesinsectkeys/Home/beetles"
    login_url = "https://accounts.google.com/v3/signin/identifier?continue=x"
    respx.get(source).mock(
        return_value=httpx.Response(302, headers={"location": login_url})
    )
    respx.get(login_url).mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<title>Sign in - Google Accounts</title>",
        )
    )
    finder = FakeFinder(candidates={"guide": []})
    async with httpx.AsyncClient(follow_redirects=True) as client:
        verifier = Verifier(
            cache=CatalogCache(
                path=tmp_path / "cache.json",  # type: ignore[operator]
                ttl_days=30,
                now=lambda: NOW,
            ),
            checker=HTTPChecker(client=client),
            finder=finder,
            wayback=FakeArchive(),
            resolver=public_resolver,
        )
        updated = (await verifier.verify([entry(web_link=source)]))[0]

    assert updated.web_link_state == "broken"
    assert updated.web_link_status == "redirect_mismatch"
    assert finder.redirect_calls == []


@pytest.mark.parametrize(
    ("candidate_url", "check_result"),
    [
        (
            "https://example.org/private-doc",
            CheckResult(
                "redirect_mismatch",
                "broken",
                resolved_url="https://accounts.google.com/v3/signin/identifier",
                is_suspicious_redirect=True,
            ),
        ),
        (
            "https://example.org/private-doc",
            CheckResult(
                "200",
                "ok",
                resolved_url="https://accounts.google.com/v3/signin/identifier",
            ),
        ),
        (
            "https://example.org/login",
            CheckResult("200", "ok"),
        ),
    ],
)
async def test_candidate_resolving_to_login_wall_is_rejected_without_confirmation(
    tmp_path: object, candidate_url: str, check_result: CheckResult
) -> None:
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            candidate_url: check_result,
        }
    )
    finder = FakeFinder(candidates={"guide": [Candidate(candidate_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert finder.confirm_calls == []


@pytest.mark.parametrize(
    "multi_url",
    [
        "https://www.field-studies-council.org/",
        "https://www.royensoc.co.uk/",
        "https://www.plantlife.org.uk/",
        "https://www.nhbs.com/",
        "https://www.pemberleybooks.com/",
        "https://www.summerfieldbooks.com/",
        "https://sites.google.com/",
    ],
)
async def test_discovery_rejects_multi_resource_publisher_homepages(
    tmp_path: object, multi_url: str
) -> None:
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder(candidates={"guide": [Candidate(multi_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert updated.alternative_note == "ignored: site homepage"
    assert checker.checked == [URL]
    assert finder.confirm_calls == []


@pytest.mark.parametrize(
    "standalone_url",
    [
        "https://standalone-key.example/",
        "https://standalone-key.example",
    ],
)
async def test_discovery_allows_standalone_domain_root_homepage_to_confirmation(
    tmp_path: object, standalone_url: str
) -> None:
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            standalone_url: live(),
        }
    )
    finder = FakeFinder(
        candidates={"guide": [Candidate(standalone_url, 0.9)]},
        confirmations={standalone_url: RedirectVerdict(True, "Dedicated site.")},
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link == standalone_url
    assert updated.alternative_note == "confirmed: Dedicated site."
    assert finder.confirm_calls == [("guide", standalone_url)]


async def test_discovery_confirms_200_candidate_with_cross_domain_redirect_or_suspicion(
    tmp_path: object,
) -> None:
    candidate_url = "https://old-publisher.example/bats"
    resolved_url = "https://new-publisher.example/bats-guide"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            candidate_url: CheckResult(
                "200",
                "ok",
                resolved_url=resolved_url,
                is_suspicious_redirect=True,
                page_title="Error tolerance and bat flight",
            ),
        }
    )
    finder = FakeFinder(
        candidates={"guide": [Candidate(candidate_url, 0.9)]},
        confirmations={resolved_url: RedirectVerdict(True, "Migrated guide.")},
    )

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link == resolved_url
    assert updated.alternative_note == "confirmed: Migrated guide."
    assert finder.confirm_calls == [("guide", resolved_url)]


@pytest.mark.parametrize(
    ("candidate_url", "check_result"),
    [
        (
            "https://other.example/deep/guide",
            CheckResult("200", "ok", resolved_url="https://other.example/"),
        ),
        (
            "https://other.example/shop/publications",
            CheckResult("200", "ok"),
        ),
        (
            "https://other.example/resources",
            CheckResult("200", "ok"),
        ),
        (
            "https://other.example/missing",
            CheckResult("200", "ok", page_title="404 Not Found"),
        ),
        (
            "https://other.example/missing-2",
            CheckResult("200", "ok", page_title="Site", page_h1="Page Not Found"),
        ),
    ],
)
async def test_discovery_rejects_same_host_root_hub_or_soft_404_before_confirmation(
    tmp_path: object, candidate_url: str, check_result: CheckResult
) -> None:
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            candidate_url: check_result,
        }
    )
    finder = FakeFinder(candidates={"guide": [Candidate(candidate_url, 0.9)]})

    updated = (await make_verifier(tmp_path, checker, finder=finder).verify([entry()]))[
        0
    ]

    assert updated.alternative_link is None
    assert finder.confirm_calls == []


async def test_transient_discover_failure_does_not_cache(tmp_path: object) -> None:
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder(candidates={"guide": None})
    first = make_verifier(tmp_path, checker, finder=finder)

    updated = (await first.verify([entry()]))[0]
    first.cache.save()

    assert updated.alternative_link is None
    assert updated.verified_at is None

    second_finder = FakeFinder(candidates={"guide": []})
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    await second.verify([entry()])

    assert second_finder.discovery_calls == ["guide"]


async def test_transient_candidate_check_records_retry_note_without_caching(
    tmp_path: object,
) -> None:
    slow_url = "https://slow.example/guide"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            slow_url: CheckResult("503", "blocked", cacheable=False),
        }
    )
    finder = FakeFinder(candidates={"guide": [Candidate(slow_url, 0.9)]})
    first = make_verifier(tmp_path, checker, finder=finder)

    updated = (await first.verify([entry()]))[0]
    first.cache.save()

    assert updated.alternative_link is None
    assert updated.alternative_note == "retry: transient check failure"
    assert updated.verified_at is None

    second_finder = FakeFinder(
        candidates={"guide": [Candidate(slow_url, 0.9)]},
        confirmations={slow_url: RedirectVerdict(True, "recovered")},
    )
    second = make_verifier(
        tmp_path,
        FakeChecker({slow_url: live()}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await second.verify([entry()]))[0]

    assert second_finder.discovery_calls == ["guide"]
    assert rerun.alternative_link == slow_url
    assert rerun.alternative_note == "confirmed: recovered"


async def test_rejected_preferred_url_is_cached_even_when_search_fails(
    tmp_path: object,
) -> None:
    hub_url = "https://hub.example/list"
    checker = FakeChecker({URL: CheckResult("404", "broken"), hub_url: live()})
    finder = FakeFinder(
        candidates={"guide": None},
        confirmations={hub_url: RedirectVerdict(False, "category index")},
    )
    first = make_verifier(tmp_path, checker, finder=finder)
    existing = entry(alternative_link=hub_url, alternative_probability=0.9)

    updated = (await first.verify([existing]))[0]
    first.cache.save()

    assert updated.alternative_link is None
    assert updated.alternative_note == "rejected: category index"

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await second.verify([entry()]))[0]

    assert rerun.alternative_link is None
    assert rerun.alternative_note == "rejected: category index"
    assert second_finder.discovery_calls == []


async def test_candidate_checks_use_url_cache_and_increment_stats(
    tmp_path: object,
) -> None:
    url_a = "https://example.org/a"
    url_b = "https://example.org/b"
    shared_candidate = "https://shared.example/guide"
    checker = FakeChecker(
        {
            url_a: CheckResult("404", "broken"),
            url_b: CheckResult("404", "broken"),
            shared_candidate: live(),
        }
    )
    finder = FakeFinder(
        candidates={
            "a": [Candidate(shared_candidate, 0.9)],
            "b": [Candidate(shared_candidate, 0.8)],
        },
        confirmations={shared_candidate: RedirectVerdict(True, "matches")},
    )
    verifier = make_verifier(tmp_path, checker, finder=finder, concurrency=1)

    result = await verifier.verify(
        [entry("a", web_link=url_a), entry("b", web_link=url_b)]
    )

    assert [item.alternative_link for item in result] == [
        shared_candidate,
        shared_candidate,
    ]
    assert len(checker.checked) == 3
    assert set(checker.checked) == {url_a, url_b, shared_candidate}
    assert verifier.stats.checked == 3
    assert verifier.stats.cache_hits == 1


async def test_offline_guard_aborts_during_candidate_check(tmp_path: object) -> None:
    alt_url = "https://new.example/guide"

    class CandidateAbortChecker(FakeChecker):
        def should_abort(self) -> bool:
            return len(self.checked) >= 2

    checker = CandidateAbortChecker(
        {
            URL: CheckResult("404", "broken"),
            alt_url: CheckResult("connect_error", "broken", cacheable=False),
        }
    )
    finder = FakeFinder(candidates={"guide": [Candidate(alt_url, 0.9)]})
    verifier = make_verifier(tmp_path, checker, finder=finder)

    with pytest.raises(OfflineRunError):
        await verifier.verify([entry()])


async def test_reconfirm_drops_dead_cached_alternative_with_rejected_note(
    tmp_path: object,
) -> None:
    alt_url = "https://publisher.example/guide"
    cache = CatalogCache(
        path=tmp_path / "cache.json",  # type: ignore[operator]
        now=lambda: NOW,
    )
    cache.put_check(URL, CheckResult("404", "broken"))
    cache.update_entry(
        "Bats in flight",
        URL,
        alternative_url=alt_url,
        alternative_probability=0.9,
        alternative_checked=True,
        alternative_confirmed=False,
    )
    cache.save()

    finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({alt_url: CheckResult("404", "broken")}),
        finder=finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]
    second.cache.save()

    assert updated.alternative_link is None
    assert updated.alternative_note == "rejected: link returned 404"
    assert finder.confirm_calls == []


async def test_reconfirm_rejects_redirect_to_private_address(
    tmp_path: object,
) -> None:
    alt_url = "https://publisher.example/guide"
    cache = CatalogCache(
        path=tmp_path / "cache.json",  # type: ignore[operator]
        now=lambda: NOW,
    )
    cache.put_check(URL, CheckResult("404", "broken"))
    cache.update_entry(
        "Bats in flight",
        URL,
        alternative_url=alt_url,
        alternative_probability=0.9,
        alternative_checked=True,
        alternative_confirmed=False,
    )
    cache.save()

    finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker(
            {
                alt_url: CheckResult(
                    "200", "ok", resolved_url="http://127.0.0.1/internal"
                )
            }
        ),
        finder=finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]

    assert updated.alternative_link is None
    assert updated.alternative_note == "ignored: private address"
    assert finder.confirm_calls == []


async def test_reconfirm_transient_failure_records_retry_note_without_caching(
    tmp_path: object,
) -> None:
    alt_url = "https://publisher.example/guide"
    cache = CatalogCache(
        path=tmp_path / "cache.json",  # type: ignore[operator]
        now=lambda: NOW,
    )
    cache.update_entry(
        "Bats in flight",
        URL,
        alternative_url=alt_url,
        alternative_probability=0.9,
        alternative_checked=True,
        alternative_confirmed=False,
    )
    cache.put_check(URL, CheckResult("404", "broken"))
    cache.save()

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({alt_url: CheckResult("503", "blocked", cacheable=False)}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    updated = (await second.verify([entry()]))[0]
    second.cache.save()

    assert updated.alternative_link == alt_url
    assert updated.alternative_note == "retry: transient check failure"
    assert second_finder.confirm_calls == []

    third_finder = FakeFinder(
        confirmations={alt_url: RedirectVerdict(True, "verified after retry")}
    )
    third = make_verifier(
        tmp_path,
        FakeChecker({alt_url: live()}),
        finder=third_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    confirmed = (await third.verify([entry()]))[0]

    assert confirmed.alternative_link == alt_url
    assert confirmed.alternative_note == "confirmed: verified after retry"
    assert third_finder.confirm_calls == [("guide", alt_url)]


@pytest.mark.parametrize(
    ("bad_url", "expected_note"),
    [
        ("https://example.org/", "ignored: site homepage"),
        ("https://example.org/scan.jpg", "ignored: blocked host or image file"),
        ("https://www.scribd.com/document/123", "ignored: blocked host or image file"),
        (URL, "ignored: same as the broken link"),
        ("ftp://example.org/guide", "ignored: not an http link"),
    ],
)
async def test_confirmed_cached_alternative_is_filtered_by_pure_url_policy(
    tmp_path: object, bad_url: str, expected_note: str
) -> None:
    cache = CatalogCache(
        path=tmp_path / "cache.json",  # type: ignore[operator]
        now=lambda: NOW,
    )
    cache.update_entry(
        "Bats in flight",
        URL,
        alternative_url=bad_url,
        alternative_probability=0.9,
        alternative_note="confirmed: legacy match",
        alternative_checked=True,
        alternative_confirmed=True,
    )
    checker = FakeChecker({URL: CheckResult("404", "broken")})
    finder = FakeFinder()
    verifier = make_verifier(tmp_path, checker, finder=finder, cache=cache)

    updated = (await verifier.verify([entry()]))[0]
    verifier.cache.save()

    assert updated.alternative_link is None
    assert updated.alternative_note == expected_note
    assert checker.checked == [URL]
    assert finder.confirm_calls == []
    assert finder.discovery_calls == []

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    rerun = (await second.verify([entry()]))[0]

    assert rerun.alternative_link is None
    assert rerun.alternative_note == expected_note
    assert second_finder.discovery_calls == []


async def test_refresh_forces_fresh_check_and_preserves_wayback_links(
    tmp_path: object,
) -> None:
    snapshot = "https://web.archive.org/web/2020/https://example.org/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: live()}),
        archive=FakeArchive({URL: snapshot}),
    )
    initial = (await first.verify([entry()]))[0]
    first.cache.save()
    assert initial.wayback_link == snapshot

    moved_url = "https://example.org/guide-v2"
    refresh_checker = FakeChecker({URL: live(moved_url)})
    refreshed_verifier = make_verifier(
        tmp_path,
        refresh_checker,
        archive=FakeArchive({}),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
        refresh=True,
    )
    refreshed = (await refreshed_verifier.verify([entry()]))[0]
    refreshed_verifier.cache.save()

    assert refresh_checker.checked == [URL]
    assert refreshed_verifier.stats.checked == 1
    assert refreshed_verifier.stats.cache_hits == 0
    assert refreshed.web_link_resolved == moved_url
    assert refreshed.wayback_link == snapshot

    cached_verifier = make_verifier(
        tmp_path,
        FakeChecker({}),
        archive=FakeArchive({}),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
    )
    reused = (await cached_verifier.verify([entry()]))[0]

    assert cached_verifier.stats.checked == 0
    assert cached_verifier.stats.cache_hits == 1
    assert reused.web_link_resolved == moved_url
    assert reused.wayback_link == snapshot


async def test_refresh_preserves_alternative_wayback_link(tmp_path: object) -> None:
    alt_url = "https://new.example/guide"
    alt_snapshot = "https://web.archive.org/web/2026/https://new.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=FakeFinder(
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: RedirectVerdict(True, "matches")},
        ),
        archive=FakeArchive({URL: None, alt_url: alt_snapshot}),
    )
    initial = (await first.verify([entry()]))[0]
    first.cache.save()
    assert initial.wayback_link == alt_snapshot

    refresh_checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()})
    refresh_finder = FakeFinder(
        candidates={"guide": [Candidate(alt_url, 0.9)]},
        confirmations={alt_url: RedirectVerdict(True, "still matches")},
    )
    refreshed = (
        await make_verifier(
            tmp_path,
            refresh_checker,
            finder=refresh_finder,
            archive=FakeArchive({}),
            cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),  # type: ignore[operator]
            refresh=True,
        ).verify([initial])
    )[0]

    assert refresh_checker.checked == [URL, alt_url]
    assert refreshed.alternative_link == alt_url
    assert refreshed.wayback_link == alt_snapshot


async def test_refresh_clears_stale_redirect_verdict_when_link_becomes_404(
    tmp_path: Path,
) -> None:
    alt_url = "https://new.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker(
            {URL: live("https://other.example/", suspicious=True), alt_url: live()}
        ),
        finder=FakeFinder(
            redirects=[RedirectVerdict(False, "Generic homepage.")],
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: RedirectVerdict(True, "matches")},
        ),
    )
    initial = (await first.verify([entry()]))[0]
    first.cache.save()
    assert initial.web_link_status == "redirect_mismatch"

    refreshed_verifier = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken")}),
        finder=FakeFinder(),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),
        refresh=True,
    )
    refreshed = (await refreshed_verifier.verify([initial]))[0]
    refreshed_verifier.cache.save()

    assert refreshed.web_link_state == "broken"
    assert refreshed.web_link_status == "404"
    reloaded = CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW)
    record = reloaded.get_entry("Bats in flight", URL)
    assert record is not None
    assert record.redirect_is_match is None
    assert record.redirect_reason is None


async def test_refresh_clears_stale_redirect_and_alternative_when_link_recovers(
    tmp_path: Path,
) -> None:
    alt_url = "https://new.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker(
            {URL: live("https://other.example/", suspicious=True), alt_url: live()}
        ),
        finder=FakeFinder(
            redirects=[RedirectVerdict(False, "Generic homepage.")],
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: RedirectVerdict(True, "matches")},
        ),
    )
    initial = (await first.verify([entry()]))[0]
    first.cache.save()
    assert initial.web_link_status == "redirect_mismatch"

    refreshed_verifier = make_verifier(
        tmp_path,
        FakeChecker({URL: live()}),
        finder=FakeFinder(),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),
        refresh=True,
    )
    refreshed = (await refreshed_verifier.verify([initial]))[0]
    refreshed_verifier.cache.save()

    assert refreshed.web_link_state == "ok"
    assert refreshed.alternative_link is None
    reloaded = CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW)
    assert reloaded.get_entry("Bats in flight", URL) is None
    payload = json.loads((tmp_path / "cache.json").read_text(encoding="utf-8"))
    assert payload["entries"] == {}


async def test_recovery_without_alternative_clears_stale_redirect_verdict(
    tmp_path: Path,
) -> None:
    current = NOW
    cache = CatalogCache(path=tmp_path / "cache.json", ttl_days=30, now=lambda: current)
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: live("https://other.example/", suspicious=True)}),
        finder=FakeFinder(redirects=[RedirectVerdict(False, "Generic homepage.")]),
        cache=cache,
    )
    initial = (await first.verify([entry()]))[0]
    first.cache.save()
    assert initial.web_link_status == "redirect_mismatch"

    # Simulate URL-tier cache invalidation before Entry-tier expires,
    # then a non-redirecting 200 OK recovery without --refresh.
    reloaded = CatalogCache.load(
        tmp_path / "cache.json",
        ttl_days=30,
        now=lambda: current,
    )
    reloaded.urls.clear()
    second = make_verifier(
        tmp_path,
        FakeChecker({URL: live()}),
        finder=FakeFinder(),
        cache=reloaded,
    )
    recovered = (await second.verify([initial]))[0]
    second.cache.save()

    assert recovered.web_link_state == "ok"
    assert recovered.alternative_link is None
    assert recovered.alternative_note is None
    final_cache = CatalogCache.load(tmp_path / "cache.json", now=lambda: current)
    assert final_cache.get_entry("Bats in flight", URL) is None
    payload = json.loads((tmp_path / "cache.json").read_text(encoding="utf-8"))
    assert payload["entries"] == {}


async def test_refresh_redirect_with_transient_discovery_keeps_cached_alternative(
    tmp_path: Path,
) -> None:
    alt_url = "https://new.example/guide"
    first = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), alt_url: live()}),
        finder=FakeFinder(
            candidates={"guide": [Candidate(alt_url, 0.9)]},
            confirmations={alt_url: RedirectVerdict(True, "matches")},
        ),
    )
    initial = (await first.verify([entry()]))[0]
    first.cache.save()

    second = make_verifier(
        tmp_path,
        FakeChecker(
            {
                URL: live("https://other.example/", suspicious=True),
                alt_url: CheckResult("503", "blocked", cacheable=False),
            }
        ),
        finder=FakeFinder(
            redirects=[RedirectVerdict(False, "Generic homepage.")],
            candidates={"guide": None},
        ),
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),
        refresh=True,
    )
    updated = (await second.verify([initial]))[0]
    second.cache.save()

    assert updated.web_link_status == "redirect_mismatch"
    assert updated.alternative_link == alt_url
    reloaded = CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW)
    record = reloaded.get_entry("Bats in flight", URL)
    assert record is not None
    assert record.redirect_is_match is False
    assert record.redirect_reason == "Generic homepage."
    assert record.alternative_url == alt_url
    assert record.alternative_confirmed is True


async def test_gemini_semaphore_is_not_held_during_candidate_http_checks(
    tmp_path: object,
) -> None:
    broken_url = "https://example.org/broken"
    redirect_url = "https://example.org/redirect"
    candidate_url = "https://slow.example/guide"
    candidate_started = asyncio.Event()
    allow_candidate = asyncio.Event()

    class CoordinatedChecker(FakeChecker):
        async def check(
            self, url: str, *, entry_title: str | None = None
        ) -> CheckResult:
            self.checked.append(url)
            if url == candidate_url:
                candidate_started.set()
                await allow_candidate.wait()
                return live()
            return self.results[url]

    class CoordinatedFinder(FakeFinder):
        async def verify_redirect(self, **kwargs: object) -> RedirectVerdict | None:
            await candidate_started.wait()
            allow_candidate.set()
            return RedirectVerdict(True, "matched")

    checker = CoordinatedChecker(
        {
            broken_url: CheckResult("404", "broken"),
            redirect_url: live("https://other.example/guide", suspicious=True),
        }
    )
    finder = CoordinatedFinder(
        candidates={"a": [Candidate(candidate_url, 0.9)]},
        confirmations={candidate_url: RedirectVerdict(True, "same guide")},
    )
    verifier = make_verifier(
        tmp_path,
        checker,
        finder=finder,
        concurrency=2,
        gemini_concurrency=1,
    )

    result = await asyncio.wait_for(
        verifier.verify(
            [
                entry("a", web_link=broken_url),
                entry("b", web_link=redirect_url),
            ]
        ),
        timeout=1.0,
    )

    assert [item.web_link_state for item in result] == ["broken", "ok"]
    assert result[0].alternative_link == candidate_url


def test_verify_config_resolves_model_names() -> None:
    default = VerifyConfig()
    assert default.verification_model_name == "gemini-3.1-flash-lite"
    assert default.discovery_model_name == "gemini-3.1-flash-lite"

    shared = VerifyConfig(model="gemini-3.5-flash")
    assert shared.verification_model_name == "gemini-3.5-flash"
    assert shared.discovery_model_name == "gemini-3.5-flash"

    split = VerifyConfig(
        model="gemini-3.5-flash",
        verification_model="gemini-3.1-flash-lite",
        discovery_model="gemini-3.8-flash",
    )
    assert split.verification_model_name == "gemini-3.1-flash-lite"
    assert split.discovery_model_name == "gemini-3.8-flash"


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"sample": 2, "limit": 1}, "--sample and --limit are mutually exclusive"),
        ({"sample": 0}, "--sample must be at least 1"),
        ({"limit": 0}, "--limit must be at least 1"),
        ({"min_prob": -0.1}, "--min-prob must be between 0 and 1"),
        ({"min_prob": 1.1}, "--min-prob must be between 0 and 1"),
        ({"concurrency": 0}, "--concurrency must be at least 1"),
        ({"wayback_concurrency": 0}, "--wayback-concurrency must be at least 1"),
        ({"gemini_concurrency": 0}, "--gemini-concurrency must be at least 1"),
        ({"timeout": 0.0}, "--timeout must be positive"),
        ({"timeout": -5.0}, "--timeout must be positive"),
        ({"cache_ttl_days": -1}, "--cache-ttl-days must not be negative"),
        ({"max_searches": -1}, "--max-searches must not be negative"),
    ],
)
def test_verify_config_validate_rejects_invalid_options(
    overrides: dict[str, Any], expected: str
) -> None:
    config = VerifyConfig(**overrides)
    assert config.validate() == expected


def test_verify_config_validate_accepts_boundary_values() -> None:
    config = VerifyConfig(min_prob=0.0, cache_ttl_days=0, max_searches=0, timeout=0.1)
    assert config.validate() is None


def test_verify_config_select_targets_filters_broken_before_limit_and_sample() -> None:
    entries = [
        entry("ok-1", web_link_state="ok"),
        entry("broken-1", web_link_state="broken"),
        entry("broken-2", web_link_state="broken"),
        entry("broken-3", web_link_state="broken"),
    ]

    limited = VerifyConfig(only_broken=True, limit=2).select_targets(entries)
    assert [item.id for item in limited] == ["broken-1", "broken-2"]

    sampled = VerifyConfig(only_broken=True, sample=2, seed=7).select_targets(entries)
    assert len(sampled) == 2
    assert all(item.web_link_state == "broken" for item in sampled)


class CloseableChecker(FakeChecker):
    def __init__(self, results: dict[str, CheckResult], *, abort: bool = False) -> None:
        super().__init__(results, abort=abort)
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class CloseableArchive(FakeArchive):
    def __init__(self, snapshots: dict[str, str | None] | None = None) -> None:
        super().__init__(snapshots)
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class RunFakeGenerator:
    def __init__(self, script: list[GenerationResult]) -> None:
        self.script = list(script)
        self.calls: list[tuple[str, bool]] = []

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
        self.calls.append((model, search))
        return self.script.pop(0)


async def test_run_verification_rejects_invalid_config(tmp_path: Path) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    config = VerifyConfig(sample=2, limit=1, cache_file=cache_file, cost_file=cost_file)

    with pytest.raises(ValueError, match="mutually exclusive"):
        await run_verification([entry()], config)

    assert not cache_file.exists()
    assert not cost_file.exists()


async def test_run_verification_selects_merges_saves_cache_closes_and_tracks_cost(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    entries = [
        entry("a", web_link="https://example.org/a"),
        entry("b", web_link="https://example.org/b"),
        entry("c", web_link="https://example.org/c"),
    ]
    checker = CloseableChecker(
        {
            "https://example.org/a": live(),
            "https://example.org/b": live(),
        }
    )
    archive = CloseableArchive()
    config = VerifyConfig(
        command="verify",
        limit=2,
        cache_file=cache_file,
        cost_file=cost_file,
    )

    merged, stats = await run_verification(
        entries,
        config,
        deps=VerifyDeps(checker=checker, finder=FakeFinder(), wayback=archive),
    )

    assert [item.web_link_state for item in merged] == ["ok", "ok", None]
    assert stats.checked == 2
    assert stats.cost_summary is not None
    assert "idsignpost verify cost breakdown:" in stats.cost_summary
    assert checker.closed is True
    assert archive.closed is True
    assert cache_file.exists()
    assert len(CatalogCache.load(cache_file).urls) == 2
    cost_payload = json.loads(cost_file.read_text(encoding="utf-8"))
    assert len(cost_payload["runs"]) == 1
    assert cost_payload["runs"][0]["command"] == "verify"


async def test_run_verification_saves_cache_and_closes_on_keyboard_interrupt(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    first_url = "https://example.org/first"
    second_url = "https://example.org/second"

    class InterruptingChecker(CloseableChecker):
        async def check(
            self, url: str, *, entry_title: str | None = None
        ) -> CheckResult:
            self.checked.append(url)
            if url == second_url:
                raise KeyboardInterrupt
            return live()

    checker = InterruptingChecker({})
    archive = CloseableArchive()
    config = VerifyConfig(
        concurrency=1,
        cache_file=cache_file,
        cost_file=cost_file,
    )

    with pytest.raises(KeyboardInterrupt):
        await run_verification(
            [
                entry("first", web_link=first_url),
                entry("second", web_link=second_url),
            ],
            config,
            deps=VerifyDeps(checker=checker, finder=FakeFinder(), wayback=archive),
        )

    assert checker.closed is True
    assert archive.closed is True
    assert cache_file.exists()
    assert CatalogCache.load(cache_file).get_check(first_url) is not None
    assert not cost_file.exists()


@pytest.mark.parametrize(
    ("abort_exc", "prompt_tokens", "output_tokens"),
    [
        (KeyboardInterrupt, 100, 20),
        (asyncio.CancelledError, 80, 15),
    ],
)
async def test_run_verification_flushes_costs_on_abort_after_gemini_call(
    tmp_path: Path,
    abort_exc: type[BaseException],
    prompt_tokens: int,
    output_tokens: int,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    first_url = "https://example.org/moved"
    second_url = "https://example.org/second"

    class AbortingChecker(CloseableChecker):
        async def check(
            self, url: str, *, entry_title: str | None = None
        ) -> CheckResult:
            self.checked.append(url)
            if url == second_url:
                raise abort_exc()
            return self.results[url]

    checker = AbortingChecker(
        {first_url: live("https://other.example/guide", suspicious=True)}
    )
    generator = RunFakeGenerator(
        [
            GenerationResult(
                text='{"is_match": true, "reasoning": "Moved host."}',
                prompt_tokens=prompt_tokens,
                output_tokens=output_tokens,
            )
        ]
    )
    config = VerifyConfig(
        command="verify",
        concurrency=1,
        cache_file=cache_file,
        cost_file=cost_file,
    )

    with pytest.raises(abort_exc):
        await run_verification(
            [
                entry("first", web_link=first_url),
                entry("second", web_link=second_url),
            ],
            config,
            deps=VerifyDeps(
                checker=checker,
                wayback=CloseableArchive(),
                generator=generator,
                resolver=public_resolver,
            ),
        )

    assert cache_file.exists()
    assert cost_file.exists()
    payload = json.loads(cost_file.read_text(encoding="utf-8"))
    assert len(payload["runs"]) == 1
    assert payload["runs"][0]["command"] == "verify"
    assert payload["runs"][0]["calls"] == 1
    assert payload["runs"][0]["prompt_tokens"] == prompt_tokens
    assert payload["runs"][0]["output_tokens"] == output_tokens
    assert payload["runs"][0]["cost_usd"] > 0


async def test_run_verification_leaves_existing_cost_file_untouched_on_zero_call_abort(
    tmp_path: Path,
) -> None:
    from idsignpost.cost import SessionCostTracker

    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    prior_tracker = SessionCostTracker(path=cost_file)
    prior_tracker.record_call(
        operation="redirect_verification",
        model="gemini-3.1-flash-lite",
        prompt_tokens=100,
        output_tokens=10,
    )
    prior_tracker.finish_run(command="verify")
    before_text = cost_file.read_text(encoding="utf-8")

    class InterruptingChecker(CloseableChecker):
        async def check(
            self, url: str, *, entry_title: str | None = None
        ) -> CheckResult:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        await run_verification(
            [entry()],
            VerifyConfig(cache_file=cache_file, cost_file=cost_file),
            deps=VerifyDeps(
                checker=InterruptingChecker({}),
                finder=FakeFinder(),
                wayback=CloseableArchive(),
            ),
        )
    assert cost_file.read_text(encoding="utf-8") == before_text

    with pytest.raises(OfflineRunError):
        await run_verification(
            [entry()],
            VerifyConfig(cache_file=cache_file, cost_file=cost_file),
            deps=VerifyDeps(
                checker=CloseableChecker({}, abort=True),
                finder=FakeFinder(),
                wayback=CloseableArchive(),
            ),
        )
    assert cost_file.read_text(encoding="utf-8") == before_text


async def test_run_verification_skips_cache_save_on_offline_abort(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    checker = CloseableChecker({}, abort=True)
    archive = CloseableArchive()
    config = VerifyConfig(cache_file=cache_file, cost_file=cost_file)

    with pytest.raises(OfflineRunError):
        await run_verification(
            [entry()],
            config,
            deps=VerifyDeps(checker=checker, finder=FakeFinder(), wayback=archive),
        )

    assert checker.closed is True
    assert archive.closed is True
    assert not cache_file.exists()
    assert not cost_file.exists()


async def test_run_verification_flushes_costs_on_offline_abort_after_gemini_call(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    first_url = "https://example.org/moved"
    second_url = "https://example.org/second"

    class AbortingAfterFirstChecker(CloseableChecker):
        def should_abort(self) -> bool:
            return second_url in self.checked

    checker = AbortingAfterFirstChecker(
        {
            first_url: live("https://other.example/guide", suspicious=True),
            second_url: CheckResult("connect_error", "broken", cacheable=False),
        }
    )
    generator = RunFakeGenerator(
        [
            GenerationResult(
                text='{"is_match": true, "reasoning": "Moved host."}',
                prompt_tokens=120,
                output_tokens=30,
            )
        ]
    )
    config = VerifyConfig(
        command="verify",
        concurrency=1,
        cache_file=cache_file,
        cost_file=cost_file,
    )

    with pytest.raises(OfflineRunError):
        await run_verification(
            [
                entry("first", web_link=first_url),
                entry("second", web_link=second_url),
            ],
            config,
            deps=VerifyDeps(
                checker=checker,
                wayback=CloseableArchive(),
                generator=generator,
                resolver=public_resolver,
            ),
        )

    assert checker.closed is True
    assert not cache_file.exists()
    assert cost_file.exists()
    payload = json.loads(cost_file.read_text(encoding="utf-8"))
    assert len(payload["runs"]) == 1
    assert payload["runs"][0]["command"] == "verify"
    assert payload["runs"][0]["calls"] == 1
    assert payload["runs"][0]["prompt_tokens"] == 120
    assert payload["runs"][0]["output_tokens"] == 30
    assert payload["runs"][0]["cost_usd"] > 0


async def test_run_verification_wires_models_and_max_searches_to_gemini_finder(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    redirect_url = "https://example.org/moved"
    broken_one = "https://example.org/broken-1"
    broken_two = "https://example.org/broken-2"
    alt_url = "https://replacement.example/guide"

    checker = CloseableChecker(
        {
            redirect_url: live("https://other.example/guide", suspicious=True),
            broken_one: CheckResult("404", "broken"),
            broken_two: CheckResult("404", "broken"),
            alt_url: live(),
        }
    )
    generator = RunFakeGenerator(
        [
            GenerationResult(
                text='{"is_match": true, "reasoning": "Moved host."}',
                prompt_tokens=100,
                output_tokens=20,
            ),
            GenerationResult(
                text=json.dumps(
                    {
                        "candidates": [
                            {
                                "url": alt_url,
                                "probability": 0.9,
                                "reasoning": "Official page.",
                            }
                        ]
                    }
                ),
                prompt_tokens=200,
                output_tokens=50,
                search_queries=1,
            ),
            GenerationResult(
                text='{"is_match": true, "reasoning": "Matches guide."}',
                prompt_tokens=150,
                output_tokens=25,
            ),
        ]
    )
    config = VerifyConfig(
        command="run",
        concurrency=1,
        cache_file=cache_file,
        cost_file=cost_file,
        model="gemini-3.5-flash",
        verification_model="gemini-3.1-flash-lite",
        discovery_model="gemini-3.8-flash",
        max_searches=1,
    )

    merged, stats = await run_verification(
        [
            entry("redir", web_link=redirect_url),
            entry("b1", web_link=broken_one),
            entry("b2", web_link=broken_two),
        ],
        config,
        deps=VerifyDeps(
            checker=checker,
            wayback=CloseableArchive(),
            generator=generator,
            resolver=public_resolver,
        ),
    )

    assert generator.calls == [
        ("gemini-3.1-flash-lite", False),
        ("gemini-3.8-flash", True),
        ("gemini-3.1-flash-lite", False),
    ]
    assert merged[0].web_link_state == "ok"
    assert merged[1].alternative_link == alt_url
    assert merged[2].alternative_link is None
    assert merged[2].alternative_note == "search failed"
    assert stats.cost_summary is not None
    assert "idsignpost run cost breakdown:" in stats.cost_summary
    cost_payload = json.loads(cost_file.read_text(encoding="utf-8"))
    assert cost_payload["runs"][0]["calls"] == 3
    assert cost_payload["runs"][0]["search_queries"] == 1


async def test_garbled_gemini_redirect_flag_preserves_previous_state(
    tmp_path: Path,
) -> None:
    checker = CloseableChecker({URL: live("https://other.example/", suspicious=True)})
    generator = RunFakeGenerator(
        [
            GenerationResult(
                text='{"is_match": "uncertain", "reasoning": "ambiguous"}',
                prompt_tokens=50,
                output_tokens=10,
            )
        ]
    )
    cached = entry(
        web_link_state="ok",
        web_link_status="200",
        verified_at="2026-01-01T00:00:00+00:00",
    )
    config = VerifyConfig(
        command="run",
        concurrency=1,
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
        verification_model="gemini-3.1-flash-lite",
    )

    merged, _ = await run_verification(
        [cached],
        config,
        deps=VerifyDeps(
            checker=checker,
            wayback=CloseableArchive(),
            generator=generator,
            resolver=public_resolver,
        ),
    )

    assert merged[0].model_dump() == cached.model_dump()


async def test_run_verification_save_archive_requires_ia_keys_by_default(
    tmp_path: Path,
) -> None:
    config = VerifyConfig(
        save_archive=True,
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )

    with pytest.raises(ValueError, match="IA_ACCESS_KEY and IA_SECRET_KEY"):
        await run_verification(
            [entry()],
            config,
            deps=VerifyDeps(
                checker=CloseableChecker({URL: live()}),
                finder=FakeFinder(),
            ),
        )


async def test_run_verification_wires_ia_keys_and_no_ia_keys_fallback(
    tmp_path: Path,
) -> None:
    from idsignpost.wayback import AVAILABILITY_URL, SAVE_URL, SPN2_SAVE_URL

    with respx.mock:
        respx.get(AVAILABILITY_URL).mock(
            return_value=httpx.Response(200, json={"archived_snapshots": {}})
        )
        spn2_route = respx.post(SPN2_SAVE_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "status": "success",
                    "timestamp": "20261123000000",
                    "original_url": URL,
                },
            )
        )
        anon_route = respx.get(f"{SAVE_URL}{URL}").mock(
            return_value=httpx.Response(
                200,
                headers={
                    "content-location": f"/web/20261123000001/{URL}",
                },
            )
        )

        auth_config = VerifyConfig(
            save_archive=True,
            ia_access_key="ia-access",
            ia_secret_key="ia-secret",
            cache_file=tmp_path / "auth-cache.json",
            cost_file=tmp_path / "auth-costs.json",
        )
        auth_merged, _ = await run_verification(
            [entry()],
            auth_config,
            deps=VerifyDeps(
                checker=CloseableChecker({URL: live()}),
                finder=FakeFinder(),
            ),
        )
        assert (
            auth_merged[0].wayback_link
            == f"https://web.archive.org/web/20261123000000/{URL}"
        )
        assert spn2_route.call_count == 1
        assert anon_route.call_count == 0

        fallback_config = VerifyConfig(
            save_archive=True,
            no_ia_keys=True,
            ia_access_key="ia-access",
            ia_secret_key="ia-secret",
            cache_file=tmp_path / "anon-cache.json",
            cost_file=tmp_path / "anon-costs.json",
        )
        anon_merged, _ = await run_verification(
            [entry()],
            fallback_config,
            deps=VerifyDeps(
                checker=CloseableChecker({URL: live()}),
                finder=FakeFinder(),
            ),
        )
        assert (
            anon_merged[0].wayback_link
            == f"https://web.archive.org/web/20261123000001/{URL}"
        )
        assert anon_route.call_count == 1


async def test_duplicate_entries_with_same_normalized_title_share_discovery_and_confirmation(
    tmp_path: Path,
) -> None:
    alt_url = "https://new.example/bats-guide"
    checker = FakeChecker({URL: CheckResult("404", "broken"), alt_url: live(alt_url)})
    finder = FakeFinder(
        candidates={"bats-1": [Candidate(alt_url, 0.92, "Moved to new page.")]},
        confirmations={alt_url: RedirectVerdict(True, "official bat guide")},
    )
    verifier = make_verifier(tmp_path, checker, finder=finder)
    entries = [
        entry("bats-1", title="Bats in flight", web_link=URL),
        entry("bats-2", title="  bats   in FLIGHT ", web_link=f"{URL}#page-2"),
    ]

    result = await verifier.verify(entries)
    verifier.cache.save()

    assert [item.id for item in result] == ["bats-1", "bats-2"]
    assert checker.checked == [URL, alt_url]
    assert finder.discovery_calls == ["bats-1"]
    assert finder.confirm_calls == [("bats-1", alt_url)]
    for item in result:
        assert item.web_link_state == "broken"
        assert item.alternative_link == alt_url
        assert item.alternative_probability == pytest.approx(0.92)
        assert item.alternative_reasoning == "Moved to new page."
        assert item.alternative_note == "confirmed: official bat guide"

    payload = json.loads((tmp_path / "cache.json").read_text(encoding="utf-8"))
    assert list(payload["entries"]) == [f"bats in flight::{URL}"]

    second_finder = FakeFinder()
    second = make_verifier(
        tmp_path,
        FakeChecker({}),
        finder=second_finder,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),
    )
    rerun = await second.verify(entries)
    assert [item.alternative_link for item in rerun] == [alt_url, alt_url]
    assert second_finder.discovery_calls == []
    assert second_finder.confirm_calls == []


async def test_duplicate_entries_with_same_title_share_redirect_verdict(
    tmp_path: Path,
) -> None:
    alt_url = "https://new.example/bats-guide"
    checker = FakeChecker(
        {
            URL: live("https://other.example/", suspicious=True),
            alt_url: live(alt_url),
        }
    )
    finder = FakeFinder(
        redirects=[RedirectVerdict(False, "Generic homepage.")],
        candidates={"bats-1": [Candidate(alt_url, 0.88, "Official guide.")]},
        confirmations={alt_url: RedirectVerdict(True, "matches guide")},
    )
    verifier = make_verifier(tmp_path, checker, finder=finder)
    entries = [
        entry("bats-1", title="Bats in flight", web_link=URL),
        entry("bats-2", title="Bats in flight", web_link=URL),
    ]

    result = await verifier.verify(entries)

    assert len(finder.redirect_calls) == 1
    assert finder.discovery_calls == ["bats-1"]
    assert finder.confirm_calls == [("bats-1", alt_url)]
    assert [item.web_link_status for item in result] == [
        "redirect_mismatch",
        "redirect_mismatch",
    ]
    assert [item.alternative_link for item in result] == [alt_url, alt_url]
    assert [item.alternative_note for item in result] == [
        "confirmed: matches guide",
        "confirmed: matches guide",
    ]


async def test_same_broken_url_with_different_titles_shares_url_tier_only(
    tmp_path: Path,
) -> None:
    bats_alt = "https://new.example/bats"
    owls_alt = "https://new.example/owls"
    checker = FakeChecker(
        {
            URL: CheckResult("404", "broken"),
            bats_alt: live(bats_alt),
            owls_alt: live(owls_alt),
        }
    )
    finder = FakeFinder(
        candidates={
            "bats": [Candidate(bats_alt, 0.9)],
            "owls": [Candidate(owls_alt, 0.85)],
        },
        confirmations={
            bats_alt: RedirectVerdict(True, "matches bats"),
            owls_alt: RedirectVerdict(True, "matches owls"),
        },
    )
    archive = FakeArchive({URL: "https://web.archive.org/web/2020/shared"})
    verifier = make_verifier(tmp_path, checker, finder=finder, archive=archive)
    entries = [
        entry("bats", title="Bats in flight", web_link=URL),
        entry("owls", title="Owls of Britain", web_link=URL),
    ]

    result = await verifier.verify(entries)

    assert checker.checked.count(URL) == 1
    assert archive.lookups == [URL]
    assert sorted(finder.discovery_calls) == ["bats", "owls"]
    assert result[0].alternative_link == bats_alt
    assert result[0].alternative_note == "confirmed: matches bats"
    assert result[1].alternative_link == owls_alt
    assert result[1].alternative_note == "confirmed: matches owls"


async def test_verifier_migrates_legacy_entry_cache_key_for_duplicates(
    tmp_path: Path,
) -> None:
    alt_url = "https://new.example/bats-guide"
    cache_path = tmp_path / "cache.json"
    cache_path.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "urls": {
                    URL: {
                        "status": "404",
                        "state": "broken",
                        "resolved_url": None,
                        "is_suspicious_redirect": False,
                        "page_title": None,
                        "page_h1": None,
                        "page_snippet": None,
                        "wayback_url": None,
                        "checked_at": NOW.isoformat(),
                    }
                },
                "entries": {
                    f"bats-1::{URL}": {
                        "redirect_is_match": None,
                        "redirect_reason": None,
                        "alternative_url": alt_url,
                        "alternative_probability": 0.9,
                        "alternative_reasoning": "Legacy cached.",
                        "alternative_note": "confirmed: legacy match",
                        "alternative_checked": True,
                        "alternative_confirmed": True,
                        "checked_at": NOW.isoformat(),
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    finder = FakeFinder()
    checker = FakeChecker({})
    verifier = make_verifier(
        tmp_path,
        checker,
        finder=finder,
        cache=CatalogCache.load(cache_path, now=lambda: NOW),
    )
    entries = [
        entry("bats-1", title="Bats in flight", web_link=URL),
        entry("bats-2", title="Bats in flight", web_link=URL),
    ]

    result = await verifier.verify(entries)
    verifier.cache.save()

    assert checker.checked == []
    assert finder.discovery_calls == []
    assert [item.alternative_link for item in result] == [alt_url, alt_url]
    payload = json.loads(cache_path.read_text(encoding="utf-8"))
    assert list(payload["entries"]) == [f"bats in flight::{URL}"]


async def test_refresh_with_duplicate_entries_runs_discovery_once_and_retries_after_transient(
    tmp_path: Path,
) -> None:
    old_alt = "https://old.example/guide"
    new_alt = "https://new.example/guide"
    cache = CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW)
    cache.put_check(URL, CheckResult("404", "broken"))
    cache.update_entry(
        "Bats in flight",
        URL,
        alternative_url=old_alt,
        alternative_probability=0.7,
        alternative_note="confirmed: stale guide",
        alternative_checked=True,
        alternative_confirmed=True,
    )
    cache.save()

    # First member succeeds under refresh=True: second duplicate reuses new_alt without re-discovering.
    finder_ok = FakeFinder(
        candidates={"bats-1": [Candidate(new_alt, 0.95)]},
        confirmations={new_alt: RedirectVerdict(True, "fresh guide")},
    )
    checker_ok = FakeChecker(
        {URL: CheckResult("404", "broken"), new_alt: live(new_alt)}
    )
    verifier_ok = make_verifier(
        tmp_path,
        checker_ok,
        finder=finder_ok,
        cache=CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW),
        refresh=True,
    )
    entries = [
        entry("bats-1", title="Bats in flight", web_link=URL),
        entry("bats-2", title="Bats in flight", web_link=URL),
    ]
    res_ok = await verifier_ok.verify(entries)
    assert finder_ok.discovery_calls == ["bats-1"]
    assert finder_ok.confirm_calls == [("bats-1", new_alt)]
    assert [item.alternative_link for item in res_ok] == [new_alt, new_alt]

    # First member fails discovery transiently under refresh=True: second duplicate must NOT fall back to old_alt.
    cache2 = CatalogCache(path=tmp_path / "cache2.json", now=lambda: NOW)
    cache2.put_check(URL, CheckResult("404", "broken"))
    cache2.update_entry(
        "Bats in flight",
        URL,
        alternative_url=old_alt,
        alternative_probability=0.7,
        alternative_note="confirmed: stale guide",
        alternative_checked=True,
        alternative_confirmed=True,
    )
    cache2.save()

    finder_retry = FakeFinder(
        candidates={
            "bats-1": None,
            "bats-2": [Candidate(new_alt, 0.95)],
            "bats-3": [Candidate(new_alt, 0.95)],
        },
        confirmations={new_alt: RedirectVerdict(True, "recovered guide")},
    )
    verifier_retry = make_verifier(
        tmp_path,
        FakeChecker({URL: CheckResult("404", "broken"), new_alt: live(new_alt)}),
        finder=finder_retry,
        cache=CatalogCache.load(tmp_path / "cache2.json", now=lambda: NOW),
        refresh=True,
    )
    three_entries = [
        entry("bats-1", title="Bats in flight", web_link=URL),
        entry("bats-2", title="Bats in flight", web_link=URL),
        entry("bats-3", title="Bats in flight", web_link=URL),
    ]
    res_retry = await verifier_retry.verify(three_entries)

    assert finder_retry.discovery_calls == ["bats-1", "bats-2"]
    assert res_retry[0].alternative_link is None
    assert res_retry[1].alternative_link == new_alt
    assert res_retry[2].alternative_link == new_alt


class CloseablePreResolver:
    def __init__(self, candidates: dict[str, list[Candidate]] | None = None) -> None:
        self.candidates = candidates or {}
        self.calls: list[str] = []
        self.closed = False

    async def resolve(self, entry: CatalogEntry) -> list[Candidate]:
        self.calls.append(entry.id)
        return self.candidates.get(entry.id, [])

    async def aclose(self) -> None:
        self.closed = True


async def test_pre_resolver_confirmed_candidate_skips_grounded_search(
    tmp_path: Path,
) -> None:
    broken_url = (
        "https://www.summerfieldbooks.com/hybrid-flora-of-the-british-isles.~4789"
    )
    alt_url = (
        "https://www.summerfieldbooks.com/product/hybrid-flora-of-the-british-isles/"
    )
    checker = CloseableChecker(
        {broken_url: CheckResult("404", "broken"), alt_url: live(alt_url)}
    )
    generator = RunFakeGenerator(
        [
            GenerationResult(
                text='{"is_match": true, "reasoning": "Matches Hybrid Flora."}',
                prompt_tokens=120,
                output_tokens=20,
            )
        ]
    )
    config = VerifyConfig(
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )

    merged, stats = await run_verification(
        [
            entry(
                "hybrid", title="Hybrid Flora of the British Isles", web_link=broken_url
            )
        ],
        config,
        deps=VerifyDeps(
            checker=checker,
            wayback=CloseableArchive(),
            generator=generator,
            resolver=public_resolver,
        ),
    )

    assert merged[0].web_link_state == "broken"
    assert merged[0].alternative_link == alt_url
    assert merged[0].alternative_note == "confirmed: Matches Hybrid Flora."
    assert generator.calls == [("gemini-3.1-flash-lite", False)]
    assert stats.alternatives == 1
    cost_payload = json.loads((tmp_path / "costs.json").read_text(encoding="utf-8"))
    assert cost_payload["runs"][0]["search_queries"] == 0


async def test_pre_resolver_falls_back_to_discover_when_rejected_or_empty(
    tmp_path: Path,
) -> None:
    dead_pre = "https://new.example/dead-pre"
    rejected_pre = "https://new.example/wrong-pre"
    fallback_alt = "https://new.example/found-via-search"
    broken_one = "https://example.org/broken-1"
    broken_two = "https://example.org/broken-2"
    checker = FakeChecker(
        {
            broken_one: CheckResult("404", "broken"),
            broken_two: CheckResult("404", "broken"),
            dead_pre: CheckResult("404", "broken"),
            rejected_pre: live(rejected_pre),
            fallback_alt: live(fallback_alt),
        }
    )
    finder = FakeFinder(
        candidates={
            "e1": [Candidate(fallback_alt, 0.9, "Found by search.")],
            "e2": None,
        },
        confirmations={
            rejected_pre: RedirectVerdict(False, "different publication"),
            fallback_alt: RedirectVerdict(True, "exact guide"),
        },
    )
    pre_resolver = CloseablePreResolver(
        candidates={
            "e1": [Candidate(dead_pre, 0.85), Candidate(rejected_pre, 0.8)],
            "e2": [Candidate(dead_pre, 0.85)],
        }
    )
    verifier = Verifier(
        cache=CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW),
        checker=checker,
        finder=finder,
        wayback=FakeArchive(),
        resolver=public_resolver,
        pre_resolver=pre_resolver,
    )

    result = await verifier.verify(
        [
            entry("e1", web_link=broken_one),
            entry("e2", web_link=broken_two),
        ]
    )
    verifier.cache.save()

    assert pre_resolver.calls == ["e1", "e2"]
    assert sorted(finder.discovery_calls) == ["e1", "e2"]
    assert result[0].alternative_link == fallback_alt
    assert result[0].alternative_note == "confirmed: exact guide"
    # When pre-resolved candidate was rejected and finder.discover() returned None,
    # the failure remains transient and is not permanently cached.
    assert result[1].alternative_link is None
    assert (
        CatalogCache.load(tmp_path / "cache.json", now=lambda: NOW).get_entry(
            "Bats in flight", broken_two
        )
        is None
    )


async def test_run_verification_closes_injected_pre_resolver(tmp_path: Path) -> None:
    pre_resolver = CloseablePreResolver()
    config = VerifyConfig(
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )

    await run_verification(
        [entry()],
        config,
        deps=VerifyDeps(
            checker=CloseableChecker({URL: live()}),
            finder=FakeFinder(),
            wayback=CloseableArchive(),
            pre_resolver=pre_resolver,
        ),
    )

    assert pre_resolver.closed is True


@pytest.mark.parametrize(
    "private_target",
    [
        "http://127.0.0.1/internal",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.5/admin",
    ],
)
@respx.mock
async def test_run_verification_rejects_candidate_redirect_to_private_ip(
    tmp_path: Path, private_target: str
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    candidate_url = "https://example.org/move"
    respx.get(URL).mock(return_value=httpx.Response(404, text="Missing"))
    respx.get(candidate_url).mock(
        return_value=httpx.Response(302, headers={"location": private_target})
    )
    private_route = respx.get(private_target).mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<title>Private Metadata</title>",
        )
    )
    finder = FakeFinder(candidates={"guide": [Candidate(candidate_url, 0.9)]})
    config = VerifyConfig(cache_file=cache_file, cost_file=cost_file)

    merged, _ = await run_verification(
        [entry()],
        config,
        deps=VerifyDeps(
            finder=finder,
            wayback=CloseableArchive(),
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert private_route.call_count == 0
    assert merged[0].alternative_link is None
    assert finder.confirm_calls == []
    reloaded = CatalogCache.load(cache_file)
    assert reloaded.get_url(private_target) is None
    candidate_record = reloaded.get_url(candidate_url)
    assert candidate_record is not None
    assert candidate_record.resolved_url is None
    assert candidate_record.page_title is None
    assert private_target not in cache_file.read_text(encoding="utf-8")


@respx.mock
async def test_run_verification_blocks_primary_redirect_to_private_ip(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    private_target = "http://169.254.169.254/latest/meta-data"
    respx.get(URL).mock(
        return_value=httpx.Response(302, headers={"location": private_target})
    )
    private_route = respx.get(private_target).mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<title>Instance Secret</title>",
        )
    )
    finder = FakeFinder(candidates={"guide": []})
    config = VerifyConfig(cache_file=cache_file, cost_file=cost_file)

    merged, _ = await run_verification(
        [entry()],
        config,
        deps=VerifyDeps(
            finder=finder,
            wayback=CloseableArchive(),
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert private_route.call_count == 0
    assert finder.redirect_calls == []
    assert merged[0].web_link_state == "broken"
    assert merged[0].web_link_status == "invalid_url"
    assert merged[0].web_link_resolved is None
    reloaded = CatalogCache.load(cache_file)
    assert reloaded.get_url(private_target) is None
    record = reloaded.get_url(URL)
    assert record is not None
    assert record.resolved_url is None
    assert record.page_title is None
    assert "Instance Secret" not in cache_file.read_text(encoding="utf-8")


@respx.mock
async def test_run_verification_stops_multihop_public_private_public_chain(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    private_hop = "http://127.0.0.1/hop"
    final_public = "https://example.org/final"
    respx.get(URL).mock(
        return_value=httpx.Response(302, headers={"location": private_hop})
    )
    hop_route = respx.get(private_hop).mock(
        return_value=httpx.Response(302, headers={"location": final_public})
    )
    final_route = respx.get(final_public).mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<title>Final Public</title>",
        )
    )
    config = VerifyConfig(cache_file=cache_file, cost_file=cost_file)

    merged, _ = await run_verification(
        [entry()],
        config,
        deps=VerifyDeps(
            finder=FakeFinder(candidates={"guide": []}),
            wayback=CloseableArchive(),
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert hop_route.call_count == 0
    assert final_route.call_count == 0
    assert merged[0].web_link_state == "broken"
    assert merged[0].web_link_status == "invalid_url"
    assert merged[0].web_link_resolved is None


@respx.mock
async def test_run_verification_slow_dns_does_not_block_event_loop(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    slow_url = "https://slow-dns.example/guide"
    fast_url = "https://fast.example/guide"
    respx.get(slow_url).mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<title>Slow Guide</title>",
        )
    )
    fast_route = respx.get(fast_url).mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<title>Fast Guide</title>",
        )
    )

    dns_entered = threading.Event()
    release_dns = threading.Event()
    dns_unblocked = False

    def slow_resolver(host: str, port: Any) -> list[tuple[Any, ...]]:
        nonlocal dns_unblocked
        if host == "slow-dns.example":
            dns_entered.set()
            dns_unblocked = release_dns.wait(timeout=5.0)
        return public_resolver(host, port)

    ticks = 0
    concurrent_progress = False

    async def heartbeat() -> None:
        nonlocal ticks, concurrent_progress
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            ticks += 1
            if dns_entered.is_set() and fast_route.called and ticks >= 5:
                concurrent_progress = True
                release_dns.set()
                return
            await asyncio.sleep(0.005)
        release_dns.set()

    config = VerifyConfig(concurrency=4, cache_file=cache_file, cost_file=cost_file)
    heartbeat_task = asyncio.create_task(heartbeat())
    try:
        merged, _ = await run_verification(
            [
                entry("slow", web_link=slow_url),
                entry("fast", web_link=fast_url),
            ],
            config,
            deps=VerifyDeps(
                finder=FakeFinder(),
                wayback=CloseableArchive(),
                pre_resolver=CloseablePreResolver(),
                resolver=slow_resolver,
            ),
        )
        assert heartbeat_task.done()
    finally:
        release_dns.set()
        await heartbeat_task

    assert concurrent_progress
    assert dns_unblocked
    assert ticks >= 5
    assert [entry.web_link_state for entry in merged] == ["ok", "ok"]


async def test_run_verification_dns_oserror_triggers_offline_abort(
    tmp_path: Path,
) -> None:
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"

    def dead_dns(_host: str, _port: Any) -> list[tuple[Any, ...]]:
        raise OSError("temporary failure in name resolution")

    entries = [
        entry(f"e{i}", web_link=f"https://example{i}.org/guide") for i in range(10)
    ]
    config = VerifyConfig(concurrency=1, cache_file=cache_file, cost_file=cost_file)

    with pytest.raises(OfflineRunError):
        await run_verification(
            entries,
            config,
            deps=VerifyDeps(
                finder=FakeFinder(),
                wayback=CloseableArchive(),
                pre_resolver=CloseablePreResolver(),
                resolver=dead_dns,
            ),
        )

    assert not cache_file.exists()


async def test_run_verification_http_semaphore_released_during_slow_wayback_and_gemini(
    tmp_path: Path,
) -> None:
    wb_url = "https://example.org/wb-slow"
    gem_url = "https://example.org/gem-slow"
    broken_urls = [
        "https://example.org/broken-1",
        "https://example.org/broken-2",
        "https://example.org/broken-3",
    ]
    cand_urls = [
        "https://new.example/cand-1",
        "https://new.example/cand-2",
        "https://new.example/cand-3",
    ]

    wayback_started = asyncio.Event()
    gemini_started = asyncio.Event()
    release_slow = asyncio.Event()
    both_candidates_active = asyncio.Event()
    active_http = 0
    max_active_http = 0
    active_candidates = 0

    class CoordinatedChecker(CloseableChecker):
        async def check(
            self, url: str, *, entry_title: str | None = None
        ) -> CheckResult:
            nonlocal active_http, max_active_http, active_candidates
            active_http += 1
            max_active_http = max(max_active_http, active_http)
            try:
                self.checked.append(url)
                if url in cand_urls:
                    active_candidates += 1
                    if active_candidates >= 2:
                        both_candidates_active.set()
                    await both_candidates_active.wait()
                    return live(url)
                await asyncio.sleep(0)
                return self.results[url]
            finally:
                active_http -= 1

    class SlowWayback(CloseableArchive):
        async def save(self, url: str) -> str | None:
            self.saves.append(url)
            wayback_started.set()
            await release_slow.wait()
            return f"https://web.archive.org/web/2026/{url}"

    class SlowFinder(FakeFinder):
        async def discover(self, entry: CatalogEntry) -> list[Candidate] | None:
            self.discovery_calls.append(entry.id)
            gemini_started.set()
            await release_slow.wait()
            return []

    class WaitingPreResolver(CloseablePreResolver):
        async def resolve(self, entry: CatalogEntry) -> list[Candidate]:
            self.calls.append(entry.id)
            if entry.id == "gem-slow":
                return []
            await wayback_started.wait()
            await gemini_started.wait()
            return self.candidates.get(entry.id, [])

    results: dict[str, CheckResult] = {
        wb_url: live(),
        gem_url: CheckResult("404", "broken"),
        **{url: CheckResult("404", "broken") for url in broken_urls},
    }
    checker = CoordinatedChecker(results)
    archive = SlowWayback({wb_url: None})
    finder = SlowFinder()
    pre_resolver = WaitingPreResolver(
        {
            "b1": [Candidate(cand_urls[0], 0.9)],
            "b2": [Candidate(cand_urls[1], 0.9)],
            "b3": [Candidate(cand_urls[2], 0.9)],
        }
    )

    async def coordinate_release() -> None:
        await both_candidates_active.wait()
        release_slow.set()

    config = VerifyConfig(
        concurrency=2,
        save_archive=True,
        no_ia_keys=True,
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )
    releaser = asyncio.create_task(coordinate_release())
    try:
        merged, _ = await asyncio.wait_for(
            run_verification(
                [
                    entry("wb-slow", web_link=wb_url),
                    entry("gem-slow", web_link=gem_url),
                    entry("b1", web_link=broken_urls[0]),
                    entry("b2", web_link=broken_urls[1]),
                    entry("b3", web_link=broken_urls[2]),
                ],
                config,
                deps=VerifyDeps(
                    checker=checker,
                    finder=finder,
                    wayback=archive,
                    pre_resolver=pre_resolver,
                    resolver=public_resolver,
                ),
            ),
            timeout=1.0,
        )
    finally:
        if not releaser.done():
            releaser.cancel()
        await asyncio.gather(releaser, return_exceptions=True)

    assert max_active_http == 2
    assert merged[0].wayback_link == f"https://web.archive.org/web/2026/{wb_url}"
    assert [entry.alternative_link for entry in merged[2:]] == cand_urls


async def test_run_verification_partial_run_drops_shared_alternative_across_full_catalog(
    tmp_path: Path,
) -> None:
    shared_url = "https://hub.example/list"
    cache_file = tmp_path / "cache.json"
    cost_file = tmp_path / "costs.json"
    entries = [
        entry("target", web_link="https://example.org/target"),
        entry(
            "untouched-1",
            web_link="https://example.org/1",
            web_link_state="broken",
            web_link_status="404",
            alternative_link=shared_url,
            alternative_probability=0.8,
            alternative_reasoning="Old match 1.",
            alternative_note="confirmed: Old match 1.",
        ),
        entry(
            "untouched-2",
            web_link="https://example.org/2",
            web_link_state="broken",
            web_link_status="404",
            alternative_link=shared_url,
            alternative_probability=0.8,
            alternative_reasoning="Old match 2.",
            alternative_note="confirmed: Old match 2.",
        ),
    ]
    checker = CloseableChecker(
        {
            "https://example.org/target": CheckResult("404", "broken"),
            shared_url: live(shared_url),
        }
    )
    finder = FakeFinder(
        candidates={"target": [Candidate(shared_url, 0.9, "Matches hub.")]},
        confirmations={shared_url: RedirectVerdict(True, "Matches target.")},
    )
    config = VerifyConfig(limit=1, cache_file=cache_file, cost_file=cost_file)

    merged, stats = await run_verification(
        entries,
        config,
        deps=VerifyDeps(
            checker=checker,
            finder=finder,
            wayback=CloseableArchive(),
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert checker.checked == ["https://example.org/target", shared_url]
    assert all(entry.alternative_link is None for entry in merged)
    assert all(entry.alternative_probability is None for entry in merged)
    assert all(entry.alternative_reasoning is None for entry in merged)
    assert all(
        entry.alternative_note == "dropped: URL shared by three or more entries"
        for entry in merged
    )
    assert stats.alternatives == 0

    reloaded = CatalogCache.load(cache_file)
    record = reloaded.get_entry("Bats in flight", "https://example.org/target")
    assert record is not None
    assert record.alternative_url is None
    assert record.alternative_note == "dropped: URL shared by three or more entries"


async def test_run_verification_dropping_shared_alternative_preserves_original_wayback(
    tmp_path: Path,
) -> None:
    shared_url = "https://hub.example/list"
    original_snapshots = [
        f"https://web.archive.org/web/2020/https://example.org/{index}"
        for index in range(3)
    ]
    entries = [
        entry(
            f"guide-{index}",
            web_link=f"https://example.org/{index}",
            wayback_link=original_snapshots[index],
        )
        for index in range(3)
    ]
    results = {entry.web_link or "": CheckResult("404", "broken") for entry in entries}
    results[shared_url] = live(shared_url)
    checker = CloseableChecker(results)
    finder = FakeFinder(
        candidates={entry.id: [Candidate(shared_url, 0.8)] for entry in entries},
        confirmations={shared_url: RedirectVerdict(True, "Matches guide.")},
    )
    config = VerifyConfig(
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )

    merged, stats = await run_verification(
        entries,
        config,
        deps=VerifyDeps(
            checker=checker,
            finder=finder,
            wayback=CloseableArchive({}),
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert all(entry.alternative_link is None for entry in merged)
    assert all(
        entry.alternative_note == "dropped: URL shared by three or more entries"
        for entry in merged
    )
    assert [entry.wayback_link for entry in merged] == original_snapshots
    assert stats.alternatives == 0


async def test_run_verification_dropping_shared_alternative_clears_alternative_wayback(
    tmp_path: Path,
) -> None:
    shared_url = "https://hub.example/list"
    alt_snapshot = f"https://web.archive.org/web/2026/{shared_url}"
    untouched_alt_snapshot = "https://web.archive.org/web/2025/http://hub.example/list"
    untouched_orig_snapshot = "https://web.archive.org/web/2020/https://example.org/2"
    entries = [
        entry("target", web_link="https://example.org/target"),
        entry(
            "untouched-alt-wb",
            web_link="https://example.org/1",
            web_link_state="broken",
            web_link_status="404",
            alternative_link=shared_url,
            alternative_probability=0.8,
            wayback_link=untouched_alt_snapshot,
        ),
        entry(
            "untouched-orig-wb",
            web_link="https://example.org/2",
            web_link_state="broken",
            web_link_status="404",
            alternative_link=shared_url,
            alternative_probability=0.8,
            wayback_link=untouched_orig_snapshot,
        ),
    ]
    checker = CloseableChecker(
        {
            "https://example.org/target": CheckResult("404", "broken"),
            shared_url: live(shared_url),
        }
    )
    finder = FakeFinder(
        candidates={"target": [Candidate(shared_url, 0.9, "Matches hub.")]},
        confirmations={shared_url: RedirectVerdict(True, "Matches target.")},
    )
    archive = CloseableArchive(
        {
            "https://example.org/target": None,
            shared_url: alt_snapshot,
        }
    )
    config = VerifyConfig(
        limit=1,
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )

    merged, stats = await run_verification(
        entries,
        config,
        deps=VerifyDeps(
            checker=checker,
            finder=finder,
            wayback=archive,
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert all(entry.alternative_link is None for entry in merged)
    assert all(
        entry.alternative_note == "dropped: URL shared by three or more entries"
        for entry in merged
    )
    assert merged[0].wayback_link is None
    assert merged[1].wayback_link is None
    assert merged[2].wayback_link == untouched_orig_snapshot
    assert stats.alternatives == 0


async def test_confirmation_refines_discovered_reasoning_but_preserves_pre_resolver(
    tmp_path: Path,
) -> None:
    pre_url = "https://publisher.example/pre-guide"
    disc_url = "https://publisher.example/disc-guide"
    checker = FakeChecker(
        {
            "https://example.org/pre": CheckResult("404", "broken"),
            "https://example.org/disc": CheckResult("404", "broken"),
            pre_url: live(pre_url),
            disc_url: live(disc_url),
        }
    )
    finder = FakeFinder(
        candidates={"disc": [Candidate(disc_url, 0.9, "Initial search reason.")]},
        confirmations={
            pre_url: RedirectVerdict(
                True,
                "confirmed pre",
                "Generic confirmation summary.",
            ),
            disc_url: RedirectVerdict(
                True,
                "page matches guide",
                "Society republished this guide after the old host closed.",
            ),
        },
    )
    pre_resolver = CloseablePreResolver(
        candidates={
            "pre": [
                Candidate(
                    pre_url,
                    0.85,
                    "Publisher updated its shop URL format; this is the current product page.",
                )
            ]
        }
    )
    verifier = Verifier(
        cache=CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW),
        checker=checker,
        finder=finder,
        wayback=FakeArchive(),
        resolver=public_resolver,
        pre_resolver=pre_resolver,
    )

    result = await verifier.verify(
        [
            entry("pre", title="Pre Guide", web_link="https://example.org/pre"),
            entry("disc", title="Disc Guide", web_link="https://example.org/disc"),
        ]
    )

    assert (
        result[0].alternative_reasoning
        == "Publisher updated its shop URL format; this is the current product page."
    )
    assert result[0].alternative_note == "confirmed: confirmed pre"
    assert (
        result[1].alternative_reasoning
        == "Society republished this guide after the old host closed."
    )
    assert result[1].alternative_note == "confirmed: page matches guide"


async def test_shared_ok_homepage_flags_generic_page_and_suppresses_homepage_wayback(
    tmp_path: Path,
) -> None:
    hub_url = "https://www.imperial.ac.uk/opal/"
    duckweed_pdf = "https://www.imperial.ac.uk/media/duckweeds.pdf"
    hub_snapshot = (
        "https://web.archive.org/web/20260825162519/https://www.imperial.ac.uk/opal/"
    )
    pdf_snapshot = f"https://web.archive.org/web/20260901000000/{duckweed_pdf}"

    checker = FakeChecker(
        {
            hub_url: CheckResult(
                "200",
                "ok",
                page_title="OPAL: Citizen science for everyone",
            ),
            duckweed_pdf: CheckResult("200", "ok", page_title="Duckweeds Guide"),
        }
    )
    finder = FakeFinder(
        redirects=[
            RedirectVerdict(False, "Generic OPAL homepage."),
            RedirectVerdict(False, "Generic OPAL homepage."),
        ],
        candidates={
            "duckweeds": [
                Candidate(duckweed_pdf, 0.9, "Direct OPAL PDF hosted by Imperial.")
            ],
            "orchids": [],
        },
        confirmations={
            duckweed_pdf: RedirectVerdict(
                True, "Duckweed PDF matches guide.", "Official OPAL duckweed PDF."
            )
        },
    )
    archive = FakeArchive(
        snapshots={
            hub_url: hub_snapshot,
            duckweed_pdf: pdf_snapshot,
        }
    )
    verifier = Verifier(
        cache=CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW),
        checker=checker,
        finder=finder,
        wayback=archive,
        resolver=public_resolver,
    )

    result = await verifier.verify(
        [
            entry(
                "duckweeds",
                title="Guide to duckweeds",
                web_link=hub_url,
                web_link_state="ok",
                web_link_status="200",
                wayback_link=hub_snapshot,
            ),
            entry(
                "orchids",
                title="Bee orchids and their relatives",
                web_link=hub_url,
                web_link_state="ok",
                web_link_status="200",
                wayback_link=hub_snapshot,
            ),
        ]
    )

    assert len(finder.redirect_calls) == 2
    assert finder.discovery_calls == ["duckweeds", "orchids"]
    assert hub_url not in archive.lookups

    duckweeds, orchids = result
    assert duckweeds.web_link == hub_url
    assert duckweeds.web_link_state == "broken"
    assert duckweeds.web_link_status == "generic_page"
    assert duckweeds.alternative_link == duckweed_pdf
    assert duckweeds.wayback_link == pdf_snapshot

    assert orchids.web_link == hub_url
    assert orchids.web_link_state == "broken"
    assert orchids.web_link_status == "generic_page"
    assert orchids.alternative_link is None
    assert orchids.wayback_link is None


async def test_root_and_hub_ok_urls_check_unmatched_titles_only(tmp_path: Path) -> None:
    ukmoths_url = "https://www.ukmoths.org.uk/"
    jncc_url = "https://jncc.gov.uk/"
    shop_url = "https://www.britishwildlife.com/shop/?bookid=30"

    checker = FakeChecker(
        {
            ukmoths_url: CheckResult(
                "200",
                "ok",
                page_title="UKMoths | Guide to the moths of Great Britain and Ireland",
            ),
            jncc_url: CheckResult(
                "200",
                "ok",
                page_title="Advisor to Government on Nature Conservation | JNCC",
            ),
            shop_url: CheckResult(
                "200",
                "ok",
                page_title="Shop - British Wildlife",
            ),
        }
    )
    finder = FakeFinder(
        redirects=[
            RedirectVerdict(False, "Generic JNCC homepage."),
            RedirectVerdict(False, "Generic shop page."),
        ],
        candidates={"cladonia": [], "butterflies": []},
    )
    verifier = Verifier(
        cache=CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW),
        checker=checker,
        finder=finder,
        wayback=FakeArchive(),
        resolver=public_resolver,
    )

    result = await verifier.verify(
        [
            entry("uk-moths", title="UK Moths", web_link=ukmoths_url),
            entry("cladonia", title="Cladonia: a field guide", web_link=jncc_url),
            entry(
                "butterflies",
                title="The Butterflies of Britain & Ireland",
                web_link=shop_url,
            ),
        ]
    )

    checked_ids = [call["title"] for call in finder.redirect_calls]
    assert checked_ids == [
        "Cladonia: a field guide",
        "The Butterflies of Britain & Ireland",
    ]
    assert result[0].web_link_state == "ok"
    assert result[0].web_link_status == "200"
    assert result[1].web_link_state == "broken"
    assert result[1].web_link_status == "generic_page"
    assert result[2].web_link_state == "broken"
    assert result[2].web_link_status == "generic_page"


async def test_run_verification_computes_shared_urls_before_limit_and_caches_generic_page(
    tmp_path: Path,
) -> None:
    hub_url = "https://www.field-studies-council.org/resources/field-studies-journal/"
    hub_snapshot = f"https://web.archive.org/web/20261011175314/{hub_url}"
    observed_statuses: list[str | None] = []

    class CapturingFinder(FakeFinder):
        async def discover(self, entry: CatalogEntry) -> list[Candidate] | None:
            observed_statuses.append(entry.web_link_status)
            return await super().discover(entry)

    entries = [
        entry(
            "polyzoa",
            title="Intertidal Polyzoa",
            web_link=hub_url,
            wayback_link=hub_snapshot,
        ),
        entry(
            "topshells",
            title="Common Topshells",
            web_link=hub_url,
            wayback_link=hub_snapshot,
        ),
    ]
    checker = FakeChecker({hub_url: CheckResult("200", "ok", page_title=None)})
    finder = CapturingFinder(
        redirects=[RedirectVerdict(False, "Generic journal index.")],
        candidates={"polyzoa": []},
    )
    archive = FakeArchive({hub_url: hub_snapshot})
    config = VerifyConfig(
        limit=1,
        cache_file=tmp_path / "cache.json",
        cost_file=tmp_path / "costs.json",
    )

    merged, _ = await run_verification(
        entries,
        config,
        deps=VerifyDeps(
            checker=checker,
            finder=finder,
            wayback=archive,
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )

    assert observed_statuses == ["generic_page"]
    assert merged[0].web_link_state == "broken"
    assert merged[0].web_link_status == "generic_page"
    assert merged[0].wayback_link is None

    # Second run with warm cache must reuse generic_page verdict without calling Gemini again.
    finder2 = CapturingFinder()
    merged2, _ = await run_verification(
        merged,
        config,
        deps=VerifyDeps(
            checker=FakeChecker({hub_url: CheckResult("200", "ok", page_title=None)}),
            finder=finder2,
            wayback=archive,
            pre_resolver=CloseablePreResolver(),
            resolver=public_resolver,
        ),
    )
    assert finder2.redirect_calls == []
    assert finder2.discovery_calls == []
    assert merged2[0].web_link_state == "broken"
    assert merged2[0].web_link_status == "generic_page"
    assert merged2[0].wayback_link is None


async def test_dropped_shared_alternative_on_generic_page_does_not_restore_homepage_wayback(
    tmp_path: Path,
) -> None:
    hub_url = "https://www.imperial.ac.uk/opal/"
    shared_alt = "https://example.org/shared-hub"
    hub_snapshot = f"https://web.archive.org/web/20260825162519/{hub_url}"

    checker = FakeChecker(
        {
            hub_url: CheckResult("200", "ok", page_title="OPAL"),
            shared_alt: live(shared_alt),
        }
    )
    finder = FakeFinder(
        redirects=[RedirectVerdict(False, "Generic OPAL homepage.")] * 3,
        candidates={
            "a": [Candidate(shared_alt, 0.9, "Shared alt.")],
            "b": [Candidate(shared_alt, 0.9, "Shared alt.")],
            "c": [Candidate(shared_alt, 0.9, "Shared alt.")],
        },
        confirmations={shared_alt: RedirectVerdict(True, "Matches.")},
    )
    archive = FakeArchive({hub_url: hub_snapshot, shared_alt: None})
    verifier = Verifier(
        cache=CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW),
        checker=checker,
        finder=finder,
        wayback=archive,
        resolver=public_resolver,
    )

    result = await verifier.verify(
        [
            entry("a", title="Guide A", web_link=hub_url, wayback_link=hub_snapshot),
            entry("b", title="Guide B", web_link=hub_url, wayback_link=hub_snapshot),
            entry("c", title="Guide C", web_link=hub_url, wayback_link=hub_snapshot),
        ]
    )

    assert all(item.alternative_link is None for item in result)
    assert all(item.wayback_link is None for item in result)


async def test_bot_challenge_root_url_is_not_flagged_as_generic_page(
    tmp_path: Path,
) -> None:
    xeno_url = "https://xeno-canto.org/"
    checker = FakeChecker(
        {
            xeno_url: CheckResult(
                "200",
                "ok",
                page_title="Verifying visitor request...",
                page_h1="Verifying visitor request...",
            )
        }
    )
    finder = FakeFinder()
    verifier = Verifier(
        cache=CatalogCache(path=tmp_path / "cache.json", now=lambda: NOW),
        checker=checker,
        finder=finder,
        wayback=FakeArchive(),
        resolver=public_resolver,
    )

    result = await verifier.verify(
        [entry("xeno-canto", title="Xeno-Canto", web_link=xeno_url)]
    )

    assert finder.redirect_calls == []
    assert result[0].web_link_state == "ok"
    assert result[0].web_link_status == "200"
