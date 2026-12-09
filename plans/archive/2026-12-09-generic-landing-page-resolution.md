---
title: Generic landing page detection and OPAL resolution
date: 2026-12-09
status: completed
commit_range: 3ec04c7..8f51855
related_narrative: "NARRATIVE.md#28-9-december-2026-generic-landing-page-detection-and-opal-resolution"
---

# Plan: Generic landing page detection and OPAL resolution

## Acceptance criteria

- [x] `CatalogEntry` accepts canonical `web_link_status = "generic_page"`.
  Evidence: `src/idsignpost/models.py` adds `"generic_page"` to `CANONICAL_STATUS_ERRORS`; verified in `tests/test_models.py::test_status_accepts_canonical_values`.
- [x] `Verifier.verify` and `run_verification` detect `ok` generic landing pages (URLs shared by two or more distinct guide titles across the full catalogue, and bare root or `GENERIC_HUBS` URLs whose page title and H1 do not clearly match the entry title), run page-match verification, mark mismatches `broken` (`"generic_page"`), keep matching dedicated sites `ok`, suppress homepage Wayback snapshots for `"generic_page"` entries (using the **Alternative** snapshot when recovered or `None` when unrecovered) and handle warm caches.
  Evidence: `src/idsignpost/pipeline.py` implements `_shared_web_links`, `_is_generic_landing_candidate`, `_is_bot_challenge` exemption, Wayback suppression and full-catalog shared-URL computation; verified in `tests/test_pipeline.py` (143 passed).
- [x] `GeminiFinder` uses non-redirect phrasing in `verify_redirect` when `resolved_url` is `None` and permits searching the entry's host in `discover` when `web_link_status == "generic_page"`.
  Evidence: `src/idsignpost/gemini_finder.py` updates `verify_redirect` and adds `GENERIC_PAGE_DISCOVERY_PROMPT`; verified in `tests/test_gemini_finder.py` (65 passed).
- [x] `PublisherPreResolver` deterministically indexes Imperial's OPAL survey pages, matches English identification guide PDFs to OPAL Catalog Entries, skips Welsh and unrelated report PDFs and falls back cleanly when no Imperial PDF matches.
  Evidence: `src/idsignpost/pre_resolver.py` implements `_resolve_opal` and `_load_opal_index`; verified offline in `tests/test_pre_resolver.py` (32 passed) and smoke-checked against live Imperial pages (6/6 hosted guides matched, 6/6 non-hosted returned `[]`).
- [x] `GLOSSARY.md`, `SPEC.md` and `NARRATIVE.md` reflect the refined domain definitions, `"generic_page"` verification flow and OPAL pre-resolver.
  Evidence: `GLOSSARY.md`, `SPEC.md` and `NARRATIVE.md` (Section 27) updated on 9 December 2026.
- [x] Live verification refreshes newly flagged generic landing page Catalog Entries (including OPAL) and updates committed exports (`idsignpost.json`, `idsignpost.csv`, `idsignpost.parquet`, `idsignpost.md`, `idsignpost.db`).
  Evidence: Live run checked 50 flagged `ok` entries ($1.11, 146 Gemini calls), keeping 5 `ok` (`xeno-canto` exempted from bot-challenge false positive) and marking 44 `generic_page` (14 with verified Alternatives, including 8 of 12 OPAL entries; 30 unrecovered); all exports regenerated for 736 entries.
- [x] Offline quality gate (`ruff`, `ty`, `pytest`) and two-axis `/code-review` pass.
  Evidence: Two-axis `/code-review` completed (0 blockers, 0 major findings; review fixes committed in `8f51855`); `ruff check .`, `ruff format --check .`, `ty check` and `pytest -q` (785 passed, 2 deselected) passed on 9 December 2026.
