"""Tests for taxonomy models, seed terms and generation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from idsignpost.gemini_finder import GenerationResult
from idsignpost.models import CatalogEntry
from idsignpost.standards import load_eunis_habitat_map
from idsignpost.taxonomy import (
    EUNIS_REFERENCE_FORMAT,
    FALLBACK_TAXON_LABEL,
    SEED_PROVENANCE,
    SEED_TAGS,
    Taxonomy,
    build_taxonomy_prompt,
    generate_taxonomy,
    load_taxonomy,
    parse_taxonomy,
    write_taxonomy,
)


def make_entry(**overrides: object) -> CatalogEntry:
    data: dict[str, object] = {
        "id": "bats-flight",
        "filename": "bats-flight.html",
        "title": "Bats in flight",
    }
    data.update(overrides)
    return CatalogEntry.model_validate(data)


def payload(*tags: dict[str, str]) -> dict[str, Any]:
    return {
        "version": 1,
        "provenance": SEED_PROVENANCE.model_dump(),
        "tags": list(
            tags
            or [
                {
                    "label": "Bats",
                    "facet": "taxon",
                    "description": "Bat guides.",
                    "standard_ref": "UKSI",
                },
                {
                    "label": "Woodland",
                    "facet": "habitat",
                    "description": "Woodland guides.",
                    "standard_ref": "EUNIS",
                },
            ]
        ),
    }


@dataclass(frozen=True, slots=True)
class RecordedCall:
    prompt: str
    model: str
    json_mode: bool
    search: bool
    thinking_budget: int | None
    thinking_level: str | None


class FakeGenerator:
    def __init__(self, result: str | GenerationResult) -> None:
        self.result = result
        self.calls: list[RecordedCall] = []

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
        self.calls.append(
            RecordedCall(
                prompt=prompt,
                model=model,
                json_mode=json_mode,
                search=search,
                thinking_budget=thinking_budget,
                thinking_level=thinking_level,
            )
        )
        if isinstance(self.result, GenerationResult):
            return self.result
        return GenerationResult(text=self.result)


def test_taxonomy_rejects_duplicate_labels() -> None:
    data = payload(
        {
            "label": "Bats",
            "facet": "taxon",
            "description": "First.",
            "standard_ref": "UKSI",
        },
        {
            "label": "bats",
            "facet": "taxon",
            "description": "Second.",
            "standard_ref": "UKSI",
        },
    )
    with pytest.raises(ValidationError, match="duplicate taxonomy label"):
        Taxonomy.model_validate(data)


@pytest.mark.parametrize("label", ["", "   "])
def test_taxonomy_rejects_empty_labels(label: str) -> None:
    data = payload(
        {
            "label": label,
            "facet": "taxon",
            "description": "A group.",
            "standard_ref": "UKSI",
        }
    )
    with pytest.raises(ValidationError, match="must not be empty"):
        Taxonomy.model_validate(data)


def test_taxonomy_requires_both_facets() -> None:
    data = payload(
        {
            "label": "Bats",
            "facet": "taxon",
            "description": "Bat guides.",
            "standard_ref": "UKSI",
        },
        {
            "label": "Moths",
            "facet": "taxon",
            "description": "Moth guides.",
            "standard_ref": "UKSI",
        },
    )
    with pytest.raises(ValidationError, match="taxon and habitat"):
        Taxonomy.model_validate(data)


def test_taxonomy_rejects_unknown_facets() -> None:
    data = payload(
        {
            "label": "Rivers",
            "facet": "ecosystem",
            "description": "Flowing water.",
            "standard_ref": "EUNIS",
        }
    )
    with pytest.raises(ValidationError):
        Taxonomy.model_validate(data)


def test_taxonomy_round_trip_preserves_order(tmp_path: Path) -> None:
    taxonomy = Taxonomy.model_validate(payload())
    path = tmp_path / "taxonomy.json"
    write_taxonomy(taxonomy, path)
    loaded = load_taxonomy(path)
    assert loaded == taxonomy
    assert [tag.label for tag in loaded.tags] == ["Bats", "Woodland"]
    assert path.read_text(encoding="utf-8").endswith("\n")


EUNIS_REFERENCE = re.compile(
    r"^EUNIS: [A-Z]{1,2}(?:, [A-Z]{1,2})* \([^()]+(?:; [^()]+)*\); "
    r"Level 2: [A-Z0-9]+(?:-[A-Z0-9]+)?(?:, [A-Z0-9]+(?:-[A-Z0-9]+)?)*$"
)


def test_seed_tags_are_unique_and_cover_both_facets() -> None:
    labels = [tag.label.casefold() for tag in SEED_TAGS]
    assert len(labels) == len(set(labels))
    assert {tag.facet for tag in SEED_TAGS} == {"taxon", "habitat"}
    assert FALLBACK_TAXON_LABEL in {tag.label for tag in SEED_TAGS}


def test_seed_habitat_terms_use_eunis_references() -> None:
    eunis = load_eunis_habitat_map()
    expected = {habitat.label: habitat.standard_ref for habitat in eunis.habitats}
    habitats = [tag for tag in SEED_TAGS if tag.facet == "habitat"]
    assert len(habitats) == 11
    assert {tag.label for tag in habitats} == set(expected)
    assert {tag.label: tag.standard_ref for tag in habitats} == expected
    assert {tag.label: tag.description for tag in habitats} == {
        habitat.label: habitat.description for habitat in eunis.habitats
    }
    for tag in habitats:
        assert EUNIS_REFERENCE.match(tag.standard_ref), tag.standard_ref
        assert "UKHab" not in tag.standard_ref
        assert "UKHab" not in tag.description


def test_committed_taxonomy_habitat_refs_match_eunis_map() -> None:
    path = Path(__file__).resolve().parent.parent / "taxonomy.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        habitat.label: habitat.standard_ref
        for habitat in load_eunis_habitat_map().habitats
    }
    habitats = [tag for tag in data["tags"] if tag["facet"] == "habitat"]
    assert len(habitats) == 11
    assert {tag["label"]: tag["standard_ref"] for tag in habitats} == expected
    for standard_ref in expected.values():
        assert EUNIS_REFERENCE.match(standard_ref), standard_ref


def test_seed_habitat_provenance_names_eunis() -> None:
    assert SEED_PROVENANCE.habitat.startswith("EUNIS ")
    assert "2021/2022" in SEED_PROVENANCE.habitat
    assert "UKHab" not in SEED_PROVENANCE.habitat


async def test_generate_taxonomy_uses_medium_thinking_and_parses() -> None:
    result = GenerationResult(
        text=json.dumps(payload()), prompt_tokens=120, output_tokens=40
    )
    generator = FakeGenerator(result)
    taxonomy, usage = await generate_taxonomy([make_entry()], generator)
    assert usage is result
    assert [tag.label for tag in taxonomy.tags] == ["Bats", "Woodland"]
    call = generator.calls[0]
    assert call.model == "gemini-4-hydrogen"
    assert call.json_mode is True
    assert call.search is False
    assert call.thinking_level == "medium"
    assert call.thinking_budget is None


def test_parse_taxonomy_rejects_invalid_json() -> None:
    with pytest.raises(ValueError, match="not valid JSON"):
        parse_taxonomy("{not json")


def test_prompt_includes_seed_terms_and_entry_fields() -> None:
    prompt = build_taxonomy_prompt(
        [
            make_entry(
                keywords="Chiroptera",
                authors="Bat Conservation Trust",
                available_as=["PDF"],
                description="Identify bats in flight.",
                comment_body="Field guide.",
            )
        ]
    )
    assert "Bats (taxon)" in prompt
    assert "Bats in flight" in prompt
    assert "taxa=Chiroptera" in prompt
    assert "authors=Bat Conservation Trust" in prompt
    assert "format=PDF" in prompt
    assert "Identify bats in flight." in prompt
    assert "Field guide." in prompt
    assert '"facet": "taxon"' in prompt


def test_prompt_defines_eunis_provenance_and_reference_format() -> None:
    prompt = build_taxonomy_prompt([make_entry()])
    assert SEED_PROVENANCE.habitat in prompt
    for habitat in load_eunis_habitat_map().habitats:
        assert f"{habitat.label} (habitat)" in prompt
    assert EUNIS_REFERENCE_FORMAT in prompt
    assert "do not copy EUNIS definitions" in prompt
    assert "contiguous code range" in prompt
    assert "UKHab" not in prompt
