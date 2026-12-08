"""Curated two-facet taxonomy models, seed terms and generation."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from idsignpost.export import atomic_write
from idsignpost.gemini_finder import GenerationResult, Generator
from idsignpost.models import CatalogEntry

Facet = Literal["taxon", "habitat"]
DEFAULT_TAXONOMY_FILE = "taxonomy.json"
DEFAULT_TAXONOMY_MODEL = "gemini-4-hydrogen"
FALLBACK_TAXON_LABEL = "General"


class TaxonomyTag(BaseModel):
    """One controlled label in the taxonomy."""

    model_config = ConfigDict(extra="forbid")

    label: str
    facet: Facet
    description: str
    standard_ref: str

    @field_validator("label", "description", "standard_ref")
    @classmethod
    def _require_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("taxonomy text fields must not be empty")
        return cleaned


class TaxonomyProvenance(BaseModel):
    """Standards used to seed the two taxonomy facets."""

    model_config = ConfigDict(extra="forbid")

    taxon: str
    habitat: str


class Taxonomy(BaseModel):
    """Ordered controlled vocabulary for Catalog Entry tags."""

    model_config = ConfigDict(extra="forbid")

    version: int = 1
    provenance: TaxonomyProvenance
    tags: list[TaxonomyTag]

    @model_validator(mode="after")
    def _require_valid_tags(self) -> Taxonomy:
        seen: set[str] = set()
        for tag in self.tags:
            key = tag.label.casefold()
            if key in seen:
                raise ValueError(f"duplicate taxonomy label: {tag.label}")
            seen.add(key)
        if {tag.facet for tag in self.tags} != {"taxon", "habitat"}:
            raise ValueError("taxonomy must contain taxon and habitat tags")
        return self

    @property
    def labels(self) -> set[str]:
        """Return the valid label set for fast membership checks."""
        return {tag.label for tag in self.tags}


def load_taxonomy(path: str | Path) -> Taxonomy:
    """Load and validate a taxonomy JSON file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return Taxonomy.model_validate(raw)


def write_taxonomy(taxonomy: Taxonomy, path: str | Path) -> Path:
    """Write a taxonomy JSON file atomically."""
    payload = taxonomy.model_dump_json(indent=2) + "\n"
    return atomic_write(path, lambda handle: handle.write(payload))


SEED_PROVENANCE = TaxonomyProvenance(
    taxon="UKSI taxonGroup_s informal groups",
    habitat=(
        "EUNIS habitat classification 2021/2022 (terrestrial and marine "
        "reviews), with inland surface waters from the 2012 classification "
        "amended 2019"
    ),
)


def _seed(label: str, facet: Facet, description: str, standard_ref: str) -> TaxonomyTag:
    return TaxonomyTag(
        label=label,
        facet=facet,
        description=description,
        standard_ref=standard_ref,
    )


_UKSI = "UKSI taxonGroup_s"

EUNIS_REFERENCE_FORMAT = (
    "EUNIS: <level 1 codes> (<level 1 names>); Level 2: <level 2 codes>"
)
EUNIS_REFERENCE_EXAMPLE = "EUNIS: T (Forest and other wooded land); Level 2: T1, T3, T4"


def _eunis(level_one: str, names: str, level_two: str) -> str:
    """Return the vocabulary's short EUNIS reference."""
    return f"EUNIS: {level_one} ({names}); Level 2: {level_two}"


