"""Tests for third-party standard provenance records."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "docs" / "provenance" / "standards.json"
TAXONOMY = ROOT / "taxonomy.json"
CATALOG = ROOT / "idsignpost.json"
CURRENT_DOCS = (ROOT / "README.md", ROOT / "SPEC.md", ROOT / "GLOSSARY.md")
# Runtime data checked by the UKHab guard. The narrative, ADRs, research notes
# and archived plans are historical records and may name rejected standards.
RUNTIME_DATA = (
    TAXONOMY,
    CATALOG,
    ROOT / "idsignpost.csv",
    ROOT / "idsignpost.md",
    ROOT / "idsignpost.parquet",
    ROOT / "idsignpost.db",
)
SOURCE_TOKENS = ("NBN", "UKHab", "JNCC", "EUNIS", "UKSI")
REQUIRED_FIELDS = {
    "key",
    "name",
    "version",
    "publisher",
    "url",
    "licence",
    "attribution",
    "permitted_use",
    "licence_status",
    "checked_at",
}
LICENCE_STATUSES = {"approved", "pending", "restricted"}
# Values of the NBN species-search taxonGroup_s facet, which is derived from
# UKSI. Captured live on 7 December 2026. These are NBN spellings of the UKSI
# groups, not a UKSI release.
NBN_TAXON_GROUP_VALUES = frozenset(
    {
        "acarine (Acari)",
        "acorn worm (Hemichordata)",
        "alga",
        "amphibian",
        "annelid",
        "arrow worm (Chaetognatha)",
        "bacterium",
        "beardworm (Pogonophora)",
        "bird",
        "bony fish (Actinopterygii)",
        "bryozoan",
        "cartilagenous fish (Chondrichthyes)",
        "centipede",
        "chromist",
        "clubmoss",
        "coelenterate (=cnidarian)",
        "comb jelly (Ctenophora)",
        "conifer",
        "crustacean",
        "cyanobacterium",
        "diatom",
        "echinoderm",
        "entoproct",
        "false scorpion (Pseudoscorpiones)",
        "fern",
        "flatworm (Turbellaria)",
        "flowering plant",
        "foraminiferan",
        "fungoid",
        "fungus",
        "gastrotrich",
        "gnathostomulid",
        "hairworm (Nematomorpha)",
        "harvestman (Opiliones)",
        "hornwort",
        "horseshoe worm (Phoronida)",
        "horsetail",
        "insect - beetle (Coleoptera)",
        "insect - booklouse (Psocoptera)",
        "insect - bristletail (Archaeognatha)",
        "insect - butterfly",
        "insect - caddis fly (Trichoptera)",
        "insect - cockroach (Blattodea)",
        "insect - dragonfly (Odonata)",
        "insect - earwig (Dermaptera)",
        "insect - flea (Siphonaptera)",
        "insect - hymenopteran",
        "insect - lacewing (Neuroptera)",
        "insect - louse (Phthiraptera)",
        "insect - mayfly (Ephemeroptera)",
        "insect - moth",
        "insect - orthopteran",
        "insect - scorpion fly (Mecoptera)",
        "insect - silverfish (Thysanura)",
        "insect - snakefly (Raphidioptera)",
        "insect - stick insect (Phasmida)",
        "insect - stonefly (Plecoptera)",
        "insect - stylops (Strepsiptera)",
        "insect - thrips (Thysanoptera)",
        "insect - true bug (Hemiptera)",
        "insect - true fly (Diptera)",
        "jawless fish (Agnatha)",
        "lampshell (Brachiopoda)",
        "lichen",
        "liverwort",
        "loriciferan",
        "marine mammal",
        "mesozoan",
        "millipede",
        "mollusc",
        "monogenean",
        "moss",
        "mud dragon (Kinorhyncha)",
        "pauropod",
        "peanut worm (Sipuncula)",
        "priapulid",
        "protozoan",
        "proturan",
        "quillwort",
        "reptile",
        "ribbon worm (Nemertea)",
        "rotifer",
        "roundworm (Nematoda)",
        "sea spider (Pycnogonida)",
        "slime mould",
        "spider (Araneae)",
        "sponge (Porifera)",
        "spoon worm (Echiura)",
        "springtail (Collembola)",
        "stonewort",
        "symphylan",
        "tapeworm (Cestoda)",
        "terrestrial mammal",
        "thorny-headed worm (Acanthocephala)",
        "trematode",
        "tunicate (Urochordata)",
        "two-tailed bristletail (Diplura)",
        "unassigned",
        "undetermined",
        "waterbear (Tardigrada)",
    }
)


def load_register() -> list[dict[str, Any]]:
    payload = json.loads(REGISTER.read_text(encoding="utf-8"))
    return payload["standards"]


def load_taxonomy() -> dict[str, Any]:
    return json.loads(TAXONOMY.read_text(encoding="utf-8"))


def registered_key(text: str, keys: list[str]) -> list[str]:
    return [
        key
        for key in keys
        if text == key or text.startswith(f"{key} ") or text.startswith(f"{key}:")
    ]


def test_register_entries_have_required_provenance_fields() -> None:
    for entry in load_register():
        missing = REQUIRED_FIELDS - set(entry)
        assert missing == set(), f"{entry.get('key')} missing {sorted(missing)}"
        for field in REQUIRED_FIELDS - {"licence_status"}:
            assert entry[field], f"{entry.get('key')} has an empty {field}"
        assert entry["licence_status"] in LICENCE_STATUSES, entry["key"]


def test_register_keys_are_unique_and_trimmed_ascii() -> None:
    keys = [str(entry["key"]) for entry in load_register()]
    assert len(keys) == len(set(keys))
    for key in keys:
        assert key.isascii()
        assert key == key.strip()


def test_unapproved_sources_record_a_follow_up_decision() -> None:
    follow_ups: dict[str, object] = {}
    for entry in load_register():
        if entry["licence_status"] != "approved":
            assert entry.get("licence_note"), entry["key"]
            assert isinstance(entry.get("follow_up_issue"), int), entry["key"]
            follow_ups[str(entry["key"])] = entry["follow_up_issue"]
    assert follow_ups == {"JNCC": 29, "UKHab": 29}


def test_taxon_standard_refs_cite_known_uksi_groups() -> None:
    prefix = "UKSI taxonGroup_s: "
    taxon_tags = [tag for tag in load_taxonomy()["tags"] if tag["facet"] == "taxon"]
    assert taxon_tags, "taxonomy has no taxon tags to validate"
    for tag in taxon_tags:
        standard_ref = str(tag["standard_ref"])
        assert standard_ref.startswith(prefix), f"{tag['label']}: {standard_ref!r}"
        for value in standard_ref.removeprefix(prefix).split(" + "):
            assert value in NBN_TAXON_GROUP_VALUES, f"{tag['label']}: unknown {value!r}"


def test_taxonomy_standard_refs_do_not_name_unregistered_sources() -> None:
    keys = [str(entry["key"]) for entry in load_register()]
    for tag in load_taxonomy()["tags"]:
        standard_ref = str(tag["standard_ref"])
        sources = standard_ref.split(":", 1)[0]
        for source in sources.split(" / "):
            matches = registered_key(source, keys)
            assert len(matches) == 1, (
                f"{tag['label']}: {source!r} matched {matches} in {standard_ref!r}"
            )


def test_taxonomy_standard_refs_start_with_a_registered_key() -> None:
    keys = [str(entry["key"]) for entry in load_register()]
    for tag in load_taxonomy()["tags"]:
        standard_ref = str(tag["standard_ref"])
        matches = registered_key(standard_ref, keys)
        assert len(matches) == 1, f"{tag['label']}: {standard_ref!r} matched {matches}"


def test_taxonomy_facet_provenance_names_a_registered_source() -> None:
    keys = [str(entry["key"]) for entry in load_register()]
    expected_prefix = {
        "taxon": "UKSI taxonGroup_s ",
        "habitat": "EUNIS habitat classification ",
    }
    provenance = load_taxonomy()["provenance"]
    for facet, text in provenance.items():
        assert str(text).startswith(expected_prefix[facet]), f"{facet}: {text!r}"
        assert "NBN" not in str(text), f"{facet}: unregistered NBN source in {text!r}"
        matches = registered_key(str(text), keys)
        assert len(matches) == 1, f"{facet}: {text!r} matched {matches}"


def test_current_docs_name_only_registered_sources() -> None:
    keys = {str(entry["key"]) for entry in load_register()}
    for path in CURRENT_DOCS:
        text = path.read_text(encoding="utf-8")
        for token in SOURCE_TOKENS:
            if token in text:
                assert token in keys, f"{path.name} names unregistered source {token!r}"


def test_current_docs_and_runtime_data_have_no_ukhab_references() -> None:
    for path in (*CURRENT_DOCS, *RUNTIME_DATA):
        assert b"UKHab" not in path.read_bytes(), f"{path.name} names UKHab"


def test_catalog_tags_use_only_taxonomy_labels() -> None:
    facets = {tag["label"]: tag["facet"] for tag in load_taxonomy()["tags"]}
    entries = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert len(entries) == 736
    for entry in entries:
        assert set(entry["tags"]) <= set(facets), entry["id"]
        counts = Counter(facets[label] for label in entry["tags"])
        assert 1 <= counts["taxon"] <= 3, entry["id"]
        assert counts["habitat"] <= 2, entry["id"]
