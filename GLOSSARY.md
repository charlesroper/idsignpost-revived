# Biodiversity ID Signpost

Preserves the Field Studies Council catalogue of British and Irish wildlife identification resources and maintains its link metadata and **Tags** by extracting legacy HTML records, verifying link health, recovering archived snapshots and working replacement links, and exporting portable datasets. The archive adds no new **Catalog Entries**.

## Language

**Biodiversity ID Signpost**:
The fixed archive of the Field Studies Council catalogue of British and Irish wildlife identification resources and its exported datasets. Link metadata and **Tags** may be maintained; no new **Catalog Entries** are added.
_Avoid_: ID Signpost Revived (for the catalogue itself)

**ID Resource Signpost *Revived***:
The public web directory interface used to search, filter and browse the **Biodiversity ID Signpost** catalogue.
_Avoid_: Biodiversity ID Signpost (for the web directory UI)

**Archived Signpost**:
The original Field Studies Council ID Signpost at `fscbiodiversity.uk/idsignpost`, now a static Drupal 7 archive that is no longer updated. It is the source of the rescued HTML and is distinct from the **Biodiversity ID Signpost** dataset.
_Avoid_: Live signpost, current signpost, FSC website

**FSC project site**:
The website at `fscbiodiversity.uk` where contributors submitted signpost records, hosted by the Field Studies Council. It is not a separate FSC corporate website.
_Avoid_: FSC corporate site, main FSC website

**BioLinks**:
A Field Studies Council project (2018-2022) funded by the National Lottery Heritage Fund, FSC and the Esmée Fairbairn Foundation, which supported the signpost after Tomorrow's Biodiversity.
_Avoid_: Lottery website, FSC programme

**Catalog Entry**:
A single biodiversity identification resource recovered from the archived signpost, carrying descriptive metadata, an optional primary web link, **Tags** and verification state.
_Avoid_: Record, item, resource row, post

**Taxonomy**:
The curated, limited controlled vocabulary of **Taxon Group** and **Habitat** labels used to classify **Catalog Entries**.
_Avoid_: Tag list, schema, categories

**Tag**:
A controlled **Taxonomy** label assigned to a **Catalog Entry** during extraction, distinct from raw legacy keywords.
_Avoid_: Keyword, category, label

**Taxon Group**:
A pragmatic wildlife or organism grouping in the **Taxonomy**, aligned with the UK Species Inventory's taxon groups.
_Avoid_: Taxon, clade, biological rank

**Habitat**:
An ecosystem or environmental realm in the **Taxonomy** (aligned with EUNIS habitat types and coastal or marine divisions).
_Avoid_: Biome, environment, location

**Candidate**:
An unverified replacement URL (paired with a probability score and reasoning) proposed by discovery or carried over from a prior state, awaiting policy, liveness and confirmation checks.
_Avoid_: Unconfirmed alternative, raw suggestion

**Alternative**:
A replacement URL for a broken **Catalog Entry** that has passed policy and liveness checks (and confirmation, unless confirmation failed transiently).
_Avoid_: Replacement link, fallback URL, candidate

**Alternative Reason**:
A plain-English explanation shown to visitors alongside an **Alternative**, describing what the replacement page offers and how it relates to the broken original link.
_Avoid_: Alternative note, confirmation note, pre-resolved note

**Alternative Note**:
An internal verification outcome summary recording whether a **Candidate** or search was confirmed, rejected, ignored, or pruned during verification.
_Avoid_: Alternative reason, visitor explanation

**URL Tier**:
The shared cache tier keyed by normalized URL that stores network facts (HTTP status, link state, redirect target, page metadata, and Wayback snapshot) across all Catalog Entries referencing that URL.
_Avoid_: Link cache, HTTP cache

**Entry Tier**:
The cache tier keyed by normalized resource title and normalized URL that stores model judgments (redirect match verdict, **Alternative**, **Alternative Reason**, and **Alternative Note**) across **Catalog Entries** sharing that title and URL.
_Avoid_: Verdict cache, record cache

**Transient Failure**:
A temporary network, server (`429` or `5xx`), or model error that is excluded from the cache and never overwrites a previously verified state on a Catalog Entry.
_Avoid_: Soft error, temporary error

**Grounded Search**:
A Gemini discovery call that runs live Google Search queries to find Candidate URLs, counted against `--max-searches` and tracked per query in session costs.
_Avoid_: Web search tool, grounded query

**Publisher Pre-Resolver**:
A deterministic discovery rule or publisher index lookup that proposes Candidate URLs for known migrated domains before falling back to Grounded Search.
_Avoid_: Scraper, URL rewriter, sitemap crawler