SEED_TAGS: tuple[TaxonomyTag, ...] = (
    _seed("Birds", "taxon", "Bird identification guides and bird groups.", _UKSI),
    _seed("Bats", "taxon", "Bat species and bat recording guides.", _UKSI),
    _seed("Mammals", "taxon", "Non-bat terrestrial and freshwater mammals.", _UKSI),
    _seed("Reptiles", "taxon", "Lizards, snakes and other reptiles.", _UKSI),
    _seed("Amphibians", "taxon", "Frogs, toads and newts.", _UKSI),
    _seed("Fish", "taxon", "Freshwater and marine fish.", _UKSI),
    _seed("Butterflies", "taxon", "Butterflies and their life stages.", _UKSI),
    _seed("Moths", "taxon", "Macro and micro moths.", _UKSI),
    _seed(
        "Dragonflies and damselflies",
        "taxon",
        "Odonata identification guides.",
        _UKSI,
    ),
    _seed("Bees", "taxon", "Bees, including bumblebees and solitary bees.", _UKSI),
    _seed("Wasps", "taxon", "Aculeate and parasitic wasps.", _UKSI),
    _seed("Ants", "taxon", "Ant identification guides.", _UKSI),
    _seed("Beetles", "taxon", "Coleoptera identification guides.", _UKSI),
    _seed("True bugs", "taxon", "Hemiptera and allied true bugs.", _UKSI),
    _seed(
        "Grasshoppers and crickets",
        "taxon",
        "Orthoptera identification guides.",
        _UKSI,
    ),
    _seed("Flies", "taxon", "Diptera and other two-winged flies.", _UKSI),
    _seed(
        "Spiders and harvestmen",
        "taxon",
        "Arachnid identification guides.",
        _UKSI,
    ),
    _seed("Molluscs", "taxon", "Snails, slugs and bivalves.", _UKSI),
    _seed("Crustaceans", "taxon", "Crabs, shrimps, woodlice and allies.", _UKSI),
    _seed("Worms", "taxon", "Annelids and other worm groups.", _UKSI),
    _seed("Echinoderms", "taxon", "Starfish, sea urchins and allies.", _UKSI),
    _seed("Cnidarians", "taxon", "Jellyfish, anemones and corals.", _UKSI),
    _seed("Bryozoans", "taxon", "Moss animals and allied colonies.", _UKSI),
    _seed("Lichens", "taxon", "Lichen identification guides.", _UKSI),
    _seed("Fungi", "taxon", "Fungi, including mushrooms and toadstools.", _UKSI),
    _seed(
        "Mosses and liverworts",
        "taxon",
        "Bryophyte identification guides.",
        _UKSI,
    ),
    _seed("Ferns", "taxon", "Ferns and allied vascular plants.", _UKSI),
    _seed("Conifers", "taxon", "Coniferous trees and shrubs.", _UKSI),
    _seed(
        "Flowering plants",
        "taxon",
        "Wildflowers and other flowering plants.",
        _UKSI,
    ),
    _seed(
        "Grasses, sedges and rushes",
        "taxon",
        "Graminoids and rush identification guides.",
        _UKSI,
    ),
    _seed("Algae", "taxon", "Freshwater and marine algae.", _UKSI),
    _seed(
        "Other invertebrates",
        "taxon",
        "Invertebrate groups without a dedicated label.",
        _UKSI,
    ),
    _seed(
        FALLBACK_TAXON_LABEL,
        "taxon",
        "Broad or multi-taxon guides that do not fit one group.",
        _UKSI,
    ),
    _seed(
        "Woodland",
        "habitat",
        "Broadleaved, coniferous and mixed woodland and deadwood habitats.",
        _eunis("T", "Forest and other wooded land", "T1, T3, T4"),
    ),
    _seed(
        "Hedgerows and scrub",
        "habitat",
        "Hedgerows, scrub, woodland edges and fruiting shrubs.",
        _eunis(
            "S, V",
            "Heathland, scrub and tundra; Vegetated man-made habitats",
            "S3, S9, V4",
        ),
    ),
    _seed(
        "Grassland",
        "habitat",
        "Neutral, calcareous, acid and floodplain grasslands and meadows.",
        _eunis(
            "R",
            "Grasslands and lands dominated by forbs, mosses or lichens",
            "R1, R2, R3",
        ),
    ),
    _seed(
        "Heathland and moorland",
        "habitat",
        "Lowland and upland heathland, moorland and dwarf-shrub habitats.",
        _eunis("S", "Heathland, scrub and tundra", "S4"),
    ),
    _seed(
        "Arable and horticulture",
        "habitat",
        "Farmland, arable crops, orchards and cultivated land.",
        _eunis("V", "Vegetated man-made habitats", "V1, V6"),
    ),
    _seed(
        "Gardens and parks",
        "habitat",
        "Urban green spaces, domestic gardens, lawns and churchyards.",
        _eunis("V", "Vegetated man-made habitats", "V2"),
    ),
    _seed(
        "Fen, marsh and bog",
        "habitat",
        "Peat-forming bogs, fens, marshes, swamps and reedbeds.",
        _eunis("Q", "Wetlands", "Q1, Q2, Q4, Q5"),
    ),
    _seed(
        "Freshwater",
        "habitat",
        (
            "Standing and running freshwater habitats including ponds, lakes, "
            "canals, rivers and streams."
        ),
        _eunis("C", "Inland surface waters", "C1, C2, C3"),
    ),
    _seed(
        "Rocky shore",
        "habitat",
        "Rocky intertidal shores and rockpools.",
        _eunis("M", "Marine benthic habitats", "MA1"),
    ),
    _seed(
        "Coastal and estuarine",
        "habitat",
        "Coastal sand dunes, saltmarsh, intertidal mud and sand flats, cliffs and shingle.",
        _eunis(
            "N, M",
            "Coastal habitats; Marine benthic habitats",
            "N1, N2, N3, MA2, MA5, MA6",
        ),
    ),
    _seed(
        "Marine",
        "habitat",
        "Subtidal, inshore and open marine habitats.",
        _eunis(
            "M, MH",
            "Marine benthic habitats; Pelagic water column",
            "MB1-MG6, MH1-MHA",
        ),
    ),
)


