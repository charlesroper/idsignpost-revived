"""Tests for Decisions tagging, selection, cache and tag preservation."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from idsignpost.cost import SessionCostTracker
from idsignpost.models import CatalogEntry
from idsignpost.tagger import (
    GenAIDecider,
    TagCache,
    TagDecision,
    entry_content_hash,
    merge_tags,
    needs_tagging,
    select_tags,
    tag_cache_key,
    tag_entries,
    taxonomy_hash,
)
from idsignpost.taxonomy import Facet, Taxonomy, TaxonomyProvenance, TaxonomyTag


def make_taxonomy(*tags: TaxonomyTag) -> Taxonomy:
    ordered = list(tags)
    if not any(tag.facet == "taxon" for tag in ordered):
        ordered.append(tag("General", "taxon"))
    if not any(tag.facet == "habitat" for tag in ordered):
        ordered.append(tag("Woodland", "habitat"))
    return Taxonomy(
        provenance=TaxonomyProvenance(taxon="UKSI", habitat="EUNIS"),
        tags=ordered,
    )


def tag(label: str, facet: Facet) -> TaxonomyTag:
    return TaxonomyTag(
        label=label,
        facet=facet,
        description=f"{label} guides.",
        standard_ref="UKSI" if facet == "taxon" else "EUNIS",
    )


def make_entry(**overrides: object) -> CatalogEntry:
    data: dict[str, object] = {
        "id": "bats-flight",
        "filename": "bats-flight.html",
        "title": "Bats in flight",
        "description": "Identify bats at dusk.",
        "authors": "Bat Conservation Trust",
        "keywords": "Chiroptera",
        "available_as": ["PDF"],
        "comment_body": "Field guide.",
    }
    data.update(overrides)
    return CatalogEntry.model_validate(data)


def test_select_tags_applies_thresholds_limits_and_taxonomy_order() -> None:
    taxonomy = make_taxonomy(
        tag("A", "taxon"),
        tag("B", "taxon"),
        tag("C", "taxon"),
        tag("D", "taxon"),
        tag("H1", "habitat"),
        tag("H2", "habitat"),
        tag("H3", "habitat"),
    )
    probabilities = {
        "A": 0.50,
        "B": 0.90,
        "C": 0.80,
        "D": 0.70,
        "H1": 0.70,
        "H2": 0.65,
        "H3": 0.90,
    }

    assert select_tags(taxonomy, probabilities) == ["B", "C", "D", "H1", "H3"]


def test_select_tags_falls_back_to_highest_taxon_below_threshold() -> None:
    taxonomy = make_taxonomy(tag("A", "taxon"), tag("B", "taxon"))

    assert select_tags(taxonomy, {"A": 0.20, "B": 0.40}) == ["B"]


def test_select_tags_uses_general_when_no_probabilities_are_returned() -> None:
    taxonomy = make_taxonomy(tag("General", "taxon"), tag("Birds", "taxon"))

    assert select_tags(taxonomy, {}) == ["General"]


def test_select_tags_drops_unknown_labels_and_duplicates() -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    probabilities = {"Bats": 0.8, "bats": 0.9, "Unknown": 1.0}

    assert select_tags(taxonomy, probabilities) == ["Bats"]


def test_merge_tags_preserves_only_unchanged_valid_tags() -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    previous = [
        make_entry(tags=["Bats"]),
        make_entry(id="changed", filename="changed.html", tags=["Bats"]),
        make_entry(id="invalid", filename="invalid.html", tags=["Birds"]),
    ]
    changed = previous[1].model_copy(
        update={"description": "A different guide.", "tags": []}
    )
    invalid = previous[2].model_copy(update={"tags": []})
    fresh = [
        make_entry(tags=[]),
        changed,
        invalid,
    ]

    merged = merge_tags(fresh, previous, taxonomy)

    assert merged[0].tags == ["Bats"]
    assert merged[1].tags == []
    assert merged[2].tags == []


def test_merge_tags_can_force_refresh() -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    previous = [make_entry(tags=["Bats"])]
    fresh = [make_entry(tags=[])]

    assert merge_tags(fresh, previous, taxonomy, refresh=True)[0].tags == []


def test_entry_content_hash_covers_only_tag_input_fields() -> None:
    entry = make_entry()
    verified = entry.model_copy(
        update={
            "web_link": "https://example.org/guide",
            "web_link_state": "ok",
            "web_link_status": "200",
        }
    )

    assert entry_content_hash(entry) == entry_content_hash(verified)
    assert entry_content_hash(entry) != entry_content_hash(
        entry.model_copy(update={"title": "Moths at night"})
    )


def test_tag_cache_keys_change_with_entry_and_taxonomy() -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    entry = make_entry()

    assert tag_cache_key(entry, taxonomy) == tag_cache_key(entry, taxonomy)
    assert tag_cache_key(entry, taxonomy) != tag_cache_key(
        entry.model_copy(update={"title": "Moths"}), taxonomy
    )
    assert tag_cache_key(entry, taxonomy) != tag_cache_key(
        entry, make_taxonomy(tag("Moths", "taxon"))
    )
    assert taxonomy_hash(taxonomy) == taxonomy_hash(make_taxonomy(tag("Bats", "taxon")))


def test_tag_cache_round_trips_atomically(tmp_path: Path) -> None:
    path = tmp_path / ".tag_cache.json"
    cache = TagCache.load(path)
    cache.put("entry:taxonomy", {"Bats": 0.82})
    cache.save()

    saved = TagCache.load(path)

    assert saved.get("entry:taxonomy") == {"Bats": 0.82}
    assert not list(tmp_path.glob("*.tmp"))
    assert path.read_text(encoding="utf-8").endswith("\n")


def test_tag_cache_ignores_a_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / ".tag_cache.json"
    path.write_text("{not json", encoding="utf-8")

    assert TagCache.load(path).get("missing") is None


class FakeAnswer:
    def __init__(self, noul: float) -> None:
        self.noul = noul
        self.confidence = 0.9


class FakeUsage:
    total_input_tokens = 120
    total_output_tokens = 0
    total_cached_tokens = 10
    total_thought_tokens = 0
    total_tool_use_tokens = 5


class FakeResponse:
    def __init__(self, probabilities: dict[str, float]) -> None:
        self.answers = {
            label: FakeAnswer(score) for label, score in probabilities.items()
        }
        self.usage = FakeUsage()


class FakeDecisions:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = outcomes
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> FakeResponse:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FakeAio:
    def __init__(self, decisions: FakeDecisions) -> None:
        self.decisions = decisions


class FakeClient:
    def __init__(self, decisions: FakeDecisions) -> None:
        self.aio = FakeAio(decisions)


class FakeDecider:
    def __init__(self, probabilities: dict[str, float] | BaseException) -> None:
        self.probabilities = probabilities
        self.calls: list[tuple[CatalogEntry, list[str], str]] = []

    async def decide(
        self, entry: CatalogEntry, tags: Sequence[TaxonomyTag], *, model: str
    ) -> TagDecision:
        self.calls.append((entry, [tag.label for tag in tags], model))
        if isinstance(self.probabilities, BaseException):
            raise self.probabilities
        return TagDecision(
            probabilities=self.probabilities, prompt_tokens=120, output_tokens=0
        )


def test_decider_asks_one_noul_question_per_tag_with_shared_input() -> None:
    decisions = FakeDecisions([FakeResponse({"tag_0": 0.82, "tag_1": 0.31})])
    decider = GenAIDecider(client=FakeClient(decisions))
    taxonomy = make_taxonomy(tag("Bats", "taxon"), tag("Woodland", "habitat"))

    result = asyncio.run(decider.decide(make_entry(), taxonomy.tags, model="m"))

    assert result.probabilities == {"Bats": 0.82, "Woodland": 0.31}
    assert result.prompt_tokens == 120
    assert result.tool_use_prompt_tokens == 5
    call = decisions.calls[0]
    assert call["model"] == "m"
    assert call["api_version"] == "v1beta"
    assert "Bats in flight" in call["input"]
    assert "Bat Conservation Trust" in call["input"]
    assert "Chiroptera" in call["input"]
    assert "PDF" in call["input"]
    assert "Field guide." in call["input"]
    assert set(call["questions"]) == {"tag_0", "tag_1"}
    assert all(q["type"] == "noul" for q in call["questions"].values())
    assert "Bats" in call["questions"]["tag_0"]["instructions"]
    assert "EUNIS" in call["questions"]["tag_1"]["instructions"]


def test_decider_uses_api_safe_question_ids_for_labels_with_spaces() -> None:
    decisions = FakeDecisions([FakeResponse({"tag_0": 0.6})])
    decider = GenAIDecider(client=FakeClient(decisions))
    tags = [tag("Bees, wasps and ants", "taxon")]
    result = asyncio.run(decider.decide(make_entry(), tags, model="m"))
    assert result.probabilities == {"Bees, wasps and ants": 0.6}
    assert set(decisions.calls[0]["questions"]) == {"tag_0"}


def test_decider_retries_transient_failures_with_backoff() -> None:
    decisions = FakeDecisions(
        [TimeoutError("timed out"), RuntimeError("503"), FakeResponse({"tag_0": 0.7})]
    )
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    decider = GenAIDecider(
        client=FakeClient(decisions), sleep=fake_sleep, max_attempts=3
    )

    result = asyncio.run(
        decider.decide(make_entry(), [tag("Bats", "taxon")], model="m")
    )

    assert result.probabilities == {"Bats": 0.7}
    assert sleeps == [1.0, 2.0]
    assert len(decisions.calls) == 3


def test_decider_raises_after_exhausting_retries() -> None:
    decisions = FakeDecisions([RuntimeError("429") for _ in range(4)])
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    decider = GenAIDecider(client=FakeClient(decisions), sleep=fake_sleep)

    with pytest.raises(RuntimeError, match="429"):
        asyncio.run(decider.decide(make_entry(), [tag("Bats", "taxon")], model="m"))

    assert sleeps == [1.0, 2.0, 4.0]
    assert len(decisions.calls) == 4


def test_tag_entries_records_usage_and_caches_probabilities(tmp_path: Path) -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"), tag("Woodland", "habitat"))
    entry = make_entry()
    decider = FakeDecider({"Bats": 0.9, "Woodland": 0.7})
    cache = TagCache.load(tmp_path / ".tag_cache.json")
    tracker = SessionCostTracker.load(tmp_path / "costs.json")

    tagged, stats = asyncio.run(
        tag_entries(
            [entry],
            taxonomy,
            decider,
            cache=cache,
            tracker=tracker,
            model="gemini-decision-1",
        )
    )

    assert tagged[0].tags == ["Bats", "Woodland"]
    assert stats.decided == 1
    assert decider.calls == [(entry, ["Bats", "Woodland"], "gemini-decision-1")]
    run = tracker.finish_run("extract")
    assert run.by_operation["entry_tagging"].calls == 1
    assert run.by_operation["entry_tagging"].prompt_tokens == 120
    key = tag_cache_key(entry, taxonomy)
    assert TagCache.load(tmp_path / ".tag_cache.json").get(key) == {
        "Bats": 0.9,
        "Woodland": 0.7,
    }


def test_tag_entries_reuses_cache_without_a_decider(tmp_path: Path) -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    entry = make_entry()
    cache = TagCache.load(tmp_path / ".tag_cache.json")
    cache.put(tag_cache_key(entry, taxonomy), {"Bats": 0.8})

    tagged, stats = asyncio.run(tag_entries([entry], taxonomy, None, cache=cache))

    assert tagged[0].tags == ["Bats"]
    assert stats.cached == 1
    assert not needs_tagging([entry], taxonomy, cache)


def test_tag_entries_does_not_cache_failed_entries(tmp_path: Path) -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    entry = make_entry()
    cache = TagCache.load(tmp_path / ".tag_cache.json")

    tagged, stats = asyncio.run(
        tag_entries(
            [entry],
            taxonomy,
            FakeDecider(RuntimeError("429")),
            cache=cache,
        )
    )

    assert tagged[0].tags == []
    assert stats.failed == 1
    assert cache.get(tag_cache_key(entry, taxonomy)) is None


def test_tag_entries_skips_entries_with_valid_stored_tags(tmp_path: Path) -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    entry = make_entry(tags=["Bats"])
    decider = FakeDecider(RuntimeError("must not be called"))

    tagged, stats = asyncio.run(
        tag_entries(
            [entry],
            taxonomy,
            decider,
            cache=TagCache.load(tmp_path / ".tag_cache.json"),
        )
    )

    assert tagged[0].tags == ["Bats"]
    assert stats.preserved == 1
    assert decider.calls == []


def test_tag_entries_flushes_cache_on_keyboard_interrupt(tmp_path: Path) -> None:
    taxonomy = make_taxonomy(tag("Bats", "taxon"))
    first = make_entry()
    second = make_entry(id="moths", filename="moths.html", title="Moths")

    class InterruptingDecider:
        def __init__(self) -> None:
            self.calls = 0

        async def decide(
            self, entry: CatalogEntry, tags: Sequence[TaxonomyTag], *, model: str
        ) -> TagDecision:
            self.calls += 1
            if self.calls == 2:
                raise KeyboardInterrupt
            return TagDecision(probabilities={"Bats": 0.9})

    cache_path = tmp_path / ".tag_cache.json"
    cache = TagCache.load(cache_path)

    with pytest.raises(KeyboardInterrupt):
        asyncio.run(
            tag_entries(
                [first, second],
                taxonomy,
                InterruptingDecider(),
                cache=cache,
                concurrency=1,
                save_every=100,
            )
        )

    saved = TagCache.load(cache_path)
    assert saved.get(tag_cache_key(first, taxonomy)) == {"Bats": 0.9}
    assert saved.get(tag_cache_key(second, taxonomy)) is None
