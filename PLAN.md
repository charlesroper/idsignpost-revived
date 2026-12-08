# Plan: README archive and provenance revision

Date: 2026-12-08
Status: In progress
Branch: `docs/readme-archive-provenance`

## Acceptance criteria

- [ ] README describes a fixed archive of 736 file-derived Catalog Entries, states that no new entries are added, and limits maintenance to link metadata and Tags. Evidence: README introduction and archive boundary section.
- [ ] README documents the source limits: the 23 July 2024 FSC index lists 764 entries, the local directory has 736 entry HTML files representing 725 distinct Drupal entries, 11 files are duplicate captures and 39 indexed entries are absent. Evidence: README data rescue section.
- [ ] README replaces the disappearance narrative with the Drupal 7 to static archive history, links prominently to the archived project site and original signpost, and links `retired` to the original signpost. Evidence: README introduction and `tests/test_web.py`.
- [ ] README records that the signpost originated during Tomorrow's Biodiversity and was later supported through BioLinks, hosted by FSC and funded by the National Lottery Heritage Fund, FSC and the Esmée Fairbairn Foundation. Evidence: README introduction; web footer; `GLOSSARY.md`.
- [ ] README makes clear that contributors submitted records to the FSC project site at `fscbiodiversity.uk`, not a separate FSC corporate site. Evidence: README introduction.
- [ ] README has a contents list covering every top-level section. Evidence: README contents list.
- [ ] README has a dedicated model-use section covering `gemini-4-hydrogen`, `gemini-decision-1` and `gemini-3.1-flash-lite`, including search grounding, thinking budgets and non-model checks. Evidence: README model section.
- [ ] README reports taxonomy-generation and tagging costs, including superseded runs, separately from the 24 November verification total. Evidence: README cost section and `.idsignpost_costs.json`.
- [ ] README replaces the `standard_ref` jargon with the agreed plain-English explanation. Evidence: README taxonomy section.
- [ ] README fixes the DuckDB example URL and filters to live or recovered entries. Evidence: README DuckDB link; `tests/test_web.py`.
- [ ] README documents that only primary `web_link` values are verified; `additional_web_links` are exported but unverified. Evidence: README catalogue contents and verification sections.
- [ ] README documents Node.js 22 and browser-test setup for web contributors. Evidence: README development and testing section.
- [ ] README has a licence and reuse section separating MIT software from original catalogue content. Evidence: README licence section.
- [ ] README no longer presents 468 tests as the current suite size. Evidence: README rescue process section.
- [ ] Web introduction and footer state the archive boundary, provenance and archive links; the footer DuckDB link is corrected. Evidence: `src/idsignpost/web/index.html`; `tests/test_web.py`.
- [ ] `datasette.metadata.json` describes the maintained archive, points to the original signpost and no longer labels the catalogue data as MIT. Evidence: `datasette.metadata.json`.
- [ ] `GLOSSARY.md` distinguishes the archived signpost from the revived dataset, and defines BioLinks and the FSC project site. Evidence: `GLOSSARY.md`.
- [ ] The offline suite, targeted web tests, browser layout test and editorial checks pass. Evidence: command output recorded in the final plan update.

## Out of scope

- Recovering the 39 omitted entries or deduplicating the 11 duplicate captures.
- Changing the raw HTML corpus, catalogue records or extraction behaviour.
- Paid Gemini, Wayback or live network runs.
- Changes to global writing skills or policies. `docs/agents/writing-policy.md` stays unchanged.

## Evidence log

- Plan created before implementation.