def _entry_summary(entry: CatalogEntry) -> str:
    parts = [entry.title]
    for label, value in (
        ("taxa", entry.keywords),
        ("authors", entry.authors),
        ("format", ", ".join(entry.available_as) or None),
        ("description", entry.description),
        ("comment", entry.comment_body),
    ):
        if value:
            cleaned = " ".join(str(value).split())
            parts.append(f"{label}={cleaned[:300]}")
    return " | ".join(parts)


def build_taxonomy_prompt(entries: Sequence[CatalogEntry]) -> str:
    """Build the taxonomy consolidation prompt from seeds and catalog entries."""
    seed_lines = "\n".join(
        f"- {tag.label} ({tag.facet}): {tag.description} [{tag.standard_ref}]"
        for tag in SEED_TAGS
    )
    entry_lines = "\n".join(f"- {_entry_summary(entry)}" for entry in entries)
    return (
        "Curate a compact controlled vocabulary for a biodiversity identification "
        "catalog. Consolidate the seed terms below into 30 to 40 tags that cover "
        "the catalog entries. Keep both facets represented, use the seed labels "
        "where they fit, and prune obscure or unused groups. Every label must be "
        "unique, non-empty and suitable for a public filter interface.\n\n"
        "Return JSON only, with this shape:\n"
        "{\n"
        '  "version": 1,\n'
        '  "provenance": {\n'
        f'    "taxon": {json.dumps(SEED_PROVENANCE.taxon)},\n'
        f'    "habitat": {json.dumps(SEED_PROVENANCE.habitat)}\n'
        "  },\n"
        '  "tags": [\n'
        '    {"label": "...", "facet": "taxon", "description": "...", '
        '"standard_ref": "..."}\n'
        "  ]\n"
        "}\n\n"
        "Facets must be taxon or habitat. Keep habitat labels and descriptions "
        "curated and concise; do not copy EUNIS definitions or use EUNIS codes "
        "outside standard_ref. Taxon standard_ref values cite the relevant "
        "UKSI taxonGroup_s group. Habitat standard_ref values cite EUNIS in the "
        f'format "{EUNIS_REFERENCE_FORMAT}", for example '
        f'"{EUNIS_REFERENCE_EXAMPLE}". Separate multiple level 1 codes and '
        'level 2 codes with ", ", separate multiple level 1 names with "; ", '
        "and use a hyphen for a contiguous code range, for example "
        '"MB1-MG6".\n\n'
        f"Seed terms:\n{seed_lines}\n\n"
        f"Catalog entries:\n{entry_lines}\n"
    )


def parse_taxonomy(text: str) -> Taxonomy:
    """Validate generated JSON text as a taxonomy."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"taxonomy response is not valid JSON: {exc}") from exc
    return Taxonomy.model_validate(raw)


async def generate_taxonomy(
    entries: Sequence[CatalogEntry],
    generator: Generator,
    *,
    model: str = DEFAULT_TAXONOMY_MODEL,
) -> tuple[Taxonomy, GenerationResult]:
    """Draft a taxonomy from seed terms and extracted catalog entries."""
    result = await generator.generate(
        build_taxonomy_prompt(entries),
        model=model,
        json_mode=True,
        search=False,
        thinking_level="medium",
    )
    return parse_taxonomy(result.text), result
