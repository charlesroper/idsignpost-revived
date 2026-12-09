# Plan: Sync README.md with generic landing page facts and DuckDB example

## Acceptance criteria

- [x] Update stale Wayback count in `README.md` (`648` entries, `88%` of total, `91%` of linked) to match `idsignpost.json` and the summary table.
  Evidence: `README.md` line 85 updated from `680` (`92%`/`95%`) to `648` (`88%`/`91%`), matching `idsignpost.json` (`648/736` total, `648/714` linked).
- [x] Align the `Live` row in the `README.md` Availability Status table with `GLOSSARY.md`, add generic landing pages and homepage Wayback suppression to pipeline step 3, and cross-link `NARRATIVE.md` section 28 from the catalogue summary and cost summary.
  Evidence: `README.md` updated at the Availability Status table, catalogue summary cross-link, cost summary cross-link and pipeline step 3.
- [x] Add a ready-to-run DuckDB Web Shell SQL example selecting all lost resources (`web_link_state = 'broken'`, `alternative_link IS NULL`, `wayback_link IS NULL`) without altering the intentional `idsignpost%20revived` encoding in the DuckDB Web Shell URL.
  Evidence: `README.md` adds a copy-pasteable `read_parquet(...)` SQL query returning all 42 lost Catalog Entries; DuckDB Web Shell URL encoding left untouched.
- [x] Keep prose aligned with `docs/agents/writing-policy.md` (`writing-well`, `ste-80`, `style-guardian`), zero em-dashes and Issue #47 (`Catalog Entry` preserved).
  Evidence: Verified against `tests/test_models.py` and `tests/test_provenance.py` (59 passed).
- [ ] Offline quality gate (`ruff`, `ty`, `pytest -q`, `check-diagrams`) and two-axis `/code-review` pass.
  Evidence: `tests/test_models.py`, `tests/test_provenance.py` and `check-diagrams` passed; full gate and `/code-review` pending.
