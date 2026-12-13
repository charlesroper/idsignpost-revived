"""Seam 3: the markup contract for the static catalogue in src/idsignpost/web/."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

from idsignpost.models import CatalogEntry

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "src" / "idsignpost" / "web"
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "pages.yml"
SHIPPED = (
    "index.html",
    "styles.css",
    "app.js",
    "catalogue.js",
    "theme.js",
    "favicon.ico",
    "favicon.svg",
    "favicon-32x32.png",
    "apple-touch-icon.png",
    "idsignpost-revived.jpg",
    "idsignpost-revived.webp",
    "idsignpost-revived.avif",
    "idsignpost-revived.jxl",
    "idsignpost-revived-og.jpg",
)
REMOVED_CHROME = (
    "breadcrumb",
    "Apply filters",
    "Audited",
    "Public Index",
    "phase-banner",
    "palette",
)
AVOIDED_TERMS = ("Recovered link", "replacement link", "fallback", "Open replacement")
ARCHIVED_SIGNPOST = "https://www.fscbiodiversity.uk/idsignpost"
PROJECT_SITE = "https://www.fscbiodiversity.uk/"
BIOLINKS = "https://www.fscbiodiversity.uk/projects/biolinks"


def _read(name: str) -> str:
    return (WEB_DIR / name).read_text(encoding="utf-8")


def _duckdb_extraswaps(value: str) -> str:
    swaps = {" ": "-", "-": " ", ";": "~", "~": ";"}
    return "".join(swaps.get(ch, ch) for ch in value)


def _top_level_statements(css: str) -> list[str]:
    """Return the first token of each depth-0 statement, ignoring comments."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    statements, depth, current = [], 0, ""
    for char in css:
        if char == "{":
            if depth == 0:
                statements.append(current.strip())
                current = ""
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == ";" and depth == 0:
            statements.append(current.strip())
            current = ""
        elif depth == 0:
            current += char
    return statements


@pytest.mark.parametrize("name", SHIPPED)
def test_shipped_files_exist(name: str) -> None:
    assert (WEB_DIR / name).is_file()


def test_stylesheet_orders_layers_and_keeps_govuk_in_its_own_layer() -> None:
    css = _read("styles.css")
    statements = _top_level_statements(css)
    assert statements[0] == "@layer govuk, base, components, theme"
    assert any(
        s.startswith("@import")
        and "govuk-frontend@5.7.1" in s
        and s.endswith("layer(govuk)")
        for s in statements
    )


def test_stylesheet_keeps_every_rule_inside_a_layer() -> None:
    statements = _top_level_statements(_read("styles.css"))
    loose = [s for s in statements if not s.startswith(("@layer", "@import"))]
    assert loose == []


def test_stylesheet_never_uses_important() -> None:
    assert "!important" not in _read("styles.css")


def test_stylesheet_enforces_accessible_font_size_floor() -> None:
    css = _read("styles.css")
    for value, unit in re.findall(r"font-size:\s*([0-9.]+)(rem|px)\b", css):
        size = float(value)
        if unit == "rem":
            assert size >= 1.0, f"font-size {size}rem is below 1rem (16px) floor"
        else:
            assert size >= 16.0, f"font-size {size}px is below 16px floor"
    for value in re.findall(r"font-size:\s*clamp\(\s*([0-9.]+)rem", css):
        assert float(value) >= 1.0, f"clamp min {value}rem is below 1rem floor"


def test_theme_script_runs_before_any_stylesheet_to_avoid_a_flash() -> None:
    html = _read("index.html")
    script = html.index("localStorage")
    assert script < html.index('rel="stylesheet"')
    assert "data-theme" in html[: html.index('rel="stylesheet"')]
    assert 'name="color-scheme"' in html


def test_page_loads_govuk_and_alegreya_with_a_preload() -> None:
    html = _read("index.html")
    assert 'rel="preload"' in html and "govuk-frontend@5.7.1" in html
    assert "fonts.googleapis.com/css2?family=Alegreya+Sans" in html
    assert 'href="styles.css"' in html


