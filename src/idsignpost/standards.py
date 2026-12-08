"""Load the bundled vocabularies for the third-party taxonomy standards."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator


class StandardCode(BaseModel):
    """One EUNIS level 1 or level 2 code and name."""

    model_config = ConfigDict(extra="forbid")

    code: str
    name: str


class EunisHabitat(BaseModel):
    """One habitat label and its EUNIS references."""

    model_config = ConfigDict(extra="forbid")

    label: str
    description: str
    level_1: list[StandardCode]
    level_2: list[StandardCode]
    reference_level_2: str | None = None
    standard_ref: str

    @model_validator(mode="after")
    def _require_consistent_reference(self) -> EunisHabitat:
        codes = ", ".join(code.code for code in self.level_1)
        names = "; ".join(code.name for code in self.level_1)
        level_two = self.reference_level_2 or ", ".join(
            code.code for code in self.level_2
        )
        expected = f"EUNIS: {codes} ({names}); Level 2: {level_two}"
        if self.standard_ref != expected:
            raise ValueError(f"{self.label}: standard_ref does not match its codes")
        return self


class EunisHabitatMap(BaseModel):
    """The EUNIS vocabulary used to seed the habitat facet."""

    model_config = ConfigDict(extra="forbid")

    standard: str
    name: str
    version: str
    source_url: str
    licence: str
    licence_url: str
    attribution: str
    habitats: list[EunisHabitat]


class UksiTaxonGroupSnapshot(BaseModel):
    """The UKSI taxonGroup_s values served by the NBN Atlas API."""

    model_config = ConfigDict(extra="forbid")

    standard: str
    name: str
    source_url: str
    captured_at: str
    note: str
    values: list[str]


def _load_data(name: str) -> Any:
    text = (
        resources.files("idsignpost").joinpath("data", name).read_text(encoding="utf-8")
    )
    return json.loads(text)


def load_eunis_habitat_map() -> EunisHabitatMap:
    """Load the bundled EUNIS habitat map."""
    return EunisHabitatMap.model_validate(_load_data("eunis-habitat-map.json"))


def load_uksi_taxon_groups() -> UksiTaxonGroupSnapshot:
    """Load the bundled UKSI taxon group snapshot."""
    return UksiTaxonGroupSnapshot.model_validate(_load_data("uksi-taxon-groups.json"))
