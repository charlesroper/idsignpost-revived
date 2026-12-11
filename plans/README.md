# Project Plans

This directory preserves plans, stage breakdowns, and execution blueprints for milestones in this repository.

Archived plans are historical records. Do not rewrite them during a documentation or style pass; update current guidance in `SPEC.md`, `NARRATIVE.md` or `README.md` instead.

## Plan Lifecycle

To keep the workspace clean and avoid confusing agents with stale task lists:

1. **Active plans:** While a multi-stage milestone is in progress, its blueprint lives at the repository root as `PLAN.md`.
2. **Execution:** Stages and checklists in `PLAN.md` are updated as work proceeds.
3. **Archival:** When all stages pass quality gates and are committed:
   - High-level design rationale and milestones are summarized into `NARRATIVE.md`.
   - Architectural and schema changes are codified in `SPEC.md`.
   - `PLAN.md` is moved to `plans/archive/YYYY-MM-DD-<slug>.md` with frontmatter recording its date, status, commit range, and related narrative sections.
   - The root `PLAN.md` is removed.
   - The index below is updated.

## Plan Archive

| Plan | Date | Status | Commits | Summary |
|---|---|---|---|---|
| [Code Review Resolution](archive/2026-10-27-code-review-resolution.md) | 2026-10-27 | Completed | `791f554..e9a0323` | Fix candidate redirect validation, deduplicate verification fields, remove scripts, add Wayback fallback |
| [Gemini Model Optimisation and Cost Tracking](archive/2026-10-29-gemini-model-optimisation-and-cost-tracking.md) | 2026-10-29 | Completed | `cf514ac` | Scope search grounding to discovery, split models, add session cost tracking and on-demand cost command |
| [AI Taxonomy Generation and Classifier](archive/2026-12-07-ai-taxonomy-tagging.md) | 2026-12-07 | Completed | `ec371df..8b3528f` | Add UKSI and EUNIS taxonomy, Decisions classifier, tag cache, exports and web facets |
| [Remediation Audit Close-out](archive/2026-12-08-remediation-audit-closeout.md) | 2026-12-08 | Completed | `56b5526..0413c7b` | Record the UKHab retrospective, confirm the provenance gate and close the remediation tickets |
| [UKSI and EUNIS Vocabulary Data](archive/2026-12-08-uksi-eunis-vocabulary-data.md) | 2026-12-08 | Completed | `0005ced..a673d6f` | Move the UKSI and EUNIS vocabularies into bundled JSON files read through `importlib.resources` |
| [Wheel Vocabulary Data Check](archive/2026-12-08-wheel-vocabulary-data-check.md) | 2026-12-08 | Completed | `89cd856..4ee5ff9` | Add a CI check that the built wheel contains the bundled UKSI and EUNIS data |
| [README Archive and Provenance Revision](archive/2026-12-08-readme-archive-provenance.md) | 2026-12-08 | Completed | `68aea55..ecc40cd` | Correct archive provenance and source limits, add model use and complete model costs, align public copy |
| [README Restructure and Writing-Policy Revision](archive/2026-12-09-readme-restructure.md) | 2026-12-09 | Completed | `02c927d..f21082d` | Reorder README visitor-first, apply Writing Well/STE-80/Guardian policy, render deterministic light/dark SVGs from Mermaid and relocate deep audit tables to NARRATIVE.md |
| [Generic Landing Page Detection and OPAL Resolution](archive/2026-12-09-generic-landing-page-resolution.md) | 2026-12-09 | Completed | `3ec04c7..8f51855` | Detect generic landing pages (`generic_page`), suppress homepage Wayback links, index Imperial OPAL survey PDFs and refresh catalog exports |
| [README Generic-Page Sync and DuckDB Example](archive/2026-12-09-readme-sync-generic-pages.md) | 2026-12-09 | Completed | `d0f2a93` | Sync README Wayback count, Availability Status and pipeline prose with 9 December facts and add DuckDB lost-guides query |
| [Duplicate-Capture Removal](archive/2026-12-11-dedupe-duplicate-captures.md) | 2026-12-11 | Completed | `21bace8..405ff6b` | Remove 11 duplicate captures, add the offline `dedupe` command and refresh all five exports |

Post-completion correction: issue #29 replaced the original UKHab habitat standard with EUNIS after a licence review.
