# Licence-driven taxonomy sources: UKSI and EUNIS

The taxonomy uses the UK Species Inventory's taxon groups for **Taxon Group** and the EUNIS habitat classification for **Habitat**, instead of NBN Atlas's 14 `speciesGroup` labels and UKHab. NBN's `speciesGroup` has no explicit open licence, UKHab's free licence restricts database, software and AI use, and the JNCC Marine Habitat Classification microsite has no clear OGL grant. UKSI is CC BY 4.0 and the EUNIS tabular datasets are CC BY 4.0 with the European Environment Agency as copyright holder, so both permit storage, software use, LLM prompting and derived outputs with attribution.

## Decision

EUNIS is approved for the habitat facet under CC BY 4.0 with EEA attribution. The EUNIS 2021/2022 revision is mapped to the 11 current habitat labels in [`docs/research/nbn-jncc-eunis-licence-review.md`](../research/nbn-jncc-eunis-licence-review.md).

UKHab is approved for no use in this repository under its free licence. Clauses 7.3.4, 7.3.5 and 7.3.9 of the UKHab Ltd Free End User Licence v2.1 restrict database, software and AI use. A bespoke licence from UKHab Ltd is the only route to retain UKHab under its terms.

The UKHab-derived taxonomy was committed on an unpushed branch. The feature history was rebuilt from `origin/main` before publication, and the `backup/pre-eunis` tag is kept until the clean history is verified. No UKHab-derived taxonomy remains in published history.

## Considered Options

- **NBN Atlas `speciesGroup`**: rejected because no explicit open licence was found, and the NBN Terms of Use assert database and IPR in the content.
- **UKHab**: rejected because the free licence restricts database, software and AI use; issue #29 replaces it.
- **JNCC Marine Habitat Classification**: rejected as a separate source once EUNIS marine classes cover the Marine label; the microsite has no OGL notice, although a JNCC Resource Hub document does.

## Consequences

- Taxon `standard_ref` values cite UKSI `taxonGroup_s` values only. Public labels remain curated, and the README records that they were adapted.
- The NBN entry is removed from `docs/provenance/standards.json`.
- Habitat provenance and seed terms were replaced under issue #29, and the committed taxonomy was regenerated. The JNCC question is closed as superseded.
- EUNIS attribution names the EEA and links to CC BY 4.0. The Datahub `Organisation: WEnR` entry is recorded as a point to confirm, not a blocker.
- The habitat replacement and history rewrite are recorded in [ADR-0003](0003-eunis-habitat-replacement.md).