def test_page_brand_marks_revived_in_italics() -> None:
    html = _read("index.html")
    assert "<title>ID Resource Signpost Revived" in html
    assert re.search(r"ID Resource Signpost\s*<em[^>]*>Revived</em>", html)


@pytest.mark.parametrize("fragment", REMOVED_CHROME)
def test_removed_chrome_stays_removed(fragment: str) -> None:
    combined = (_read("index.html") + _read("app.js") + _read("styles.css")).lower()
    assert fragment.lower() not in combined


@pytest.mark.parametrize("term", AVOIDED_TERMS)
def test_copy_uses_glossary_terms(term: str) -> None:
    combined = _read("index.html") + _read("app.js") + _read("catalogue.js")
    assert term.lower() not in combined.lower()


def test_catalog_alternative_reasoning_is_impersonal_and_free_of_jargon() -> None:
    catalog_path = REPO_ROOT / "idsignpost.json"
    entries = json.loads(catalog_path.read_text(encoding="utf-8"))
    pronoun_re = re.compile(r"\b(we|our|ours|you|your|yours)\b", re.IGNORECASE)
    offenders: list[tuple[str, str]] = []
    for entry in entries:
        reasoning = entry.get("alternative_reasoning")
        if not reasoning:
            continue
        if (
            "pre-resolved" in reasoning.lower()
            or "\u2014" in reasoning
            or pronoun_re.search(reasoning)
        ):
            offenders.append((entry["id"], reasoning))
    assert offenders == []


def test_every_element_the_script_looks_up_exists() -> None:
    html = _read("index.html")
    script = _read("app.js")
    ids = set(re.findall(r'getElementById\("([^"]+)"\)', script))
    assert ids
    for element_id in ids:
        assert f'id="{element_id}"' in html, f"Missing id={element_id!r} in index.html"


def test_filter_toggle_is_a_disclosure_button_pointing_at_the_panel() -> None:
    html = _read("index.html")
    button = re.search(r'<button[^>]*id="filter-toggle"[^>]*>', html)
    assert button is not None
    tag = button.group(0)
    assert 'aria-expanded="false"' in tag
    controls = re.search(r'aria-controls="([^"]+)"', tag)
    assert controls is not None and f'id="{controls.group(1)}"' in html


def test_status_help_uses_the_govuk_details_component() -> None:
    html = _read("index.html")
    assert re.search(r'<details class="govuk-details"[^>]*>', html)
    assert "What the link statuses mean" in html


def test_status_help_and_filters_match_availability_status_vocabulary() -> None:
    html = _read("index.html")
    expected_labels = (
        "Live",
        "Alternative",
        "Internet Archive",
        "Unverified",
        "Broken",
        "No link",
    )
    expected_keys = (
        "live",
        "alternative",
        "archive-only",
        "unverified",
        "broken",
        "no-link",
    )
    help_section = html[html.index('<dl class="status-help">') : html.index("</dl>")]
    help_positions = [help_section.index(f"status-tag--{key}") for key in expected_keys]
    assert help_positions == sorted(help_positions)
    for label in expected_labels:
        assert f">{label}</span>" in help_section
    assert "Try the Wayback archive" not in help_section

    filter_section = html[
        html.index("Link status</legend>") : html.index("Format</legend>")
    ]
    filter_positions = [filter_section.index(f'value="{key}"') for key in expected_keys]
    assert filter_positions == sorted(filter_positions)
    for key in expected_keys:
        assert f'data-count="status:{key}"' in filter_section


def test_filter_panel_renders_collapsible_taxon_and_habitat_groups() -> None:
    html = _read("index.html")
    panel = html[html.index('id="filter-panel"') : html.index('id="reset-filters"')]
    for facet, label in (("taxon", "Taxon group"), ("habitat", "Habitat")):
        match = re.search(
            rf'<details[^>]*id="{facet}-facet"[^>]*>.*?</details>',
            panel,
            re.DOTALL,
        )
        assert match is not None, f"Missing {label} details group"
        group = match.group(0)
        assert label in group
        assert f'id="{facet}-options"' in group
    assert panel.index('id="taxon-facet"') < panel.index('id="status-live"')
    assert panel.index('id="habitat-facet"') < panel.index('id="status-live"')


