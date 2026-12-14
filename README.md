![Banner reading ID Resource Signpost Revived, with a magnifying glass over a notebook sketch of a stag beetle and illustrations of white campion, a barn owl feather and turkey tail fungus](https://charlesroper.github.io/idsignpost-revived/idsignpost-revived.jpg)

# ID Resource Signpost Revived

Find field identification keys, charts and guides for British and Irish wildlife in this fixed archive of the Field Studies Council (FSC) **Biodiversity ID Signpost**.

**[Open ID Resource Signpost *Revived*](https://charlesroper.github.io/idsignpost-revived/)** to search and filter all 725 Catalog Entries in your browser on desktop or mobile, with no installation required.

This repository preserves 725 Catalog Entries extracted from the rescued HTML pages of the [Archived Signpost](https://www.fscbiodiversity.uk/idsignpost). The archive adds no new Catalog Entries. Maintainers may rerun the pipeline to update link health, Internet Archive snapshots, confirmed **Alternatives** and **Tags**.

## Explore the catalogue

Use the catalogue online in a browser or download a portable dataset directly from this repository.

### Browser tools

- **[ID Resource Signpost *Revived* (GitHub Pages)](https://charlesroper.github.io/idsignpost-revived/):** Lightweight static web directory (`src/idsignpost/web/`) styled with GOV.UK Frontend and WCAG 2.2 AAA light and dark themes. It reads `idsignpost.json` directly and preserves search and filter state in the URL across reloads.
<!-- `idsignpost%20revived` in the DuckDB Web Shell query is intentional for extraswaps URL encoding. -->
- **[DuckDB Web Shell](https://shell.duckdb.org/#queries=v0,CREATE-OR-REPLACE-VIEW-guides-AS-SELECT-*%2C-COALESCE%28alternative_link%2C-web_link%29-AS-best_link-FROM-read_parquet%28%27https%3A%2F%2Fraw.githubusercontent.com%2Fcharlesroper%2Fidsignpost%20revived%2Fmain%2Fidsignpost.parquet%27%29~,SELECT-title%2C-authors%2C-web_link_state%2C-best_link%2C-wayback_link-FROM-guides-WHERE-web_link_state-%3D-%27ok%27-OR-alternative_link-IS-NOT-NULL-LIMIT-20~):** Queries `idsignpost.parquet` directly in your browser through WebAssembly. For example, paste this query into the shell to list all 42 lost Catalog Entries (broken links with no confirmed **Alternative** and no Internet Archive snapshot):

  ```sql
  SELECT title, authors, web_link, web_link_status
  FROM guides
  WHERE web_link_state = 'broken'
    AND alternative_link IS NULL
    AND wayback_link IS NULL
  ORDER BY title;
  ```

  Or install DuckDB locally and run `duckdb -ui` to query `idsignpost.parquet` in a UI notebook; see the [local DuckDB UI guide](docs/duckdb.md).

- **[Datasette Lite (desktop browsers)](https://lite.datasette.io/?url=https%3A%2F%2Fraw.githubusercontent.com%2Fcharlesroper%2Fidsignpost-revived%2Fmain%2Fidsignpost.db&metadata=https%3A%2F%2Fraw.githubusercontent.com%2Fcharlesroper%2Fidsignpost-revived%2Fmain%2Fdatasette.metadata.json):** Runs SQLite and `datasette.metadata.json` in WebAssembly for SQL queries and faceting. Mobile browsers may discard WebAssembly tabs when you follow external links.

- **Local Datasette:** After [installing the repository](#install-and-configure), run `uv run idsignpost explore --open` to search `entries`, facet by **Tag** on `entry_tags` and run built-in views and canned queries.

### Catalogue formats

The pipeline exports the canonical `idsignpost.json` store to five formats:

| File | Best for | How to open |
|---|---|---|
| `idsignpost.db` | Interactive search, facets and SQL views | Datasette (`idsignpost explore`), Datasette Lite, DB Browser for SQLite or `sqlite3` |
| `idsignpost.csv` | Spreadsheets, filtering and sorting | Microsoft Excel, Google Sheets or Apple Numbers |
| `idsignpost.md` | Reading on screen or browsing on GitHub | Any text editor or directly on GitHub |
| `idsignpost.json` | Programmatic use and web applications | Any text editor or script; holds canonical `CatalogEntry` objects and `tags` |
| `idsignpost.parquet` | Fast data analysis and database queries | Python, R, DuckDB, Polars or Pandas |

## Find and use identification resources

### Browse in a spreadsheet

1. Open `idsignpost.csv` in Excel, Google Sheets or Apple Numbers.
2. Enable column filters (**Data**, then **Filter**).
3. Filter `tags`, `keywords` or `title` by your organism group (eg "Lichens" or "Spiders and harvestmen").
4. To show free resources only, filter `is_free` to `True`.
5. Open the URL in `web_link`.

### Open an Internet Archive snapshot

If a URL in `web_link` fails:

1. Check the `wayback_link` column.
2. Open that URL to view the archived snapshot in the Internet Archive.

### Open a confirmed Alternative

If `web_link_state` is `broken`:

1. Check the `alternative_link` column.
2. Review `alternative_reasoning` and `alternative_probability` (default minimum is `0.40`; higher scores indicate stronger matches).
3. Open the URL in `alternative_link` to view the confirmed **Alternative**.

## What is inside the catalogue

Each of the **725 Catalog Entries** extracted from the rescued HTML files includes:

- **Title and author:** The resource name and creator.
- **Description:** Notes on the organisms covered and how to use the guide.
- **Availability:** Format (`Online`, `PDF`, `Publication` or `App`) and whether the resource is free.
- **Availability Status and link fields:** The original `web_link` and its verified state. **ID Resource Signpost *Revived*** derives six visitor-facing **Availability Status** labels from the raw schema fields:

| Availability Status | Meaning | Raw `idsignpost.json` (`web_link_state`) | CSV / Parquet / Markdown |
|---|---|---|---|
| **Live** | Original web link reached the specific resource at the last check | `ok` | `ok` |
| **Alternative** | Original web link failed; a confirmed **Alternative** is available | `broken` (with `alternative_link`) | `broken` (with `alternative_link`) |
| **Internet Archive** | Original web link failed with no **Alternative**; an Internet Archive snapshot is available | `broken` (with `wayback_link`) | `broken` (with `wayback_link`) |
| **Unverified** | Server refused automated checks or timed out with a **Transient Failure** | `blocked` | `unverified` |
| **Broken** | Original web link failed with no **Alternative** and no Internet Archive snapshot | `broken` (neither fallback present) | `broken` |
| **No link** | Catalog Entry has no original web link | `null` | empty |

- **Wayback link:** A direct link to an Internet Archive snapshot (coverage is summarised in the catalogue health table below).
- **Alternative and score:** For failed links, a confirmed **Alternative** URL paired with a confidence score from `0.0` to `1.0`.
- **Alternative Reason (`alternative_reasoning`):** A plain-English explanation shown to visitors describing what the **Alternative** page offers.
- **Alternative Note (`alternative_note`):** An internal verification outcome recording whether a **Candidate** or search was confirmed, rejected, ignored or pruned.
- **Taxon Group and Habitat Tags:** One to three **Taxon Group** tags and zero to two **Habitat** tags from the committed **Taxonomy**, stored in `tags` alongside legacy `keywords`.

Link verification covers the primary `web_link` only. Values in `additional_web_links` are extracted and exported without verification.

## Why this project exists

Contributors submitted Catalog Entries to the [FSC project site](https://www.fscbiodiversity.uk/) during Tomorrow's Biodiversity (2013-17) and [BioLinks](https://www.fscbiodiversity.uk/projects/biolinks) (2018-22), projects hosted by FSC and funded by the National Lottery Heritage Fund, FSC and the Esmée Fairbairn Foundation.

When the [Archived Signpost](https://www.fscbiodiversity.uk/idsignpost) was retired, it was converted from Drupal 7 into static pages that are no longer updated. Many of the linked resources have since moved or disappeared through link rot.

This project solves two problems:

1. **Preservation:** Recovers surviving Catalog Entries from the rescued HTML into clean, portable datasets.
2. **Link repair:** Checks every primary web link, locates Internet Archive snapshots and finds confirmed **Alternatives** when original pages fail.

### Source scope and catalogue health

The FSC static index from the 23 July 2024 crawl lists 764 entries. The rescued `idsignpost/` directory holds 736 entry HTML files (excluding `about.html`), covering 725 distinct Drupal nodes. Extraction removes the 11 differently encoded duplicate captures of the same node, so the canonical catalogue holds 725 Catalog Entries. Another 39 indexed entries are absent from the rescued directory; recovering them is outside this archive's current scope.

After clean-slate extraction, two November 2026 validation passes, a 9 December 2026 generic landing page verification pass and the 11 December 2026 duplicate-capture cleanup, the catalogue stands as follows:

| Metric | Pre-optimisation baseline | Deduplicated catalogue (11 December 2026) |
|---|---|---|
| Total Catalog Entries | 736 | 725 |
| Live `web_link` (`ok`) | 386 (52.4%) | 325 (44.8%; 7 sign-in walls and 44 generic pages moved to `broken`) |
| Failed `web_link` (`broken`) | 290 (39.4%) | 342 (47.2%) |
| Unverified `web_link` (`blocked`) | 38 (5.2%) | 36 (5.0%) |
| Entries without a `web_link` | 22 (3.0%) | 22 (3.0%) |
| Confirmed Alternatives | 93 (32.1% of failed) | 240 (70.2% of failed; +147 recovered) |
| Failed entries with Alternative Notes | 289 (99.7% of failed) | 342 (100% of failed) |
| Historical Wayback links | 667 (90.6% of total; 93.4% of entries with a web_link) | 637 (87.9% of total; 90.6% of entries with a web_link) |

Percentages for Live to No link are shares of the column total. Percentages for Confirmed Alternatives and Alternative Notes are shares of Failed entries. Wayback percentages are given for all entries and for entries with a web_link (714 of 736 baseline; 703 of 725 deduplicated). The final three rows overlap the first four rows and do not sum with them.

For the seven legacy dataset defects, the **Publisher Pre-Resolver** breakdown and five exemplar Catalog Entries showing before-and-after repairs, see [Rescue exemplars and clean-up stages](NARRATIVE.md#rescue-exemplars-and-clean-up-stages) and [Generic landing page detection and OPAL resolution](NARRATIVE.md#28-9-december-2026-generic-landing-page-detection-and-opal-resolution) in [`NARRATIVE.md`](NARRATIVE.md).

## Taxonomy and tagging

The catalogue uses a curated two-facet **Taxonomy** of 39 tags (28 **Taxon Group** and 11 **Habitat**) defined in `taxonomy.json`. Each tag records its facet, label, description and `standard_ref` pointer.

- **Taxon Group (aligned with UKSI):** Consolidates UK Species Inventory (UKSI) informal taxon groups into browseable public labels such as Birds, Moths and Bees.
- **Habitat (aligned with EUNIS):** Consolidates European Nature Information System (EUNIS) level 1 and level 2 categories (terrestrial review 2021, marine review 2022 and inland surface waters from 2012 amended in 2019) into broad labels such as Woodland, Grassland and Freshwater.

`standard_ref` records the UKSI or EUNIS categories that informed each tag; it is not an exact or complete mapping. Taxonomy drafting and tag assignment are AI-assisted, with human review before committing `taxonomy.json`. **Tags** are a browse aid, not an ecological assessment or habitat survey. To regenerate a taxonomy draft or reclassify entries, see [Run the pipeline](#run-the-pipeline).

## Model usage and costs

Keeping API costs low is a core design goal. Deterministic checks handle HTTP reachability, sign-in walls, **Publisher Pre-Resolver** rules and Wayback lookups at zero model cost. Three Gemini models handle drafting and judgment only where needed:

| Model | Used by | Job | Search grounding | Thinking |
|---|---|---|---|---|
| `gemini-4-hydrogen` | `taxonomy` | Drafts the two-facet **Taxonomy** from seed terms and the catalogue for human review | No | Medium |
| `gemini-decision-1` | `extract`, `run` | Assigns **Tags** via the Decisions API using calibrated per-tag probabilities | No | Not applicable |
| `gemini-3.1-flash-lite` | `verify`, `run` | Judges suspicious redirects, generic landing pages and soft 404s, discovers **Candidate** URLs and confirms destinations | Discovery only | 0 |

### Practical spend summary

GBP figures in brackets convert the dollar amounts at the Bank of England spot rate on 10 December 2026 ($1 USD = £0.7733), the most recent rate available at the time of writing. Recorded spend at official list rates (tracked automatically in `.idsignpost_costs.json` from `src/idsignpost/cost.py`):

- **Taxonomy and tagging (8 December 2026 current EUNIS run):** **$0.50 USD** (£0.39 GBP) total: $0.18 USD (£0.14 GBP) to draft `taxonomy.json`, $0.32 USD (£0.25 GBP) to tag all 736 extracted records; 11 were later removed as duplicate captures.
- **Full link verification (24 November 2026, two validation passes):** **$2.23 USD** (£1.72 GBP), covering 753 API calls and 141 **Grounded Search** queries.
- **Generic landing page verification (9 December 2026):** **$1.11 USD** (£0.86 GBP) across 146 API calls and 76 **Grounded Search** queries over 50 flagged `ok` entries (44 marked `generic_page`, 14 recovered).

Three engineering choices keep verification spend low:

1. **Deterministic pre-resolution:** Local sign-in wall detection and **Publisher Pre-Resolver** rules (`summerfieldbooks.com`, `royensoc.co.uk`, `sites.google.com/site/mikesinsectkeys`, `imperial.ac.uk/opal`) resolved 182 failed entries with zero **Grounded Search** charges.
2. **Disabled reasoning on checks:** Setting `thinking_budget=0` on redirect checks, discoveries and confirmations cut thinking tokens from 45,519 to two on Pass 2.
3. **Scoped Grounded Search:** Only discovery calls invoke `google_search` (with JSON mode and thinking disabled so search triggers). Ungrounded confirmations cost under $0.04 USD (£0.03 GBP) across 263 calls.

For the full dated token-by-token ledgers, including the superseded 7 December taxonomy run and the 9 December generic landing page pass, see [24 November 2026 link verification costs](NARRATIVE.md#24-november-2026-link-verification-costs), [7-8 December 2026 taxonomy and tagging costs](NARRATIVE.md#7-8-december-2026-taxonomy-and-tagging-costs) and [Generic landing page detection and OPAL resolution](NARRATIVE.md#28-9-december-2026-generic-landing-page-detection-and-opal-resolution) in [`NARRATIVE.md`](NARRATIVE.md).

## How the pipeline works

The `src/idsignpost` package maintains the catalogue across four stages, driven through `uv`:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/pipeline-dark.svg">
  <img src="docs/assets/pipeline-light.svg" alt="Biodiversity ID Signpost four-stage pipeline: idsignpost taxonomy drafts taxonomy.json; idsignpost/*.html and taxonomy.json feed idsignpost extract to build canonical idsignpost.json; idsignpost verify updates idsignpost.json via HTTP, Publisher Pre-Resolver, Gemini and Wayback checks; idsignpost export renders CSV, Parquet, Markdown and SQLite files.">
</picture>

View the [pipeline diagram](https://raw.githubusercontent.com/charlesroper/idsignpost-revived/main/docs/assets/pipeline-light.svg) full size ([dark](https://raw.githubusercontent.com/charlesroper/idsignpost-revived/main/docs/assets/pipeline-dark.svg)).

1. **Curate the Taxonomy (`idsignpost taxonomy`):** Drafts `taxonomy.json` for human review.
2. **Extract and classify (`idsignpost extract`):** Parses `idsignpost/*.html` into strict Pydantic v2 `CatalogEntry` objects in `idsignpost.json`, removes duplicate captures of the same Drupal node, and assigns **Tags** (reusing cached probabilities in `.tag_cache.json`).
3. **Verify links (`idsignpost verify`):** Checks HTTP reachability, detects sign-in walls, generic landing pages (`generic_page`) and soft 404s, runs the **Publisher Pre-Resolver** before **Grounded Search**, confirms **Candidates** and attaches Internet Archive snapshots (suppressing homepage snapshots on failed generic pages). **Transient Failures** never overwrite verified state.
4. **Export datasets (`idsignpost export`):** Renders `idsignpost.csv`, `idsignpost.parquet`, `idsignpost.md` and `idsignpost.db` from `idsignpost.json`.

Verification caches results in `.url_cache.json` across a **URL Tier** (shared network and Wayback facts per URL) and an **Entry Tier** (verdicts and **Alternatives** keyed by normalised title and URL, expiring after 30 days by default). For complete stage rules, Pydantic schemas and cache invalidation details, see [Pipeline Stages in Detail](SPEC.md#4-pipeline-stages-in-detail) and [Two-Tier Atomic Cache](SPEC.md#5-two-tier-atomic-cache-cachepy) in [`SPEC.md`](SPEC.md).

## Install and configure

### Prerequisites

- **Python 3.12 or newer:** Check your version with `python3 --version`. If Python 3.12+ is absent, `uv` downloads and manages it.
- **`uv` (Python package manager):** Install `uv` with one of these commands:

```bash
# macOS and Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# macOS via Homebrew
brew install uv

# Windows via winget
winget install astral-sh.uv

# Windows via Scoop
scoop install uv

# Windows via PowerShell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Cross-platform via pip
pip install uv
```

### Clone and install

1. Clone the repository:

   ```bash
   git clone https://github.com/charlesroper/idsignpost-revived.git
   ```

2. Enter the repository directory:

   ```bash
   cd idsignpost-revived
   ```

3. Create `.venv` and install locked dependencies:

   ```bash
   uv sync
   ```

`uv sync` installs dependencies from `uv.lock` and installs `idsignpost` in editable mode.

### Configure API keys

Offline commands (`dedupe`, `export`, `cost`, `extract --skip-tags` and `pytest`) require no API key. `extract` also runs offline when every entry has an unchanged stored **Tag** or a tag-cache hit.

To run `taxonomy`, uncached `extract`, `verify` or `run`:

1. Obtain a Gemini API key from [Google AI Studio](https://ai.google.dev/).
2. Set `GEMINI_API_KEY` in a local `.env` file or in your shell environment.

If you enable `--save-archive`, `verify` and `run` default to authenticated Internet Archive Save Page Now 2 (SPN2) captures. Set `IA_ACCESS_KEY` and `IA_SECRET_KEY` from [archive.org/account/s3.php](https://archive.org/account/s3.php), or pass `--no-ia-keys` for unauthenticated `GET` captures.

```dotenv
# .env (cross-platform; loaded automatically outside pytest)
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

Outside `pytest`, `idsignpost` loads `.env` from the current directory automatically. Existing environment variables take precedence over `.env` values.

## Run the pipeline

### Core commands

CAUTION: Set `--sample`, `--limit` or `--max-searches` before you run `verify` or `run` on the full catalogue. Uncapped runs incur paid Gemini API and Google Search charges.

Run commands through `uv run`:

```bash
# Draft taxonomy.json for human review
uv run idsignpost taxonomy

# Extract HTML into idsignpost.json and classify entries
uv run idsignpost extract

# Extract without Gemini (offline)
uv run idsignpost extract --skip-tags

# Force full tag reclassification
uv run idsignpost extract --refresh-tags

# Remove duplicate captures from an existing catalogue and regenerate exports
uv run idsignpost dedupe

# Verify links, find Alternatives and look up Wayback snapshots
uv run idsignpost verify

# Render CSV, Parquet, Markdown and SQLite exports
uv run idsignpost export

# Run extract, verify and export in one pass
uv run idsignpost run

# Build stale idsignpost.db if needed and open local Datasette
uv run idsignpost explore --open
```

- Pass `extract --limit 5` to print a sample to stdout without a file write.
- Add `--output PATH` with `extract --limit 5` to write that sample to a file.
- Pass `extract --taxonomy PATH` to classify against another vocabulary file.
- `dedupe` filters an existing `idsignpost.json` by canonical source URL and rewrites all five outputs without rerunning extraction or verification.
- `run` extracts the full corpus, verifies selected entries and exports only if verification completes without an abort.
- `idsignpost explore` uses `datasette` on `PATH` or falls back to `uvx --from datasette datasette serve`.

### Verify a slice

Select a subset of entries to limit runtime and API spend:

```bash
# Reproducible cross-section of 40 entries balanced across link states
uv run idsignpost verify --sample 40

# First 25 entries in catalogue order
uv run idsignpost verify --limit 25

# Entries currently marked broken only
uv run idsignpost verify --only-broken
```

`--only-broken` applies before `--sample` or `--limit`. Do not combine `--sample` and `--limit`. `verify` always writes the full catalogue and rechecks only selected entries. It checks the primary `web_link` only.

Key options:

- `--refresh`: Ignore `.url_cache.json` and recheck selected entries.
- `--save-archive`: Request Wayback Machine captures for live pages without snapshots. Uses two workers, a 60-second timeout and authenticated SPN2 by default.
- `--no-ia-keys`: Allow unauthenticated Wayback Save Page Now `GET` requests when Internet Archive keys are absent.
- `--min-prob 0.40`: Set the minimum probability threshold for **Candidate** URLs (default `0.40`; range `0.0` to `1.0`).
- `--model`, `--verification-model`, `--discovery-model`, `--tag-model`: Override default Gemini models. `taxonomy` uses `--model`.
- `--max-searches`: Cap **Grounded Search** queries across a run.
- `--cost-file`: Set the local session cost ledger path (default `.idsignpost_costs.json`).
- `--cache-ttl-days`: Set cache expiry in days (default `30`).
- `--concurrency`, `--wayback-concurrency`, `--gemini-concurrency`: Set HTTP, Wayback and Gemini worker limits.

Press `Ctrl+C` during a run to flush `.url_cache.json` and exit with status `130`.

### Inspect session costs

`taxonomy`, `extract`, `verify` and `run` log token counts and **Grounded Search** queries to `.idsignpost_costs.json`. The ledger is gitignored and rolls over after 24 hours of inactivity.

CAUTION: Record any session totals you need before you run `idsignpost cost --reset`. This command clears the local cost ledger.

```bash
# Show an aligned table of runs and the session total
uv run idsignpost cost

# Output session history as JSON
uv run idsignpost cost --json

# Clear the current session ledger
uv run idsignpost cost --reset

# Inspect or reset a custom ledger path
uv run idsignpost cost --cost-file path/to/costs.json
```

## Develop and test

Run the offline repository quality gate:

```bash
uv run ruff check --fix .   # Python lint
uv run ruff format .        # Python formatting
uv run rumdl check .        # Markdown lint
uv run ty check             # Python type check
uv run pytest               # Offline test suite
```

Tests run offline by default and mock network calls with `respx`. Web tests require Node.js 22:

```bash
npm --prefix src/idsignpost/web ci
uv run pytest
uv run pytest -m browser
```

The `browser` layout test skips when Chromium is absent and does not run in the default `pytest` invocation. CI runs Node.js 22 and the offline suite.

If you change `docs/assets/pipeline.mmd`, regenerate and verify the pipeline SVG diagrams:

```bash
npm --prefix tools/diagrams ci
npm --prefix tools/diagrams run render-diagrams
npm --prefix tools/diagrams run check-diagrams
```

To run the optional live smoke test against external endpoints:

```bash
uv run pytest -m live
```

## Deploy to GitHub Pages

[`.github/workflows/pages.yml`](.github/workflows/pages.yml) deploys **ID Resource Signpost *Revived*** to [GitHub Pages](https://charlesroper.github.io/idsignpost-revived/) automatically on every push to `main`.

To rerun deployment manually, use one of these methods:

- Run the workflow with the GitHub CLI:

  ```bash
  gh workflow run pages.yml --ref main
  ```

- Trigger **Deploy static guide explorer to GitHub Pages** on `main` from the GitHub **Actions** tab.

## Licence, reuse and documentation

The software in this repository is released under the MIT License. Catalogue descriptions and linked content retain their original copyrights and licences. See [`LICENSE`](LICENSE) for the software licence and data notice; catalogue data is provided for archival and reference purposes.

### Standard references

- **UKSI:** Raper, C. (2014). UK Species Inventory - Simplified Copy [Data set]. Natural History Museum, [doi.org/10.5519/0070624](https://doi.org/10.5519/0070624), CC BY 4.0 ([GBIF checklist release](https://doi.org/10.15468/rm6pm4)). Public taxon labels are adapted from UKSI; changes were made.
- **EUNIS:** European Environment Agency (EEA), [EUNIS habitat classification](https://www.eea.europa.eu/en/datahub/datahubitem-view/638330ea-90e6-4e41-81ea-e70f25ae7117), CC BY 4.0. This repository stores short habitat names and level 1 and level 2 references only and does not reproduce EUNIS definitions.

### Project documentation

- [`SPEC.md`](SPEC.md): Technical specification covering pipeline architecture, Pydantic schemas and caching rules.
- [`NARRATIVE.md`](NARRATIVE.md): Engineering journal documenting design choices, rescue exemplars, full cost ledgers and implementation history.
- [`GLOSSARY.md`](GLOSSARY.md): Canonical domain vocabulary for the catalogue, **Taxonomy**, **Tags** and verification.
- [`plans/README.md`](plans/README.md): Archive of staged execution blueprints and milestone plans.
