---
title: Store UKSI and EUNIS vocabulary data in machine-readable files
date: 2026-12-08
status: completed
commit_range: 0005ced..a673d6f
---

# Plan: Store UKSI and EUNIS vocabulary data in machine-readable files

Issue: #40

## Acceptance criteria

- [x] The UKSI group list moves out of `tests/test_provenance.py` into a JSON data file with its source URL, capture date and a note that it is an NBN Atlas API snapshot.
  Evidence: `src/idsignpost/data/uksi-taxon-groups.json`; `tests/test_provenance.py` reads it with `load_uksi_taxon_groups()`.
- [x] The EUNIS mapping moves out of the Python seed definitions and records all 11 Habitat labels, level 1 and level 2 codes and names, the reference strings and the EUNIS version.
  Evidence: `src/idsignpost/data/eunis-habitat-map.json`; `SEED_TAGS` builds its habitat entries with `load_eunis_habitat_map()`.
- [x] The generator and tests read one source of truth for each standard.
  Evidence: `src/idsignpost/standards.py` loads both files; `src/idsignpost/taxonomy.py` builds habitat seeds from the EUNIS map, and `tests/test_provenance.py` validates UKSI references against the snapshot.
- [x] The register and research note point to the data files.
  Evidence: `data_file` entries in `docs/provenance/standards.json`; links in `docs/research/nbn-jncc-eunis-licence-review.md`.
- [x] Tests validate the committed `taxonomy.json` against the EUNIS map.
  Evidence: `tests/test_taxonomy.py::test_committed_taxonomy_habitat_refs_match_eunis_map`.
- [x] No full external dataset is stored, and no UKHab-derived values return.
  Evidence: the data files hold only the 100 UKSI group values and 11 EUNIS habitat mappings; both are in the UKHab runtime-data guard.
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check` and `uv run pytest -q` pass.
  Evidence: 761 passed, 2 deselected on 8 December 2026.

## Verification

- `uv run pytest -q`
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run ty check`
- `uv build --wheel` includes both files under `idsignpost/data/`.
