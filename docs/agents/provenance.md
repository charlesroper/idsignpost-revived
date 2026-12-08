# Third-party standards and provenance

Before naming an external taxonomy, classification, dataset or controlled vocabulary in a spec, ADR, code, test, prompt or data file, record it in `docs/provenance/standards.json`. An unresolved licence blocks implementation.

## Register entries

Each entry records:

- `key`: the short prefix used by `standard_ref` values.
- `name`, `version` and `publisher`.
- `url`: the primary source.
- `licence`: the exact licence or terms.
- `attribution`: the required credit.
- `permitted_use`: what this repository may do, including AI and database use.
- `licence_status`: `approved`, `pending` or `restricted`.
- `data_file`: the repository path to a bundled machine-readable vocabulary, when one exists.
- `checked_at`: the date the licence was reviewed.

A source that is not approved also records `licence_note` and the `follow_up_issue` that will resolve it. Sources that are pending or restricted may not be used in new work.

## Checks

`tests/test_provenance.py` enforces the register fields, unique keys, the taxonomy `standard_ref` sources and the taxonomy facet provenance. Taxon references use `UKSI taxonGroup_s: <value>`, with composite groups joined by ` + `, and every value must be in the UKSI taxon group allowlist. Habitat references start with a registered key. EUNIS references use `EUNIS: <level 1 codes> (<level 1 names>); Level 2: <level 2 codes>`, with multiple level 1 codes and level 2 codes separated by `, `, and multiple level 1 names separated by `; `. Current-state docs (`README.md`, `SPEC.md` and `GLOSSARY.md`) must name only registered sources.

Store research notes in `docs/research/` with the source URL and access date. Keep the register as the decision record; keep the research note as the evidence. ADRs and research notes may name rejected or historical sources; current-state docs and runtime data may not.

## Research access

If a primary source returns a 5xx error, use the most recent official archive capture, record its timestamp, and stop retrying.

## Review

Reviewers apply the blocking rule in `CODING_STANDARDS.md`. The test can prove that a decision was recorded. It cannot prove that the licence permits the use. That remains a human review.
