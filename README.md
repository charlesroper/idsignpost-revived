# Biodiversity ID Signpost

This repository is a fixed archive of the **Biodiversity ID Signpost**, a directory of more than 700 field identification resources for British and Irish wildlife originally published by the Field Studies Council (FSC). It is not a live directory.

The archive contains 736 Catalog Entries extracted from the rescued HTML files. Each Catalog Entry describes one identification resource. The archive adds no new identification resources. Maintainers may update link health, Wayback links (Internet Archive snapshots), Alternatives (confirmed replacement links) and Tags (controlled subject labels) by rerunning the pipeline. Those changes do not add entries.

**[Open the interactive resource directory](https://charlesroper.github.io/idsignpost-revived/)** (mobile-friendly search, format filters and saved URL state via GitHub Pages; no installation required).

The original signpost is now a static archive and is no longer updated. The main source pages are:

- [The Archived Signpost](https://www.fscbiodiversity.uk/idsignpost)
- [The archived FSC project site](https://www.fscbiodiversity.uk/)
- [The BioLinks project](https://www.fscbiodiversity.uk/projects/biolinks)

If you need to find an identification key, chart or guide for plants, insects, fungi or animals in Britain and Ireland, this project gives you a clean, working catalogue.

## Contents

- [Browse in Datasette locally](#browse-in-datasette-locally)
- [Why this project exists](#why-this-project-exists)
- [Data rescue and clean-up summary](#data-rescue-and-clean-up-summary)
- [What is inside the catalogue](#what-is-inside-the-catalogue)
- [Taxonomy and tagging](#taxonomy-and-tagging)
- [Model costs](#model-costs)
- [Catalogue formats](#catalogue-formats)
- [Explore interactively in your browser or locally](#explore-interactively-in-your-browser-or-locally)
- [How to find and use identification resources](#how-to-find-and-use-identification-resources)
- [How the update pipeline works](#how-the-update-pipeline-works)
- [How models are used](#how-models-are-used)
- [Installation and setup](#installation-and-setup)
- [Quick start](#quick-start)
- [Verifying a slice](#verifying-a-slice)
- [Inspecting Gemini costs](#inspecting-gemini-costs)
- [How verification decides](#how-verification-decides)
- [Two-tier cache](#two-tier-cache)
- [Development and testing](#development-and-testing)
- [Deployment](#deployment)
- [Licence and reuse](#licence-and-reuse)
- [Documentation](#documentation)

## Browse in Datasette locally

To browse in Datasette locally (prerequisite: [Python 3.12 or newer and `uv`](#prerequisites)):

1. Clone the repository:
   ```bash
   git clone https://github.com/charlesroper/idsignpost-revived.git
   ```
2. Enter the repository directory:
   ```bash
   cd idsignpost-revived
   ```
3. Start the local Datasette server:
   ```bash
   uv run idsignpost explore --open
   ```

The `explore` command updates `idsignpost.db` when it is stale and opens the catalogue in your browser.

## Why this project exists

Over many years, the Field Studies Council collected recommendations for identification resources. Contributors submitted Catalog Entries to the FSC project site at [fscbiodiversity.uk](https://www.fscbiodiversity.uk/). That site was separate from the FSC corporate website and hosted the signpost alongside other FSC projects.

The signpost originated during Tomorrow's Biodiversity (2013-17) and was later supported through [BioLinks](https://www.fscbiodiversity.uk/projects/biolinks) (2018-22), a project hosted by FSC and funded by the National Lottery Heritage Fund, FSC and the Esmée Fairbairn Foundation.

When the project site was [retired](https://www.fscbiodiversity.uk/idsignpost), it was converted from Drupal 7 into static pages. The pages remain available and are no longer updated. Many linked websites have also moved or vanished, a common problem known as link rot.

This project solves two problems:

1. **Preservation:** it recovers the surviving Catalog Entries from the archived HTML and formats them into clean, portable datasets.
2. **Link repair:** it tests the primary web link on each Catalog Entry, finds historical snapshots in the Internet Archive and searches for current, working replacements when original sites are gone.

## Data rescue and clean-up summary

### Before and after

The FSC project site's static index from the 23 July 2024 crawl lists 764 entries. The rescued `idsignpost/` directory contains 736 entry HTML files, excluding `about.html`. After duplicate captures are removed, those files represent 725 distinct Drupal entries: 11 files are duplicate captures, encoded differently, of the same Drupal nodes. Other same-title files are distinct entries. Another 39 publicly indexed entries are absent from the rescued directory. The local source is therefore neither complete nor deduplicated.

An early archive preserved those raw HTML files (`idsignpost/*.html`). Early helper scripts converted HTML to Markdown and JSON across lossy steps, which dropped verification metadata and misparsed structured fields.

Seven core defects degraded the original dataset before this clean-up:

- **Broken types:** Legacy JSON mixed key casings, stored booleans as strings and switched field types between single strings and lists.
- **Dirty text and URLs:** Double-escaped HTML entities, broken Flickr links and tracking query parameters survived inside titles, descriptions and web links.
- **Cache collisions:** 27 shared URLs collided in a flat cache, so discovery outputs for one guide overwrote another.
- **Blind redirects:** Any `200 OK` response counted as healthy (`ok`), even when deep links redirected to sign-in screens, error pages or site homepages.
- **Weak fallback links:** Rate-limited web scrapes proposed eBay auctions, used-book listings, SEO spam and dead signpost aliases.
- **Duplicate API calls:** Separate Catalog Entries with identical titles and broken URLs triggered duplicate discovery searches and model checks.
- **Passive archiving:** 79 live resources had no Wayback Machine snapshot at all.

The clean-slate Python package (`src/idsignpost/`) started from 736 unverified Catalog Entries extracted from the raw archive. It began with `0` live statuses, `0` Wayback snapshots and `0` Alternatives. After initial verification (`93` Alternatives) and two optimisation passes on 24 November 2026, the validated catalogue stands as follows:

| Metric | Pre-optimisation baseline | Validated catalogue (24 November 2026) |
|---|---|---|
| Total Catalog Entries | 736 | 736 |
| Live `web_link` (`ok`) | 386 | 369 (7 Google Sites login walls removed) |
| Dead `web_link` (`broken`) | 290 | 308 |
| Blocked / unverified (`blocked`) | 38 | 37 |
| Entries without a `web_link` | 22 | 22 |
| Confirmed Alternatives | 93 | 227 (+134 recovered) |
| Broken entries with explanatory notes | 289 | 308 (100% coverage) |
| Historical Wayback links | 667 (91%) | 680 (92% of total; 95% of linked) |

These Catalog Entries are not a complete copy of the FSC index. Recovery and deduplication of the missing entries are outside this archive's current scope.

Three domain-level **Publisher Pre-Resolver** rules rewrite known publisher migrations before any search. They drove most of the Alternative gain without paid **Grounded Search** calls (Gemini calls with live Google Search):

- **Summerfield Books (`summerfieldbooks.com`):** Rewrites legacy `/<slug>~<id>` links to `/product/<clean-slug>/` and recovered all 16 broken Catalog Entries.
- **Royal Entomological Society (`royensoc.co.uk`):** Queries cached WordPress media and product endpoints once per term and recovered all 70 broken Catalog Entries.
- **Mike's Insect Keys (`sites.google.com/site/mikesinsectkeys`):** Matches legacy paths against the migrated New Google Sites index and recovered 83 of 85 broken Catalog Entries.

### Exemplar Catalog Entries

Five Catalog Entries show the range of HTML repairs, deterministic checks, publisher rewrite rules and Grounded Search recoveries across the dataset:

1. **HTML anchor repair and metadata normalisation (`photo-gallery-sciomyzidae-snail-killing-or-marsh-flies`):**
   - **Before:** Raw HTML split the Flickr address outside the anchor tag (`<a href=".../63075200">...</a>@N07/collections/...`), escaped apostrophes as `&#039;` and stored free status and submitter date as raw page labels.
   - **After:** Extraction repaired the full `@N07` Flickr URL, converted fields into strict types (`is_free: true`, `available_as: ["Online"]`, ISO `submitted_at`), confirmed HTTP `200` (`ok`) and attached a 2021 Wayback link.
2. **Hidden sign-in wall caught and migrated (`key-identification-british-histeridae`):**
   - **Before:** Mike Hackston's Classic Google Sites URL redirected with HTTP `200` to `accounts.google.com/v3/signin/...`, so earlier checks wrongly marked the Catalog Entry as `ok`.
   - **After:** Deterministic authentication-wall detection flagged `broken` (`redirect_mismatch`). The **Publisher Pre-Resolver** matched the migrated New Google Sites guide at `sites.google.com/view/mikes-insect-keys/...` (`0.95` confidence), kept a 2020 Wayback link and used no Grounded Search calls.
3. **Relocated publisher pdf recovered (`res-handbook-vol-1-part-7-psocoptera`):**
   - **Before:** The Royal Entomological Society link to `/sites/default/files/Archive%204/Vol01_Part07.pdf` failed with HTTP `404` after a site migration.
   - **After:** The **Publisher Pre-Resolver** queried the cached WordPress media endpoint, confirmed `wp-content/uploads/2021/12/Vol01_Part07.pdf` (`0.95` confidence) and preserved a 2021 Wayback snapshot.
4. **Dedicated website homepage recovered via Grounded Search (`spiders-north-west-europe`):**
   - **Before:** The legacy host `ednieuw.home.xs4all.nl` failed (`404`), and earlier rules blocked root homepage Candidates (`/`), which are unverified replacement URLs.
   - **After:** Updated policy rules allowed root homepages on standalone guide websites, so **Grounded Search** on `gemini-3.1-flash-lite` confirmed the migrated site at `https://ednieuw.com/` (`0.95` confidence) alongside a 2026 Wayback snapshot.
5. **Out-of-print handbook resolved to specialist bookseller (`coleoptera-curculionidae-entiminae-broad-nosed-weevils`):**
   - **Before:** The original Field Studies Council shop page returned `404`, and the previous run stopped on `rejected: link returned 403`.
   - **After:** **Grounded Search** excluded general marketplaces (`amazon`, `ebay`, `abebooks`) and confirmed the exact Volume 5 Part 17a listing at `pemberleybooks.com` (`0.60` confidence), paired with a 2023 Wayback snapshot.

### Rescue and validation process

The rescue ran across six controlled stages on `main`:

1. **Direct extraction (`idsignpost extract`):** Parse `idsignpost/*.html` directly into strict Pydantic v2 `CatalogEntry` models (`idsignpost.json`), decode entities, fix split links and strip tracking parameters.
2. **Deterministic URL triage (`http_checker.py`):** Stream up to 16 KB per page via bounded HTTP GET checks and classify authentication-wall redirects as `broken` (`redirect_mismatch`).
3. **Deduplicated caching (`cache.py`):** Store HTTP and Wayback facts in the URL tier and key the entry tier by normalised title and URL.
4. **Publisher Pre-Resolver stage (`pre_resolver.py`):** Propose migrated URLs for Summerfield Books, the Royal Entomological Society and Mike's Insect Keys before discovery calls run.
5. **Grounded Search and confirmation (`gemini_finder.py`):** Run Google Search via `gemini-3.1-flash-lite` (JSON output disabled and `thinking_budget=0` so search triggers), extract Candidate URLs and verify destination text.
6. **Multi-format export (`idsignpost export`) and verification:** Render deterministic CSV, Parquet, Markdown and SQLite files, backed by the offline `pytest` + `respx` suite, `ruff` lint checks and `ty` type checks.

## What is inside the catalogue

The catalogue contains **736 Catalog Entries extracted from the rescued HTML files**. Each entry describes an identification resource and includes:

- **Title and author:** the name of the resource and who created it.
- **Description:** summary notes on what organisms the guide covers and how to use it.
- **Availability:** whether the resource is available as a physical book, a web page, a downloadable pdf or an app, and whether it is free.
- **Web link and status:** the original web link, along with its health status:
  - `ok`: the link works and responds directly.
  - `broken`: the link is confirmed dead (such as a 404 Not Found error).
  - `blocked`: unverified link. The server blocked automated checks, or the check failed with a **Transient Failure** such as a temporary network or server error. Human-facing exports (`idsignpost.csv`, `idsignpost.parquet` and `idsignpost.md`) relabel this state as `unverified`, while `idsignpost.json` keeps `blocked`.
- **Wayback link:** a direct link to a preserved copy in the Internet Archive's Wayback Machine. Currently, 680 entries (92% of the catalogue, or 95% of entries with a web link) include a working snapshot.
- **Alternative link and score:** for confirmed broken links, a working replacement found by searching publisher and museum archives, paired with a confidence score between 0.0 and 1.0.
- **Alternative note:** the reason the replacement was accepted or rejected. Accepted pages carry a confirmation sentence from the model, and failed searches record why each Candidate was dropped.
- **Taxon and habitat tags:** one to three **Taxon Group** tags and zero to two **Habitat** tags from the committed **Taxonomy**, stored in the `tags` field alongside the original `keywords`.

The status fields describe the primary `web_link` only. `additional_web_links` values are extracted and exported, but they are not verified.

## Taxonomy and tagging

The catalogue uses a curated two-facet **Taxonomy** of 39 tags (28 **Taxon Group** and 11 **Habitat**) so visitors and data users can browse by subject. The file `taxonomy.json` is the canonical vocabulary. It records the facet, label, description and standard reference for each tag.

The **Taxon Group** facet is aligned with the UK Species Inventory (UKSI) taxon groups. UKSI assigns each name to an informal group for filtering and reporting, such as `bird`, `moss`, `flowering plant` or `insect - moth`. The project consolidates these groups into public labels such as Birds, Moths and Bees. Labels are curated so they are easy to browse and are not a verbatim copy of the UKSI list.

The **Habitat** facet is aligned with the European Nature Information System (EUNIS) habitat classification published by the European Environment Agency. The vocabulary uses the terrestrial review 2021 and the marine review 2022, with inland surface waters from the 2012 classification amended in 2019. EUNIS is a hierarchy: level 1 identifies broad habitat types and level 2 defines finer classes. The project consolidates those categories into broad labels such as Woodland, Grassland and Freshwater. `standard_ref` records the UKSI or EUNIS categories that informed each tag. It does not provide an exact or complete mapping between the project's tags and those standards.

Cite UKSI as Raper, C. (2014). UK Species Inventory - Simplified Copy [Data set]. Natural History Museum. https://doi.org/10.5519/0070624. UKSI data is published under CC BY 4.0: the Simplified Copy page states CC BY without a version, and the Global Biodiversity Information Facility (GBIF) checklist release (https://doi.org/10.15468/rm6pm4) states CC BY 4.0 explicitly. Public taxon labels are adapted from UKSI taxon groups; changes were made. Cite EUNIS as European Environment Agency (EEA), EUNIS habitat classification, terrestrial review 2021 and marine review 2022, CC BY 4.0. https://www.eea.europa.eu/en/datahub/datahubitem-view/638330ea-90e6-4e41-81ea-e70f25ae7117. The repository includes short habitat names and level 1 and level 2 references to their source and does not reproduce EUNIS definitions.

Taxonomy generation and tag assignment are AI-assisted. A person reviews the generated taxonomy before it is committed. Tag assignments are a browse aid, not an ecological assessment or a substitute for a habitat survey. To regenerate a draft after a catalogue change:

```bash
# Draft a revised taxonomy for human review
uv run idsignpost taxonomy
# Classify entries, reusing unchanged tags from the canonical catalogue
uv run idsignpost extract
```

`extract` uses `.tag_cache.json` for calibrated per-tag probabilities. It preserves stored Tags when the fields used to classify an entry are unchanged. Pass `--refresh-tags` to force reclassification, `--skip-tags` to extract without Gemini or `--taxonomy PATH` to use another vocabulary.

## Model costs

The local ledger `.idsignpost_costs.json` records taxonomy generation, entry tagging, link verification and discovery. Amounts below are exact recorded USD at list rates. They are not a complete project budget.

### Taxonomy and tagging costs

| Date | Command | Work | Model | Calls | Input tokens | Output tokens | Thinking tokens | Searches | USD |
|---|---|---|---|---|---|---|---|---|---|
| 7 December 2026 | `taxonomy` | Superseded taxonomy draft | `gemini-4-hydrogen` | 1 | 64,510 | 2,923 | 9,318 | 0 | $0.188573 |
| 7 December 2026 | `extract` | Tagging smoke test | `gemini-decision-1` | 3 | 12,904 | 0 | 0 | 0 | $0.001290 |
| 7 December 2026 | `extract` | Tag 733 entries | `gemini-decision-1` | 733 | 3,121,344 | 0 | 0 | 0 | $0.312134 |
| 8 December 2026 | `taxonomy` | Current EUNIS taxonomy draft | `gemini-4-hydrogen` | 1 | 64,620 | 2,725 | 8,292 | 0 | $0.179558 |
| 8 December 2026 | `extract` | Re-tag all 736 entries | `gemini-decision-1` | 736 | 3,204,904 | 0 | 0 | 0 | $0.320490 |
| **7 December total** | **Superseded work** | **Taxonomy and tagging** | | **737** | **3,198,758** | **2,923** | **9,318** | **0** | **$0.501997** |
| **8 December total** | **Current work** | **Taxonomy and tagging** | | **737** | **3,269,524** | **2,725** | **8,292** | **0** | **$0.500048** |
| **Recorded total** | **All taxonomy and tagging** | | | **1,474** | **6,468,282** | **5,648** | **17,610** | **0** | **$1.002045** |

The 7 December taxonomy used a habitat standard that was replaced on 8 December after a licence review. Those rows account for spend; they are not current data. The current rows use EUNIS. No GBP conversion is given because these charges were recorded in USD.

### Link verification costs (24 November 2026)

Session tracking recorded every verification API call on 24 November 2026 across two fresh (`--refresh`) validation runs with `gemini-3.1-flash-lite`. The figures are retained here because the local ledger rolls over after 24 hours of inactivity:

| Run | Operation | API calls | Input tokens | Output tokens | Grounded searches | Nominal USD cost | Nominal GBP cost |
|---|---|---|---|---|---|---|---|
| Pass 1 (full 736 entries, pre-fix) | Redirect checks (`thinking_budget=0`) | 25 | 6,808 | 1,138 | 0 | $0.00341 | £0.00262 |
| Pass 1 (full 736 entries, pre-fix) | Candidate discovery (`thinking_budget=512`, JSON mode) | 82 | 51,224 | 54,266 | 0 | $0.09280 | £0.07120 |
| Pass 1 (full 736 entries, pre-fix) | Alternative confirmations (`thinking_budget=0`) | 223 | 60,139 | 9,831 | 0 | $0.02978 | £0.02285 |
| Pass 2 (`--only-broken`, search fix) | Redirect checks (`thinking_budget=0`) | 11 | 2,459 | 491 | 0 | $0.00135 | £0.00104 |
| Pass 2 (`--only-broken`, search fix) | Discovery (search + JSON extraction) | 149 | 67,436 | 53,700 | 141 | $2.07134 | £1.58913 |
| Pass 2 (`--only-broken`, search fix) | Alternative confirmations (`thinking_budget=0`) | 263 | 69,149 | 11,593 | 0 | $0.03468 | £0.02661 |
| **Verification total** | **All verification operations** | **753** | **257,215** | **131,019** | **141** | **$2.23335** | **£1.71343** |

GBP conversions use the 24 November 2026 mid-market exchange rate (`$1 USD = £0.7672`). These figures cover the two verification runs only. They exclude taxonomy generation and entry tagging, so this total is not a complete project spend total.

Three engineering choices kept verification spend near $2.23 USD (£1.71 GBP) at official list rates (`$0.25/1M` input, `$1.50/1M` output, `$14.00/1k` searches):

- **Deterministic login and pre-resolver gates:** Resolved 176 broken entries and sign-in walls locally without Grounded Search charges.
- **Disabled reasoning on checks:** Set `thinking_budget=0` on redirect checks, Candidate discoveries and confirmations. This cut thinking tokens on Pass 2 from 45,519 to two tokens.
- **Clean Grounded Search invocation:** Pass 1 revealed that `response_mime_type="application/json"` and non-zero `thinking_budget` suppressed `google_search` (`0` queries across 82 calls). Pass 2 restored live search grounding (`141` queries) while ungrounded confirmations cost less than $0.04 USD (£0.03 GBP) across 263 calls.

## Catalogue formats

The catalogue is generated from canonical Catalog Entries in `idsignpost.json` and exported to five formats:

| File | Best for | How to open |
|---|---|---|
| `idsignpost.db` | Interactive search, facets and SQL views | Open in Datasette (`idsignpost explore`), Datasette Lite, DB Browser for SQLite or `sqlite3` |
| `idsignpost.csv` | Spreadsheets, filtering and sorting | Open in Microsoft Excel, Google Sheets or Apple Numbers |
| `idsignpost.md` | Reading on screen or browsing on GitHub | Open in any text editor or view directly on GitHub |
| `idsignpost.json` | Programmatic use and web applications | Open in text editors or import into software scripts. The `tags` field holds the controlled vocabulary labels |
| `idsignpost.parquet` | Fast data analysis and database queries | Apache Parquet. Load into Python, R, DuckDB, Polars or Pandas |

## Explore interactively in your browser or locally

You can search all 736 identification resources, facet by format (`Online`, `PDF`, `Publication`, `App`), filter link health and run SQL queries:

- **[GitHub Pages resource directory (ID Resource Signpost *Revived*)](https://charlesroper.github.io/idsignpost-revived/):** lightweight static web app (`src/idsignpost/web/`) styled with GOV.UK Frontend and Web Content Accessibility Guidelines (WCAG) 2.2 AAA light and dark themes, reading `idsignpost.json` directly with URL query persistence across reloads and external link hops.
- **[Query with DuckDB Web Shell](https://shell.duckdb.org/#queries=v0,LOAD-httpfs~,CREATE-OR-REPLACE-VIEW-guides-AS-SELECT-title%2C-authors%2C-is_free%2C-available_as%2C-web_link_state%2C-COALESCE%28alternative_link%2C-web_link%29-AS-best_link%2C-wayback_link%2C-keywords-FROM-read_parquet%28%27https%3A%2F%2Fraw.githubusercontent.com%2Fcharlesroper%2Fidsignpost%20revived%2Fmain%2Fidsignpost.parquet%27%29~,FROM-guides-WHERE-web_link_state-%3D-%27ok%27-OR-alternative_link-IS-NOT-NULL-LIMIT-20~):** runs DuckDB in your browser through WebAssembly directly against `idsignpost.parquet` and lists live originals or confirmed Alternatives.
- **[Datasette Lite (desktop browsers)](https://lite.datasette.io/?url=https%3A%2F%2Fraw.githubusercontent.com%2Fcharlesroper%2Fidsignpost-revived%2Fmain%2Fidsignpost.db&metadata=https%3A%2F%2Fraw.githubusercontent.com%2Fcharlesroper%2Fidsignpost-revived%2Fmain%2Fdatasette.metadata.json):** runs WebAssembly SQLite and `datasette.metadata.json` in desktop browsers (mobile browsers may discard WebAssembly Python tabs and lose loaded databases when following external links).
- **Run Datasette locally:** if you cloned the repository and installed `uv`, run:

```bash
uv run idsignpost explore --open
```

`idsignpost explore` uses `datasette` on your `PATH` or falls back automatically to `uvx --from datasette datasette serve` without adding web server dependencies to `pyproject.toml`. Inside Datasette you can use full-text search on `entries`, facet by **Tag** on `entry_tags` or run the built-in views (`working_guides`, `broken_without_alternative`, `recovered_alternatives`) and canned queries (`search_working_guides`, `free_online_and_pdf_guides`, `link_health_summary`, `recovered_alternatives_by_domain`, `guides_by_tag`).

## How to find and use identification resources

#### Browse in a spreadsheet
1. Open `idsignpost.csv` in Excel or Google Sheets.
2. Turn on filters (**Data** → **Filter**).
3. Filter the `tags`, `keywords` or `title` column by the group you are studying (for example, "Spiders and harvestmen", "Lichens" or "Grasses, sedges and rushes").
4. Filter `is_free` to `True` to show only free resources.
5. Click the URL in the `web_link` column to open the resource.

#### Open archived copies
If a link in `web_link` does not open or fails:
1. Check the `wayback_link` column.
2. Click the link to open an archived snapshot from the Internet Archive.

#### Use suggested alternatives
If `web_link_state` shows `broken`:
1. Look at the `alternative_link` column.
2. Check the `alternative_probability` score (accepted links meet the `0.40` default minimum, and higher scores indicate stronger matches).
3. Click the URL in `alternative_link` to view the relocated guide or modern publisher listing.

## How the update pipeline works

The repository contains an automated package (`src/idsignpost`) that maintains the catalogue. You can run the entire pipeline or individual steps using `uv`.

```mermaid
flowchart LR
    HTML["1. idsignpost/*.html\n(Raw source files)"] --> EXTRACT["2. idsignpost extract\n(HTML parser + Tag classifier)"]
    TAX["taxonomy.json\n(Curated taxonomy)"] --> EXTRACT
    EXTRACT --> JSON[("idsignpost.json\n(Canonical catalogue)")]
    JSON --> VERIFY["3. idsignpost verify\n(HTTP, Gemini, Wayback)"]
    VERIFY --> JSON
    JSON --> EXPORT["4. idsignpost export\n(Renderers)"]
    EXPORT --> EXPORTS["idsignpost.csv, .parquet, .md, .db"]
```

1. **Curate the taxonomy (`uv run idsignpost taxonomy`):** drafts a two-facet vocabulary from seed terms and the current catalogue with the taxonomy model. Review the labels in `taxonomy.json` before committing it.
2. **Extract and classify Catalog Entries (`uv run idsignpost extract`):** reads the original HTML files in `idsignpost/`, strips website clutter, formats links and generates canonical `CatalogEntry` objects in `idsignpost.json`. It then assigns one to three **Taxon Group** tags and zero to two **Habitat** tags with the tagging model, reusing cached probabilities and unchanged tags.
3. **Verify links (`uv run idsignpost verify`):** tests link reachability, detects redirects, uses the verification model for suspicious pages and Grounded Search for working replacements. It queries the Internet Archive for historical snapshots and caches results in `.url_cache.json`.
4. **Export files (`uv run idsignpost export`):** renders `idsignpost.csv`, `idsignpost.parquet`, `idsignpost.md` and `idsignpost.db` directly from the verified catalogue.
5. **All-in-one run (`uv run idsignpost run`):** extracts and classifies the corpus, verifies selected entries and exports if verification finishes without aborting.
6. **Explore interactively (`uv run idsignpost explore`):** builds or refreshes `idsignpost.db` when stale and launches Datasette with `datasette.metadata.json`.

## How models are used

The pipeline uses three Gemini models for drafting and judgment. Deterministic checks handle HTTP reachability, authentication walls, Publisher Pre-Resolver rules and Wayback lookups without a model.

| Model | Used by | Job | Search grounding | Thinking |
|---|---|---|---|---|
| `gemini-4-hydrogen` | `taxonomy` | Drafts the two-facet Taxonomy from seed terms and the current catalogue. A person reviews the draft before committing it. | No | Medium |
| `gemini-decision-1` | `extract`, `run` | Assigns Tags through the Decisions API, one question per Taxonomy tag. Calibrated probabilities select one to three Taxon Group tags and zero to two Habitat tags. | No | Not applicable |
| `gemini-3.1-flash-lite` | `verify`, `run` | Judges suspicious redirects and pages that return `200 OK` but say the resource is missing. It discovers Candidate URLs and confirms Candidate destinations. | Discovery only | 0 |

`gemini-3.1-flash-lite` runs redirect checks and confirmations without search. Discovery is the only grounded call. JSON output and non-zero thinking are disabled there because `google_search` is suppressed when either is enabled.

The defaults can be changed with `--model`, `--verification-model`, `--discovery-model` and `--tag-model`. The `taxonomy` command uses `--model`. Every call is priced from `src/idsignpost/cost.py` and recorded in `.idsignpost_costs.json` when a command finishes.

## Installation and setup

### Prerequisites

1. **Python 3.12 or newer:**
   Check your version with `python3 --version`. If you do not have Python 3.12+, `uv` can download and manage it for you.

2. **uv (Python package manager):**
   This project uses `uv` to manage virtual environments, Python dependencies and command execution. If you do not have `uv` installed, install it with:

   ```bash
   # macOS and Linux
   curl -LsSf https://astral.sh/uv/install.sh | sh

   # macOS via Homebrew
   brew install uv

   # Windows via winget
   winget install --id=astral-sh.uv

   # Windows via Scoop
   scoop install uv

   # Windows via PowerShell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

   # Cross-platform via pip
   pip install uv
   ```

### Clone and install dependencies

Clone the repository and run `uv sync` to set up the local virtual environment:

```bash
git clone https://github.com/charlesroper/idsignpost-revived.git
cd idsignpost-revived
uv sync
```

`uv sync` creates a `.venv` directory, installs the exact locked dependencies from `uv.lock` and installs the `idsignpost` command-line tool in editable mode.

### API key configuration

The pipeline uses Google Gemini to draft the taxonomy (`gemini-4-hydrogen`), classify entries (`gemini-decision-1`) and verify links (`gemini-3.1-flash-lite` with Grounded Search).

- **Offline tasks:** `export` and `cost` work without an API key. The test suite also runs offline. `extract --skip-tags` is offline. `extract` can run without a key when every entry has an unchanged stored Tag or a tag-cache hit.
- **Online generation, classification and verification:** To run `taxonomy`, `extract` with uncached entries, `verify` or `run`, obtain an API key from [Google AI Studio](https://ai.google.dev/) and set `GEMINI_API_KEY` in a local `.env` file (recommended across shells) or in your current shell session.
- **Wayback Save Page Now (`--save-archive`):** When `--save-archive` is enabled, `verify` and `run` default to authenticated Internet Archive Save Page Now 2 (SPN2) captures using `IA_ACCESS_KEY` and `IA_SECRET_KEY` from [archive.org/account/s3.php](https://archive.org/account/s3.php). Pass `--no-ia-keys` to fall back explicitly to unauthenticated `GET` captures when those keys are absent.

```dotenv
# .env (cross-platform, loaded automatically outside pytest)
GEMINI_API_KEY="your-api-key-here"
IA_ACCESS_KEY="your-ia-access-key"
IA_SECRET_KEY="your-ia-secret-key"
```

```bash
# Bash / Zsh (Ubuntu, macOS, Linux)
export GEMINI_API_KEY="your-api-key-here"
```

```fish
# Fish (Arch, Linux)
set -gx GEMINI_API_KEY "your-api-key-here"
```

```powershell
# PowerShell (Windows)
$env:GEMINI_API_KEY = "your-api-key-here"
```

On startup (outside `pytest`), `idsignpost` reads `.env` from the working directory automatically. The loader ignores blank lines and `#` comments, strips optional `export ` prefixes and leaves existing environment variables unchanged. It also parses single-quoted or double-quoted values and strips inline `#` comments from unquoted values.

## Quick start

Run the commands through `uv run`:

```bash
# Draft taxonomy.json from seed terms and the current catalogue
uv run idsignpost taxonomy
# Parse legacy HTML into idsignpost.json and classify entries
uv run idsignpost extract
# Extract without Gemini, for example on a machine without a key
uv run idsignpost extract --skip-tags

# Check links, look up snapshots and find replacements
uv run idsignpost verify

# Render idsignpost.csv, idsignpost.parquet, idsignpost.md and idsignpost.db
uv run idsignpost export

# Run extraction, tagging, verification and export in one pass
uv run idsignpost run

# Open the interactive Datasette catalogue in a browser
uv run idsignpost explore --open
```

`extract --limit 5` prints a sample to stdout instead of writing the catalogue. Use `--output` to write a file explicitly.

`run` extracts the whole corpus, verifies the selected entries and exports only if verification finishes without aborting.

## Verifying a slice

Verification queries external servers and search endpoints, so verifying all 736 Catalog Entries takes time. Select a smaller set with one of these options:

```bash
# A reproducible cross-section of 40 entries, balanced across link states
uv run idsignpost verify --sample 40

# The first 25 entries in catalogue order
uv run idsignpost verify --limit 25

# Only entries already marked broken
uv run idsignpost verify --only-broken
```

`--only-broken` applies before `--sample` or `--limit`. The two selectors cannot be combined. `verify` always loads and writes the full catalogue; only the selected entries are rechecked.

`verify` checks the primary `web_link` only. It does not check `additional_web_links`.

Additional options:

- `--refresh`: ignores the cache and rechecks the selected entries.
- `--save-archive`: asks the Wayback Machine to capture live pages that lack a snapshot (using two workers, a 60-second timeout and authenticated SPN2 via `IA_ACCESS_KEY` and `IA_SECRET_KEY` by default).
- `--no-ia-keys`: allows unauthenticated Wayback Save Page Now `GET` requests when `IA_ACCESS_KEY` and `IA_SECRET_KEY` are not set.
- `--min-prob 0.40`: sets the minimum probability threshold for discovered Candidate URLs (default: `0.40`, range `0.0` to `1.0`).
- `--model`, `--verification-model` and `--discovery-model`: set the default Gemini model (`gemini-3.1-flash-lite`) or assign separate models to verification checks and Grounded Search discovery.
- `--max-searches`: caps Google Search grounding queries across a run to limit search charges.
- `--cost-file`: sets the local session cost ledger path (default: `.idsignpost_costs.json`).
- `--concurrency`, `--wayback-concurrency` and `--gemini-concurrency`: tune HTTP, Wayback and Gemini worker limits.

## Inspecting Gemini costs

`taxonomy`, `extract`, `verify` and `run` log token counts and Grounded Search queries to `.idsignpost_costs.json`. The file is gitignored and rolls over after 24 hours of inactivity. Each command prints an itemised cost breakdown when a run finishes.

Inspect or clear the local session ledger with `idsignpost cost`:

```bash
# Show an aligned table of runs and the session total
uv run idsignpost cost

# Output session history as JSON
uv run idsignpost cost --json

# Clear the current session and start fresh
uv run idsignpost cost --reset

# Inspect or reset a custom ledger path
uv run idsignpost cost --cost-file path/to/costs.json
```

## How verification decides

Each entry with a primary `web_link` passes through five stages. `additional_web_links` are not verified.

1. **HTTP status check:** An HTTP GET classifies the link as `ok`, `broken` or `blocked`. `blocked` means unverified, exported as `unverified` in CSV, Parquet and Markdown. The server refused the request, or the check failed with a Transient Failure.
2. **Redirect and soft 404 inspection:** A soft 404 page returns `200 OK` but says the resource is missing. A suspicious redirect can change host, collapse to the site root, show a soft 404 page or hit a login wall. A non-redirecting `200 OK` page with a soft 404 title or heading is also suspicious. Gemini evaluates both cases. A confirmed match stays `ok`. A mismatch becomes `broken` with `web_link_status = "redirect_mismatch"`.
3. **Alternative discovery:** For broken links, the pipeline tries the **Publisher Pre-Resolver** first (`summerfieldbooks.com`, `royensoc.co.uk` and `sites.google.com/site/mikesinsectkeys`). It then queries Gemini with Grounded Search for up to three ranked Candidate URLs. The verifier rejects Candidates on blocked hosts (such as general retail marketplaces), image extensions, multi-resource site homepages, the broken URL and private IP addresses. It applies those checks before and after redirects. It checks live reachability and asks Gemini to confirm the destination page.
4. **Wayback preservation:** The pipeline queries the Wayback Machine for a snapshot. If a broken link has no historical snapshot, the pipeline checks the confirmed replacement link. It captures that link via Save Page Now when `--save-archive` is active.
5. **State cleanup:** When the final link state is not `broken`, any obsolete alternative fields are cleared.

Transient Failures never overwrite good results. A network timeout, server error (`429` or `5xx`) or model timeout preserves the previous state for retry on the next run. The failure is omitted from the cache. Pressing `Ctrl+C` during a run flushes `.url_cache.json` and exits with status `130`.

## Two-tier cache

`.url_cache.json` stores verification results across two tiers:

- **URL tier:** Caches network facts about a target URL, including HTTP status, redirect destinations, page titles and Wayback snapshot URLs. When multiple Catalog Entries share a URL, the network check runs only once per session.
- **Entry tier:** Caches evaluation verdicts, model reasoning and Alternatives keyed by normalised title and URL, so duplicate Catalog Entries share judgments without repeating discovery.

Cached records expire after 30 days by default (configurable with `--cache-ttl-days`). If the cache schema version changes, outdated caches are automatically invalidated.

## Development and testing

Run the repository quality gate checks:

```bash
uv run ruff check --fix .
uv run ruff format .
uv run ty check
uv run pytest
```

Tests run offline by default and mock network calls with `respx`. Web tests also need Node.js 22:

```bash
npm --prefix src/idsignpost/web ci
uv run pytest
uv run pytest -m browser
```

The `browser` layout test is excluded from the default `pytest` run and skips when Chromium is unavailable. CI runs Node.js 22 and the offline suite. To run the optional live smoke test against external endpoints:

```bash
uv run pytest -m live
```

## Deployment

[`.github/workflows/pages.yml`](.github/workflows/pages.yml) deploys **ID Resource Signpost *Revived*** to [GitHub Pages](https://charlesroper.github.io/idsignpost-revived/) from `main`.

GitHub Actions deploys GitHub Pages automatically on every push to `main`.

To re-run the deployment manually:

- Run the workflow with the GitHub CLI:
  ```bash
  gh workflow run pages.yml --ref main
  ```
- Trigger **Deploy static guide explorer to GitHub Pages** on `main` from the GitHub **Actions** tab.

## Licence and reuse

The software in this repository is released under the MIT License. The catalogue descriptions and linked content retain their original copyrights and licences. See [`LICENSE`](LICENSE) for the software licence and the data notice. The catalogue data is provided for archival and reference purposes.

## Documentation

- [`SPEC.md`](SPEC.md): Full technical specification covering pipeline architecture, Pydantic schemas and caching rules.
- [`NARRATIVE.md`](NARRATIVE.md): Engineering journal documenting design choices, milestones and implementation history.
- [`GLOSSARY.md`](GLOSSARY.md): Canonical domain vocabulary for the catalogue, Taxonomy, Tags and verification.
- [`plans/`](plans/README.md): Archive of staged execution blueprints and milestone plans.
