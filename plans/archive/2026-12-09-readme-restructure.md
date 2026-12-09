---
date: 2026-12-09
status: Completed
commits: 02c927d..f21082d
narrative: NARRATIVE.md#27-9-december-2026-readme-restructure-and-writing-policy-revision
---

# Plan: README Restructure and Writing-Policy Revision

Branch: `docs/readme-restructure`  
Related ticket: [Issue #47](https://github.com/charlesroper/idsignpost-revived/issues/47) (UK English rename `Catalog Entry` / `CatalogEntry` -> `Catalogue Entry` / `CatalogueEntry`, tracked separately)

## Acceptance Criteria

- [x] `README.md` follows the 13-section visitor-first to maintainer-last order with no manual `## Contents` and no duplicated sections. (Commit `a2cd906`.)
- [x] Deep archival content (seven legacy defects, five exemplars, six-stage rescue breakdown, dated Nov/Dec 2026 cost audit tables) is preserved in `NARRATIVE.md` and linked from `README.md`. (Commits `02c927d`, `a2cd906`.)
- [x] `## Model usage and costs` gives a practical, reader-friendly low-cost summary in `README.md`. (Commit `a2cd906`.)
- [x] The flaky Mermaid block is replaced by deterministic light and dark SVGs (`docs/assets/pipeline-light.svg`, `docs/assets/pipeline-dark.svg`) rendered from `docs/assets/pipeline.mmd` via `tools/diagrams/` with informative alt text. (Commit `f21082d`, superseding the hand-coded SVG in `a2cd906`.)
- [x] All operational sections pass the 5-point `ste-80` checklist; all prose sections pass `writing-well` and Stage 2 `style-guardian`; zero em-dashes remain. (Commit `a2cd906`.)
- [x] Terminology matches `GLOSSARY.md` (with `Catalog Entry` retained pending Issue #47), the `####` heading skip is fixed and the DuckDB Web Shell URL encoding is kept unchanged. (Commit `a2cd906`.)
- [x] Offline quality gate passes (`uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pytest`: 773 passed, 2 deselected).
