# Plan: README archive and provenance revision

Date: 2026-12-08
Status: Complete
Branch: `docs/readme-archive-provenance`
Archived: `plans/archive/2026-12-08-readme-archive-provenance.md`

## Acceptance criteria

- [x] README describes a fixed archive of 736 Catalog Entries, states that no new entries are added, and limits maintenance to link metadata and Tags. Evidence: README introduction and archive boundary section.
- [x] README documents the source limits: the 23 July 2024 FSC index lists 764 entries, the local directory has 736 entry HTML files representing 725 distinct Drupal entries, 11 files are duplicate captures, encoded differently, of the same Drupal nodes and 39 indexed entries are absent. Evidence: README data rescue section.
- [x] README replaces the disappearance narrative with the Drupal 7 to static archive history, links prominently to the archived project site and original signpost, and links `retired` to the original signpost. Evidence: README introduction and `tests/test_web.py`.
- [x] README records that the signpost originated during Tomorrow's Biodiversity and was later supported through BioLinks, hosted by FSC and funded by the National Lottery Heritage Fund, FSC and the Esmée Fairbairn Foundation. Evidence: README introduction; web footer; `GLOSSARY.md`.
- [x] README makes clear that contributors submitted Catalog Entries to the FSC project site at `fscbiodiversity.uk`, not a separate FSC corporate site. Evidence: README introduction.
- [x] README has a contents list covering every top-level section. Evidence: README contents list.
- [x] README has a dedicated model-use section covering `gemini-4-hydrogen`, `gemini-decision-1` and `gemini-3.1-flash-lite`, including search grounding, thinking budgets and non-model checks. Evidence: README model section.
- [x] README reports taxonomy-generation and tagging costs, including superseded runs, separately from the 24 November verification total. Evidence: README cost section; December rows match `.idsignpost_costs.json`; November figures are retained because the ledger rolls over after 24 hours.
- [x] README replaces the `standard_ref` jargon with the agreed plain-English explanation. Evidence: README taxonomy section.
- [x] README filters the DuckDB example to live originals or confirmed Alternatives and preserves the shell's `%20` extraswaps encoding. Evidence: README DuckDB link; `tests/test_web.py`.
- [x] README documents that only primary `web_link` values are verified; `additional_web_links` are exported but unverified. Evidence: README catalogue contents and verification sections.
- [x] README documents Node.js 22 and browser-test setup for web contributors. Evidence: README development and testing section.
- [x] README has a licence and reuse section separating MIT software from original catalogue content. Evidence: README licence section.
- [x] README no longer presents 468 tests as the current suite size. Evidence: README rescue process section.
- [x] Web introduction and footer state the archive boundary, provenance and archive links; the footer DuckDB link is corrected. Evidence: `src/idsignpost/web/index.html`; `tests/test_web.py`.
- [x] `datasette.metadata.json` describes the maintained archive, points to the original signpost and no longer labels the catalogue data as MIT. Evidence: `datasette.metadata.json`.
- [x] `GLOSSARY.md` distinguishes the archived signpost from the revived dataset, and defines BioLinks and the FSC project site. Evidence: `GLOSSARY.md`.
- [x] The offline suite, targeted web tests, browser layout test and editorial checks pass. Evidence: 768 offline tests passed; browser layout test passed; ruff, format and ty passed in commit 13b2039.

## Out of scope

- Recovering the 39 omitted entries or deduplicating the 11 duplicate captures.
- Changing the raw HTML corpus, catalogue entries or extraction behaviour.
- Paid Gemini, Wayback or live network runs.
- Changes to global writing skills or policies. `docs/agents/writing-policy.md` stays unchanged.

## Evidence log

- Plan created before implementation (commit 68aea55).
- Implementation and web regression tests committed (commit 13b2039).
- Full offline suite passed: 768 tests, 2 deselected. Browser layout test passed. `ruff check`, `ruff format --check` and `ty check` passed.
- Code review tracked; fixes applied on top of 13b2039: domain vocabulary, source-link label, duplicate-capture wording, model-role duplication and November cost provenance.
- Review fixes committed (commit 3a8a2dd). Full offline suite, browser layout test, ruff and ty passed again in the pre-commit gate.
- Editorial style pass committed (commit ecc40cd). The full offline suite, browser layout test, ruff and ty passed again in the pre-commit gate.