def test_page_has_skip_link_and_landmarks() -> None:
    html = _read("index.html")
    assert 'class="govuk-skip-link"' in html
    for landmark in ("<header", "<main", "<footer"):
        assert landmark in html


def test_script_reads_only_catalog_entry_fields() -> None:
    names: set[str] = set()
    for name in ("app.js", "catalogue.js"):
        names |= set(re.findall(r"\bentry\.([a-z][a-z0-9_]*)\b", _read(name)))
    assert names
    unknown = names - set(CatalogEntry.model_fields)
    assert not unknown, f"Unknown CatalogEntry fields: {sorted(unknown)}"


def test_script_builds_markup_with_the_dom_not_innerhtml() -> None:
    assert "innerHTML" not in _read("app.js")


def test_external_links_open_in_same_tab() -> None:
    assert 'target = "_blank"' not in _read("app.js")
    assert 'target="_blank"' not in _read("index.html")


def test_footer_links_to_downloads_and_a_working_duckdb_query() -> None:
    html = _read("index.html")
    for download in (
        "idsignpost.json",
        "idsignpost.csv",
        "idsignpost.parquet",
        "idsignpost.db",
    ):
        assert f'href="{download}"' in html
    match = re.search(r'id="duckdb-link"\s+href="([^"]+)"', html)
    assert match is not None
    href = match.group(1)
    assert "alternative_link-IS-NOT-NULL" in href
    assert "best_link-IS-NOT-NULL" not in href
    assert href.startswith("https://shell.duckdb.org/#queries=v0,")
    queries = href.split("#queries=v0,", 1)[1].split(",")
    sql = "\n".join(_duckdb_extraswaps(unquote(part)) for part in queries)
    assert "LOAD httpfs" not in sql
    assert "CREATE OR REPLACE VIEW guides AS SELECT *," in sql
    assert (
        "https://raw.githubusercontent.com/charlesroper/"
        "idsignpost-revived/main/idsignpost.parquet"
    ) in sql
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert f"({href})" in readme


def test_page_states_the_archive_boundary_and_links_the_source() -> None:
    html = _read("index.html")
    assert "fixed archive" in html.lower()
    assert "adds no new" in html.lower()
    assert "#why-this-project-exists" in html
    for url in (ARCHIVED_SIGNPOST, PROJECT_SITE, BIOLINKS):
        assert f'href="{url}"' in html


def test_footer_records_the_biolinks_provenance_and_funders() -> None:
    html = _read("index.html")
    footer = html[html.index("<footer") : html.index("</footer>")]
    for text in (
        "Tomorrow's Biodiversity",
        "BioLinks",
        "National Lottery Heritage Fund",
        "Esmée Fairbairn Foundation",
    ):
        assert text in footer
    assert "no longer updated" in footer.lower()


def test_page_links_favicon_and_touch_icons() -> None:
    html = _read("index.html")
    for href in (
        "favicon.ico",
        "favicon.svg",
        "favicon-32x32.png",
        "apple-touch-icon.png",
    ):
        assert f'href="{href}"' in html
        assert (WEB_DIR / href).is_file()


def test_page_declares_social_metadata_with_absolute_banner_image() -> None:
    html = _read("index.html")
    site_url = "https://charlesroper.github.io/idsignpost-revived/"
    image_url = f"{site_url}idsignpost-revived-og.jpg"
    title = "ID Resource Signpost Revived: British and Irish wildlife"
    description = (
        "Search keys, atlases, apps and books for identifying British and Irish wildlife, "
        "with live, alternative and archived links."
    )
    alt = (
        "Cream banner headed ID Resource Signpost Revived, with a magnifying glass over a "
        "notebook sketch of a stag beetle and illustrations of white campion, barn owl feather "
        "and turkey tail fungus"
    )
    expected = (
        f'<link rel="canonical" href="{site_url}">',
        '<meta name="robots" content="index, follow, max-image-preview:large">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="ID Resource Signpost Revived">',
        '<meta property="og:locale" content="en_GB">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{description}">',
        f'<meta property="og:url" content="{site_url}">',
        f'<meta property="og:image" content="{image_url}">',
        '<meta property="og:image:type" content="image/jpeg">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{alt}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{description}">',
        f'<meta name="twitter:image" content="{image_url}">',
        f'<meta name="twitter:image:alt" content="{alt}">',
        '<html lang="en-GB"',
    )
    for tag in expected:
        assert tag in html
    assert (WEB_DIR / "idsignpost-revived-og.jpg").is_file()


