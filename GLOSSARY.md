# Biodiversity ID Signpost

Preserves the Field Studies Council catalogue of British and Irish wildlife identification resources and maintains its link metadata and **Tags** by extracting legacy HTML pages, verifying link health, recovering archived snapshots and working replacement links and exporting portable datasets. The archive adds no new **Catalog Entries**.

## Language

**Biodiversity ID Signpost**:
The fixed archive of the Field Studies Council catalogue of British and Irish wildlife identification resources and its exported datasets. Link metadata and **Tags** may be maintained; no new **Catalog Entries** are added.
_Avoid_: ID Signpost Revived (for the catalogue itself)

**ID Resource Signpost *Revived***:
The public web directory interface used to search, filter and browse the **Biodiversity ID Signpost** catalogue.
_Avoid_: Biodiversity ID Signpost (for the web directory UI)

**Archived Signpost**:
The original Field Studies Council ID Signpost at `fscbiodiversity.uk/idsignpost`, now a static HTML archive that is no longer updated. It is the source of the rescued HTML and is distinct from the **Biodiversity ID Signpost** dataset.
_Avoid_: Live signpost, current signpost, FSC website

**FSC project site**:
The website at `fscbiodiversity.uk`, hosted by the Field Studies Council, where contributors submitted Catalog Entries. It is separate from the FSC corporate website.
_Avoid_: FSC corporate site, main FSC website

**BioLinks**:
A Field Studies Council project (2018-22) that supported the signpost after Tomorrow's Biodiversity. It was funded by the National Lottery Heritage Fund, FSC and the Esmée Fairbairn Foundation.
_Avoid_: Lottery website, FSC programme

**Catalog Entry**:
A single wildlife identification resource recovered from the archived signpost, carrying descriptive metadata, an optional primary web link, **Tags** and verification state.
_Avoid_: Record, item, resource row, post

**Duplicate Capture**:
A second mirrored HTML file for the same Drupal node, created when the crawler fetched the same page under a different URL encoding. It is not a separate **Catalog Entry**, and extraction removes it.
_Avoid_: Duplicate record, duplicate file, duplicate entry

**Duplicate Submission**:
Two or more **Catalog Entries** submitted separately to the FSC project site with the same title and link but different Drupal nodes. They remain distinct because their source records and metadata can differ.
_Avoid_: Duplicate entry, duplicate record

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
A replacement URL for a broken or generic-landing **Catalog Entry** that hosts the specific resource and has passed policy and liveness checks (and confirmation, unless confirmation failed transiently).
_Avoid_: Replacement link, fallback URL, candidate

**Alternative Reason**:
A plain-English explanation shown to visitors alongside an **Alternative**, describing what the replacement page offers and how it relates to the broken original link.
_Avoid_: Alternative note, confirmation note, pre-resolved note

**Alternative Note**:
An internal verification outcome summary recording whether a **Candidate** or search was confirmed, rejected, ignored or pruned during verification.
_Avoid_: Alternative reason, visitor explanation

**URL Tier**:
The shared cache tier keyed by normalised URL that stores network facts (HTTP status, link state, redirect target, page metadata and Wayback snapshot) across all Catalog Entries referencing that URL.
_Avoid_: Link cache, HTTP cache

**Entry Tier**:
The cache tier keyed by normalised resource title and normalised URL that stores model judgments (redirect match verdict, **Alternative**, **Alternative Reason** and **Alternative Note**) across **Catalog Entries** sharing that title and URL.
_Avoid_: Verdict cache, record cache

**Transient Failure**:
A temporary network, server (`429` or `5xx`) or model error that is excluded from the cache and never overwrites a previously verified state on a Catalog Entry.
_Avoid_: Soft error, temporary error

**Grounded Search**:
A Gemini discovery call that runs live Google Search queries to find Candidate URLs, counted against `--max-searches` and tracked per query in session costs.
_Avoid_: Web search tool, grounded query

**Publisher Pre-Resolver**:
A deterministic discovery rule or publisher index lookup that proposes Candidate URLs for known migrated or generic-homepage domains before falling back to Grounded Search.
_Avoid_: Scraper, URL rewriter, sitemap crawler

### Availability Status

**Availability Status**:
The visitor-facing link availability state derived for a **Catalog Entry** in **ID Resource Signpost *Revived*** (**Live**, **Alternative**, **Internet Archive**, **Unverified**, **Broken** or **No link**).
_Avoid_: Link health state, verification state

**Live**:
A **Catalog Entry** whose original web link reached the specific resource itself at the last check (not merely a generic organisation homepage or hub).
_Avoid_: Working, ok

**Internet Archive**:
A **Catalog Entry** whose original web link failed with no **Alternative**, leaving an Internet Archive snapshot as its only available copy.
_Avoid_: Wayback only, snapshot only, Internet Archive only

**Unverified**:
A **Catalog Entry** whose original web link blocked automated checks or timed out, leaving live availability unconfirmed (even when an Internet Archive snapshot also exists).
_Avoid_: Blocked

**Broken**:
A **Catalog Entry** whose original web link failed (including links that land only on a generic homepage or hub without offering the resource), with no **Alternative** and no Internet Archive snapshot.
_Avoid_: Dead, unrecovered (when a snapshot exists)

**No link**:
A **Catalog Entry** with no original web link.
_Avoid_: Unlinked
