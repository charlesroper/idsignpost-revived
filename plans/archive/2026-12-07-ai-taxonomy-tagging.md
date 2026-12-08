---
title: AI Taxonomy Generation and Classifier in idsignpost extract
date: 2026-12-07
status: completed
commit_range: ec371df..8b3528f
---

# Plan: AI Taxonomy Generation and Classifier in `idsignpost extract`

> Post-completion correction, 8 December 2026: issue #29 replaced the UKHab habitat standard with EUNIS after a licence review. The historical text below is unchanged.

## Goal

Pre-generate a limited, standards-aligned two-facet **Taxonomy** (`Taxon Group` + `Habitat`, committed at repo root as `taxonomy.json`) and build an AI classifier (`gemini-decision-1` via Decisions API) directly into `idsignpost extract` with content-hash caching, exports, Datasette facets, and **ID Resource Signpost *Revived*** filtering.

## Stages

### Stage 1: Schema, SDK, Cost & Taxonomy Core
- Upgrade `google-genai>=3.2.0` in `pyproject.toml` and `uv.lock`.
- Add `tags: list[str] = Field(default_factory=list)` to `CatalogEntry` in `src/idsignpost/models.py` (preserving legacy `keywords`), plus tag-preservation/merge helpers keyed on tag-input fields (`title`, `description`, `authors`, `keywords`, `available_as`, `comment_body`).
- Add `src/idsignpost/taxonomy.py`: `Taxonomy`, `TaxonomyTag`, `Facet` (`"taxon"` | `"habitat"`) models, loader/validator for `taxonomy.json`, UKSI/NBN informal group + UKHab Level 1/2 + Coastal/Marine seed definitions, and `idsignpost taxonomy` generator using `gemini-4-hydrogen` (`thinking_level="medium"`, `generate_content` JSON schema).
- Update `src/idsignpost/cost.py` with `"taxonomy_generation"` and `"entry_tagging"` operations and rates for `gemini-4-hydrogen`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`, and `gemini-decision-1`.
- Add offline unit tests in `tests/test_models.py`, `tests/test_taxonomy.py`, and `tests/test_cost.py`.

### Stage 2: Decisions Classifier, Tag Cache & `extract` Integration
- Add `src/idsignpost/tagger.py` (and `src/idsignpost/tag_cache.py` for `.tag_cache.json`, gitignored):
  - Compute `(entry_content_hash, taxonomy_hash)` cache keys and store calibrated per-tag probabilities.
  - Call `client.aio.decisions.create` (`v1beta`, `gemini-decision-1`) with `noul` questions per tag on extracted entry text only, bounded concurrency (default `10`), retry backoff on `429`/`5xx`/timeouts, and periodic/interrupt cache saves.
  - Apply deterministic selection rules: 1 to 3 taxon tags (`>= 0.50` probability, falling back to top-scoring taxon / general fallback tag), 0 to 2 habitat tags (`>= 0.65` probability), strictly validated against `taxonomy.json`.
- Wire tagging into `src/idsignpost/extract.py` and `src/idsignpost/cli.py`:
  - Add `uv run idsignpost taxonomy` subcommand.
  - Add `--skip-tags`, `--refresh-tags`, `--tag-model`, `--tag-concurrency`, and `--taxonomy` to `extract` (and `run`), requiring `GEMINI_API_KEY` only when uncached entries need tagging and `--skip-tags` is not set.
- Add offline unit/integration tests in `tests/test_tagger.py`, `tests/test_extract.py`, and `tests/test_cli.py`.

### Stage 3: Pre-generate `taxonomy.json` & Run Classifier on Catalog
- Run `uv run idsignpost taxonomy` against the 736 extracted entries to generate `taxonomy.json`, review and curate labels/descriptions against UKSI/NBN and UKHab standards.
- Run `uv run idsignpost extract` to classify all 736 entries into `idsignpost.json` and verify distribution/edge cases.

### Stage 4: Exports, Datasette & Web UI (`ID Resource Signpost Revived`)
- Update `src/idsignpost/export.py` and `datasette.metadata.json`:
  - Export `tags` in CSV (`"; "` joined), Parquet (`pa.list_(pa.string())`), Markdown, and SQLite (`tags` JSON column, normalised `entry_tags` table with `FOREIGN KEY`, `entries_fts` indexing, and Datasette facets).
- Update `src/idsignpost/web/` (`index.html`, `app.js`, `catalogue.js`, `styles.css`) and `.github/workflows/pages.yml`:
  - Copy `taxonomy.json` in `pages.yml` and load `./taxonomy.json` in the web app.
  - Render collapsible **Taxon group** and **Habitat** checkbox facets with live counts, OR-within-facet / AND-across-facets filtering, URL query state (`?taxon=...&habitat=...`), clickable card tag badges, search inclusion, and CSV export column.
- Run `uv run idsignpost export` to regenerate `idsignpost.csv`, `idsignpost.parquet`, `idsignpost.md`, and `idsignpost.db`.
- Update `tests/test_export.py`, `tests/test_web.py`, `tests/test_web_theme.py`, `tests/js/catalogue.test.mjs`, and run browser layout verification per `docs/agents/browser-verification.md`.

### Stage 5: Documentation, Full Verification & Plan Archival
- Document UKSI/NBN and UKHab terms list provenance and taxonomy/tagging usage in `README.md` (following `docs/agents/writing-policy.md`).
- Update `SPEC.md` and `NARRATIVE.md`.
- Run full quality gate (`uv run ruff check --fix .`, `uv run ruff format .`, `uv run ty check`, `uv run pytest`, and Node/browser checks).
- Archive `PLAN.md` to `plans/archive/` and update `plans/README.md`.
