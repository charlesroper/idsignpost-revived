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
HABITAT_LABELS = {
    "Woodland",
    "Hedgerows and scrub",
    "Grassland",
    "Heathland and moorland",
    "Arable and horticulture",
    "Gardens and parks",
    "Fen, marsh and bog",
    "Freshwater",
    "Rocky shore",
    "Coastal and estuarine",
    "Marine",
}
EXPECTED_HABITAT_REFS = {
    "Woodland": "EUNIS: T (Forest and other wooded land); Level 2: T1, T3, T4",
    "Hedgerows and scrub": (
        "EUNIS: S, V (Heathland, scrub and tundra; Vegetated man-made "
        "habitats); Level 2: S3, S9, V4"
    ),
    "Grassland": (
        "EUNIS: R (Grasslands and lands dominated by forbs, mosses or "
        "lichens); Level 2: R1, R2, R3"
    ),
    "Heathland and moorland": ("EUNIS: S (Heathland, scrub and tundra); Level 2: S4"),
    "Arable and horticulture": (
        "EUNIS: V (Vegetated man-made habitats); Level 2: V1, V6"
    ),
    "Gardens and parks": ("EUNIS: V (Vegetated man-made habitats); Level 2: V2"),
    "Fen, marsh and bog": "EUNIS: Q (Wetlands); Level 2: Q1, Q2, Q4, Q5",
    "Freshwater": "EUNIS: C (Inland surface waters); Level 2: C1, C2, C3",
    "Rocky shore": "EUNIS: M (Marine benthic habitats); Level 2: MA1",
    "Coastal and estuarine": (
        "EUNIS: N, M (Coastal habitats; Marine benthic habitats); "
        "Level 2: N1, N2, N3, MA2, MA5, MA6"
    ),
    "Marine": (
        "EUNIS: M, MH (Marine benthic habitats; Pelagic water column); "
        "Level 2: MB1-MG6, MH1-MHA"
    ),
}


def test_seed_tags_are_unique_and_cover_both_facets() -> None:
    labels = [tag.label.casefold() for tag in SEED_TAGS]
    assert len(labels) == len(set(labels))
    assert {tag.facet for tag in SEED_TAGS} == {"taxon", "habitat"}
    assert FALLBACK_TAXON_LABEL in {tag.label for tag in SEED_TAGS}


def test_seed_habitat_terms_use_eunis_references() -> None:
    habitats = [tag for tag in SEED_TAGS if tag.facet == "habitat"]
    assert len(habitats) == 11
    assert {tag.label for tag in habitats} == HABITAT_LABELS
    assert {tag.label: tag.standard_ref for tag in habitats} == EXPECTED_HABITAT_REFS
    for tag in habitats:
        assert EUNIS_REFERENCE.match(tag.standard_ref), tag.standard_ref
        assert "UKHab" not in tag.standard_ref
        assert "UKHab" not in tag.description


def test_committed_taxonomy_habitat_refs_use_eunis_format() -> None:
    path = Path(__file__).resolve().parent.parent / "taxonomy.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    habitats = [tag for tag in data["tags"] if tag["facet"] == "habitat"]
    assert len(habitats) == 11
    for tag in habitats:
        assert EUNIS_REFERENCE.match(tag["standard_ref"]), tag["standard_ref"]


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
    for label in HABITAT_LABELS:
        assert f"{label} (habitat)" in prompt
    assert EUNIS_REFERENCE_FORMAT in prompt
    assert "do not copy EUNIS definitions" in prompt
    assert "contiguous code range" in prompt
    assert "UKHab" not in prompt
