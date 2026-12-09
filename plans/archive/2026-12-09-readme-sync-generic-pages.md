---
title: Sync README.md with generic landing page facts and DuckDB example
date: 2026-12-09
status: completed
commit_range: d0f2a93
related_narrative: "NARRATIVE.md#28-9-december-2026-generic-landing-page-detection-and-opal-resolution"
---

# Plan: Sync README.md with generic landing page facts and DuckDB example

## Acceptance criteria

- [x] Update stale Wayback count in `README.md` (`648` entries, `88%` of total, `91%` of linked) to match `idsignpost.json` and the summary table.
  Evidence: `README.md` line 85 updated from `680` (`92%`/`95%`) to `648` (`88%`/`91%`), matching `idsignpost.json` (`648/736` total, `648/714` linked). Confirmed `182` deterministic pre-resolutions (`176` in `NARRATIVE.md` section 20 plus `6` OPAL pre-resolver matches in `idsignpost.json`) and spot-checked `guide-british-amphibians` plus all six non-OPAL `generic_page` repairs.
- [x] Align the `Live` row in the `README.md` Availability Status table with `GLOSSARY.md`, add generic landing pages and homepage Wayback suppression to pipeline step 3 and cross-link `NARRATIVE.md` section 28 from the catalogue summary and cost summary.
  Evidence: `README.md` updated at the Availability Status table, catalogue summary cross-link, cost summary cross-link and pipeline step 3.
- [x] Add a ready-to-run DuckDB Web Shell SQL example selecting all lost resources (`web_link_state = 'broken'`, `alternative_link IS NULL`, `wayback_link IS NULL`) without altering the intentional `idsignpost%20revived` encoding in the DuckDB Web Shell URL.
  Evidence: `README.md` adds a standalone `read_parquet(...)` SQL query returning all 42 lost Catalog Entries; DuckDB Web Shell URL encoding left untouched.
- [x] Keep prose aligned with `docs/agents/writing-policy.md` (`writing-well`, `ste-80`, `style-guardian`), zero em-dashes and Issue #47 (`Catalog Entry` preserved).
  Evidence: Verified against `tests/test_models.py` and `tests/test_provenance.py` and confirmed by Standards review (0 violations in `README.md`).
- [x] Offline quality gate (`ruff`, `ty`, `pytest -q`, `check-diagrams`) and two-axis `/code-review` pass.
  Evidence: `ruff`, `ty`, `pytest -q` (788 passed, 2 deselected), `check-diagrams` and two-axis `/code-review` (0 blockers, 0 major findings, 0 issues in `README.md`) passed on 9 December 2026.
