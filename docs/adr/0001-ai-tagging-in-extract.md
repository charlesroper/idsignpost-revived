# Embed AI taxonomy tagging in extract using Gemini Decisions API

We decided to run controlled-vocabulary **Tag** classification directly inside `idsignpost extract` using `gemini-decision-1` (Decisions API, `google-genai>=3.2.0`), while generating the curated two-facet **Taxonomy** (`taxonomy.json`) ahead of time via `idsignpost taxonomy` (`gemini-4-hydrogen`).

## Considered Options

- **Keep `extract` purely offline HTML parsing and tag in `verify` or a separate `tag` step:** Preserves `extract` as zero-network, zero-key, but splits catalog creation from subject classification and forces downstream workflows to coordinate an extra stage before exporting or inspecting metadata.
- **Classify batches of entries with `generate_content` structured JSON (`gemini-3.5-flash-lite`):** Reuses the existing `Generator` seam without upgrading `google-genai`, but lacks calibrated per-tag probabilities for separating confident **Habitat** matches from fallback **Taxon Group** picks and requires retry logic for dropped IDs or malformed JSON.

## Consequences

- `idsignpost extract` is no longer strictly offline by default when uncached entries exist (`GEMINI_API_KEY` is required unless `--skip-tags` is passed or all entries hit unchanged `idsignpost.json` / `.tag_cache.json` entries).
- `pyproject.toml` must require `google-genai>=3.2.0` for `v1beta` `decisions.create`, and `cost.py` / Gemini adapters must support both `thinking_level` (for `gemini-4-hydrogen`) and Decisions API token accounting alongside `verify`'s existing `gemini-3.1-flash-lite` `thinking_budget=0` path.
