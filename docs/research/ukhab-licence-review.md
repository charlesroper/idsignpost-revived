# UKHab licence review

Accessed 7 December 2026. Primary source: UKHab Ltd, *UK Habitat Classification Free End User Licence* v2.1, dated 6 June 2025, distributed through `https://ukhab.org/register/`.

## Question

Can the UK Habitat Classification Materials be used in this repository's taxonomy database, classifier prompts and exported data?

## Finding

The free licence restricts the relevant use:

- Clause 7.3.4 restricts use of the Materials in combination with another database.
- Clause 7.3.5 restricts integrating all or part of the Materials into software.
- Clause 7.3.9 restricts copying, training, adapting or using the Materials within a machine-learning model, large language model or other AI system, and restricts using UKHab-derived outputs to train AI.

The repository stores a taxonomy in `taxonomy.json` and sends habitat labels, descriptions and standard references into an LLM prompt. That falls inside the restricted use.

This note is a research record, not legal advice. A bespoke licence from UKHab Ltd is the only route to retain UKHab under its terms.

## Decision

UKHab is registered as a restricted source in `docs/provenance/standards.json`. Issue #29 replaced it with EUNIS in the taxonomy and runtime data. The unpushed branch history was rewritten before publication.
