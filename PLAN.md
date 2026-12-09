# Plan: README Restructure and Writing-Policy Revision

Branch: `docs/readme-restructure`  
Related ticket: [Issue #47](https://github.com/charlesroper/idsignpost-revived/issues/47) (UK English rename `Catalog Entry` / `CatalogEntry` -> `Catalogue Entry` / `CatalogueEntry`, tracked separately)

## Acceptance Criteria

- [ ] `README.md` follows the 13-section visitor-first to maintainer-last order with no manual `## Contents` and no duplicated sections.
- [x] Deep archival content (seven legacy defects, five exemplars, six-stage rescue breakdown, dated Nov/Dec 2026 cost audit tables) is preserved in `NARRATIVE.md` and linked from `README.md`. (Relocated into `NARRATIVE.md` sections 20 and 24; README links to follow.)
- [ ] `## Model usage and costs` gives a practical, reader-friendly low-cost summary in `README.md`.
- [ ] The flaky Mermaid block is replaced by a committed static SVG (`docs/assets/pipeline.svg`) with informative alt text.
- [ ] All operational sections pass the 5-point `ste-80` checklist; all prose sections pass `writing-well` and Stage 2 `style-guardian`; zero em-dashes remain.
- [ ] Terminology matches `GLOSSARY.md` (with `Catalog Entry` retained pending Issue #47), the `####` heading skip is fixed and the DuckDB Web Shell URL encoding is kept unchanged.
- [ ] Offline quality gate passes (`uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pytest`).

## Progress Log

- Created branch `docs/readme-restructure` and root `PLAN.md`.
