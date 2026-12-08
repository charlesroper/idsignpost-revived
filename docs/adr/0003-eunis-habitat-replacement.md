# Replace UKHab with EUNIS for the habitat facet

Date: 2026-12-08
Status: Accepted
Issue: #29

## Context

The **Taxonomy** originally used UKHab Version 2.0 for its **Habitat** facet. The UKHab Ltd Free End User Licence v2.1 restricts database, software and AI use under clauses 7.3.4, 7.3.5 and 7.3.9. `taxonomy.json` is a database, and the classifier sends habitat labels, descriptions and references into an LLM prompt, so the free licence does not permit the existing use.

The UKHab-derived taxonomy was committed on an unpushed branch. It could not remain in the catalogue or in published history.

## Decision

Replace the habitat facet with the EUNIS habitat classification published by the European Environment Agency. Use the terrestrial review 2021 and marine review 2022, with inland surface waters from the 2012 classification amended in 2019. Use only level 1 and level 2 code and name references, plus curated public labels and descriptions. Do not copy EUNIS definitions or its crosswalk columns.

EUNIS is published under CC BY 4.0 with the EEA as copyright holder. Record the required attribution and the source URLs in `docs/provenance/standards.json` and `README.md`.

Re-tag all 736 catalogue entries, regenerate every export and rebuild the unpushed feature history from `origin/main`. Keep the pre-rewrite history in the local `backup/pre-eunis` tag until the clean history is verified. Do not push or force-push without a separate instruction.

## Considered Options

- **Retain UKHab under a bespoke licence:** Requires a negotiated licence from UKHab Ltd and cannot be assumed for the free end-user terms.
- **Use the JNCC Marine Habitat Classification for marine labels:** The microsite has no clear OGL grant, and EUNIS marine classes already cover the Marine label.
- **Keep the habitat facet but drop all references:** Removes the licence risk, but loses the provenance and browsing value the facet provides.

## Consequences

- `taxonomy.json` and the catalogue cite EUNIS only; no UKHab-derived labels, codes or descriptions remain in runtime data.
- The classifier prompt names EUNIS and the EUNIS reference format.
- A guard test fails if UKHab appears in current documentation or runtime data. Historical records, the ADRs, the research notes and archived plans may name the rejected standard.
- The published history is smaller and rebuilt from `origin/main`, with `backup/pre-eunis` retained locally until verification.
- See [ADR-0002](0002-licence-driven-taxonomy-sources.md) for the licence-driven source decision and the EUNIS evidence note.
