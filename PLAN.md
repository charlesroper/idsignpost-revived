# Plan: Duplicate-capture removal

## Scope

Remove the 11 repeated HTTrack captures of the same Drupal node from the catalogue, without merging the six **Duplicate Submissions** that share a title and link but have distinct canonical URLs. Keep the change modular so the existing catalogue can be cleaned without repeating extraction, tagging or link verification.

## Acceptance criteria

- [ ] `src/idsignpost/dedupe.py` groups Catalog Entries by canonical URL and keeps the file matching the canonical basename, falling back to first input order.
- [ ] `extract_catalog` applies duplicate-capture removal automatically.
- [ ] `idsignpost dedupe` filters an existing `idsignpost.json` and regenerates JSON, CSV, Parquet, Markdown and SQLite offline.
- [ ] The six **Duplicate Submissions** remain in `idsignpost.json`.
- [ ] Unit, extraction and CLI tests cover canonical grouping, tie-breaking, missing canonical links and the standalone command.
- [ ] `idsignpost.json` and every export contain 725 Catalog Entries.
- [ ] `GLOSSARY.md`, `SPEC.md`, `README.md`, `NARRATIVE.md` and `datasette.metadata.json` describe the new identity rule and post-dedupe counts.

## Evidence

- Code: `src/idsignpost/dedupe.py`, `src/idsignpost/extract.py`, `src/idsignpost/cli.py`.
- Tests: `tests/test_dedupe.py`, `tests/test_extract.py`, `tests/test_cli.py`.
- Data: `idsignpost.json` (725 entries), `idsignpost.csv`, `idsignpost.parquet`, `idsignpost.md`, `idsignpost.db`.
- Documentation: `GLOSSARY.md`, `SPEC.md`, `README.md`, `NARRATIVE.md`, `datasette.metadata.json`.
