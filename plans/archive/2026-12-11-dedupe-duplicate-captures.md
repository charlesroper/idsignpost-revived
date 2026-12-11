---
title: Duplicate-capture removal
date: 2026-12-11
status: completed
commit_range: 21bace8..35e9e0a
related_narrative: "NARRATIVE.md#30-11-december-2026-duplicate-capture-removal"
---

# Plan: Duplicate-capture removal

## Scope

Remove the 11 repeated HTTrack captures of the same Drupal node from the catalogue, without merging the six **Duplicate Submissions** that share a title and link but have distinct canonical URLs. Keep the change modular so the existing catalogue can be cleaned without repeating extraction, tagging or link verification.

## Acceptance criteria

- [x] `src/idsignpost/dedupe.py` groups Catalog Entries by canonical URL and keeps the file matching the canonical basename, falling back to first input order.
  Evidence: `canonical_url`, `dedupe_entries` and `dedupe_catalog` in `src/idsignpost/dedupe.py`; tested in `tests/test_dedupe.py`.
- [x] `extract_catalog` applies duplicate-capture removal automatically.
  Evidence: `src/idsignpost/extract.py` calls `canonical_url` plus `dedupe_entries`; tested in `tests/test_extract.py::test_extract_catalog_deduplicates_repeated_captures`.
- [x] `idsignpost dedupe` filters an existing `idsignpost.json` and regenerates JSON, CSV, Parquet, Markdown and SQLite offline.
  Evidence: `_cmd_dedupe` in `src/idsignpost/cli.py`; tested in `tests/test_cli.py::test_dedupe_rewrites_catalog_and_all_exports`.
- [x] The six **Duplicate Submissions** remain in `idsignpost.json`.
  Evidence: `fleas-siphonaptera-2nd-ed`, `key-identification-british-elmidae` and their `-0` counterparts remain in `idsignpost.json` after the run; distinct pages are covered by `tests/test_dedupe.py::test_dedupe_keeps_distinct_pages_and_pages_without_a_canonical_link`.
- [x] Unit, extraction and CLI tests cover canonical grouping, tie-breaking, missing canonical links and the standalone command.
  Evidence: `tests/test_dedupe.py`, `tests/test_extract.py` and `tests/test_cli.py`.
- [x] `idsignpost.json` and every export contain 725 Catalog Entries.
  Evidence: `uv run idsignpost dedupe` removed 11 duplicate captures and wrote 725 entries to all five outputs.
- [x] `GLOSSARY.md`, `SPEC.md`, `README.md`, `NARRATIVE.md` and `datasette.metadata.json` describe the new identity rule and post-dedupe counts.
  Evidence: **Duplicate Capture** and **Duplicate Submission** added to `GLOSSARY.md`; extraction rule and CLI command added to `SPEC.md`; README counts and health table updated; Section 30 added to `NARRATIVE.md`; Datasette descriptions updated.
- [x] Offline quality gate passes.
  Evidence: `uv run ruff check .`, `uv run ruff format --check .`, `uv run rumdl check .`, `uv run ty check` and `uv run pytest -q` (810 passed, 3 deselected).

## Documentation

- `GLOSSARY.md`: **Duplicate Capture** and **Duplicate Submission** definitions.
- `SPEC.md`: canonical URL grouping rule, CLI command and test coverage.
- `README.md`: 725-entry counts, post-dedupe health table and offline `dedupe` command.
- `NARRATIVE.md`: Section 30.
- `datasette.metadata.json`: 725-entry descriptions.