def test_pages_workflow_ships_every_web_file_and_the_catalogue_exports() -> None:
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    for pattern in (
        "src/idsignpost/web/*.html",
        "src/idsignpost/web/*.css",
        "src/idsignpost/web/*.js",
        "src/idsignpost/web/*.svg",
        "src/idsignpost/web/*.png",
        "src/idsignpost/web/*.ico",
        "src/idsignpost/web/*.jpg",
        "src/idsignpost/web/*.webp",
        "src/idsignpost/web/*.avif",
        "src/idsignpost/web/*.jxl",
    ):
        assert pattern in workflow
    assert "node_modules" not in workflow
    for name in (
        "idsignpost.json",
        "idsignpost.csv",
        "idsignpost.parquet",
        "idsignpost.db",
        "taxonomy.json",
    ):
        assert name in workflow
    trigger = workflow.split("on:", 1)[1].split("permissions:", 1)[0]
    assert 'branches: ["main"]' in trigger
    assert "paths" not in trigger
    assert "cp taxonomy.json _site/" in workflow
    assert re.search(r"actions/deploy-pages@[0-9a-f]{40} # v", workflow)


def test_loading_panel_shows_in_results_column_with_one_status_region() -> None:
    html = _read("index.html")
    panel_section = html[
        html.index('id="loading-panel"') : html.index('id="results-list"')
    ]
    assert 'aria-hidden="true"' in panel_section
    assert "Loading identification guides" in panel_section
    assert html.index('id="loading-panel"') < html.index('id="results-list"')
    # #results-count stays the single live region.
    assert html.count('role="status"') == 1
    assert 'id="results-count"' in html and 'role="status"' in html


def test_loading_panel_is_gated_on_javascript_and_respects_reduced_motion() -> None:
    html = _read("index.html")
    head = html[: html.index('rel="stylesheet"')]
    assert "js-enabled" in head
    css = _read("styles.css")
    assert ".js-enabled .loading-panel" in css
    assert ".loading-panel[hidden]" in css
    assert "loading-spin" in css
    reduced = css[css.index("@media (prefers-reduced-motion: reduce)") :]
    assert ".loading-spinner" in reduced


def test_results_bar_starts_hidden_behind_the_loading_panel() -> None:
    html = _read("index.html")
    count = re.search(r'<p id="results-count"[^>]*>', html)
    assert count is not None
    assert "govuk-visually-hidden" in count.group(0)
    sort = re.search(r'<div class="sort"[^>]*>', html)
    assert sort is not None
    assert "hidden" in sort.group(0)
    assert 'id="sort-control"' in sort.group(0)


def test_catalogue_data_is_preloaded_without_bypassing_the_http_cache() -> None:
    html = _read("index.html")
    assert (
        '<link rel="preload" href="./idsignpost.json" as="fetch" crossorigin>' in html
    )
    assert '<link rel="preload" href="./taxonomy.json" as="fetch" crossorigin>' in html
    # A no-cache fetch ignores the preload and downloads the catalogue twice.
    assert "no-cache" not in _read("app.js")


def test_catalogue_load_is_bounded_and_taxonomy_loads_independently() -> None:
    script = _read("app.js")
    assert "AbortController" in script
    assert "15000" in script
    assert "clearTimeout" in script
    assert "Promise.all" not in script


def test_error_summary_offers_a_retry_that_replaces_the_spinner() -> None:
    html = _read("index.html")
    summary = html[html.index('id="error-summary"') : html.index('id="active-filters"')]
    assert 'id="retry-load"' in summary
    assert "Try again" in summary
    script = _read("app.js")
    assert 'getElementById("retry-load")' in script
    assert 'getElementById("loading-panel")' in script
