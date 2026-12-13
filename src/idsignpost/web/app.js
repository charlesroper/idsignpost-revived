import {
  DEFAULT_FILTERS,
  FACETS,
  FORMATS,
  STATUSES,
  classify,
  facetCounts,
  filterEntries,
  filtersFromQuery,
  filtersToQuery,
  isHttpUrl,
  pageWindow,
  paginate,
  primaryLink,
  pruneFacetFilters,
  sortEntries,
  statusLabel,
  taxonomyGroups,
  toCsv,
} from "./catalogue.js";
import { THEME_KEY, effectiveTheme, nextOverride } from "./theme.js";

const DATA_URLS = [
  "./idsignpost.json",
  "../../../idsignpost.json",
  "https://raw.githubusercontent.com/charlesroper/idsignpost-revived/main/idsignpost.json",
];
const TAXONOMY_URLS = ["./taxonomy.json", "../../../taxonomy.json"];
const CATALOGUE_TIMEOUT_MS = 15000;
const FILTERS_KEY = "idsignpost-filters";
const MOBILE_QUERY = "(max-width: 960px)";

let entries = [];
let taxonomy = { taxon: [], habitat: [] };
let taxonomyByTag = new Map();
let filters = initialFilters();
let currentMatches = [];
let catalogueLoaded = false;
let taxonomyLoaded = false;

function make(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content != null) node.textContent = content;
  return node;
}

function labelledLink(url, label, guideTitle) {
  const link = make("a", "govuk-link");
  link.href = url;
  if (guideTitle) {
    link.append(label, make("span", "govuk-visually-hidden", `: ${guideTitle}`));
  } else {
    link.textContent = label;
  }
  return link;
}

function formatDate(isoText) {
  const date = new Date(isoText);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

function urlWithQuery(query) {
  return query ? `?${query}` : window.location.pathname;
}

// ---------- state ----------

function initialFilters() {
  let search = window.location.search;
  if (!search) {
    try {
      search = window.sessionStorage.getItem(FILTERS_KEY) ?? "";
    } catch {
      search = "";
    }
  }
  return filtersFromQuery(search);
}

function saveFilters() {
  const query = filtersToQuery(filters);
  window.history.replaceState(null, "", urlWithQuery(query));
  try {
    if (query) window.sessionStorage.setItem(FILTERS_KEY, query);
    else window.sessionStorage.removeItem(FILTERS_KEY);
  } catch {
    // Private browsing can block storage. The URL still holds the state.
  }
}

function resetFilters() {
  filters = {
    ...DEFAULT_FILTERS,
    statuses: [...DEFAULT_FILTERS.statuses],
    taxon: [],
    habitat: [],
  };
  render();
}

// ---------- rendering ----------

function statusTag(key) {
  return make("span", `status-tag status-tag--${key}`, statusLabel(key));
}

function detailRow(list, label, value) {
  if (!value) return;
  const term = make("dt", null, label);
  const definition = make("dd");
  if (value instanceof Node) definition.append(value);
  else definition.textContent = value;
  list.append(term, definition);
}

function detailUrlValue(url) {
  return isHttpUrl(url) ? labelledLink(url, url) : url;
}

function detailsListFor(entry, key) {
  const list = make("dl", "details-list");
  detailRow(list, "Description", entry.description);
  detailRow(list, "Keywords", entry.keywords);
  if (key === "alternative" || key === "archive-only" || key === "broken") {
    detailRow(list, "Original URL", detailUrlValue(entry.web_link));
  }
  if (key === "alternative") {
    detailRow(list, "Alternative URL", detailUrlValue(entry.alternative_link));
    detailRow(list, "Why this alternative", entry.alternative_reasoning);
  }
  for (const extra of entry.additional_web_links ?? []) {
    detailRow(list, "More links", detailUrlValue(extra));
  }
  if (entry.verified_at) detailRow(list, "Last checked", formatDate(entry.verified_at));
  return list.childNodes.length ? list : null;
}

function buildDetails(detailsList, guideTitle) {
  const details = make("details", "govuk-details row-details");
  const summary = make("summary", "govuk-details__summary");
  const summaryText = make("span", "govuk-details__summary-text", "Show resource details");
  summaryText.append(make("span", "govuk-visually-hidden", `: ${guideTitle}`));
  summary.append(summaryText);
  const body = make("div", "govuk-details__text row-details__body");
  body.append(detailsList);
  details.append(summary, body);
  return details;
}

function metaItem(label, value) {
  const item = make("div", "entry-meta__item");
  item.append(make("dt", "entry-meta__term", label));
  const definition = make("dd", "entry-meta__value");
  if (value instanceof Node) definition.append(value);
  else definition.textContent = value;
  item.append(definition);
  return item;
}

function buildTagBadges(entry) {
  const tags = Array.isArray(entry.tags) ? entry.tags : [];
  const badges = tags
    .filter((label) => taxonomyByTag.has(label))
    .map((label) => {
      const facet = taxonomyByTag.get(label);
      const button = make("button", "tag-badge");
      button.type = "button";
      button.dataset.facet = facet;
      button.dataset.tag = label;
      button.textContent = label;
      button.setAttribute("aria-pressed", String(filters[facet].includes(label)));
      button.setAttribute("aria-label", `Filter by ${label}`);
      return button;
    });
  if (badges.length === 0) return null;
  const row = make("div", "entry-tags");
  row.setAttribute("role", "group");
  row.setAttribute("aria-label", "Tags");
  row.append(...badges);
  return row;
}
function buildEntryCard(entry) {
  const key = classify(entry);
  const card = make("li", "entry-card");

  const header = make("div", "entry-card__header");
  header.append(make("h2", "entry-card__title", entry.title));
  const tagBadges = buildTagBadges(entry);
  if (tagBadges) header.append(tagBadges);

  const content = make("div", "entry-card__content");
  const meta = make("dl", "entry-meta");
  const formats = (entry.available_as ?? []).join(", ");
  meta.append(
    metaItem("Authors", entry.authors || "Not stated"),
    metaItem("Format", formats || "Not stated"),
    metaItem("Cost", entry.is_free ? "Free" : "Paid"),
    metaItem("Status", statusTag(key)),
  );
  content.append(meta);

  const actions = make("div", "entry-actions");
  const link = primaryLink(entry);
  if (link) {
    const guideLink = labelledLink(link.url, link.label, entry.title);
    guideLink.classList.add("entry-actions__link");
    if (link.domain) {
      const primary = make("span", "entry-actions__primary");
      primary.append(guideLink, document.createTextNode(` (${link.domain})`));
      actions.append(primary);
    } else {
      actions.append(guideLink);
    }
  }
  if (isHttpUrl(entry.wayback_link)) {
    const archiveLink = labelledLink(
      entry.wayback_link,
      "Open Internet Archive snapshot",
      entry.title,
    );
    archiveLink.classList.add("entry-actions__link");
    actions.append(archiveLink);
  } else {
    actions.append(make("span", "entry-actions__muted muted", "Not archived"));
  }
  content.append(actions);

  const detailsList = detailsListFor(entry, key);
  if (detailsList) content.append(buildDetails(detailsList, entry.title));

  card.append(header, content);
  return card;
}

function chipDefinitions() {
  const chips = [];
  if (filters.q.trim()) chips.push({ kind: "q", value: "", label: `Search: ${filters.q.trim()}` });
  for (const key of filters.statuses) {
    chips.push({ kind: "status", value: key, label: `Status: ${statusLabel(key)}` });
  }
  for (const format of filters.formats) {
    chips.push({ kind: "format", value: format, label: `Format: ${format}` });
  }
  for (const facet of FACETS) {
    for (const label of filters[facet.key]) {
      chips.push({ kind: facet.key, value: label, label: `${facet.label}: ${label}` });
    }
  }
  if (filters.freeOnly) chips.push({ kind: "free", value: "", label: "Cost: Free to use" });
  return chips;
}

function renderChips() {
  const chips = chipDefinitions();
  document.getElementById("active-filters").hidden = chips.length === 0;
  const items = chips.map((chip) => {
    const item = make("li");
    const button = make("button", "filter-chip");
    button.type = "button";
    button.dataset.kind = chip.kind;
    button.dataset.value = chip.value;
    button.setAttribute("aria-label", `Remove filter: ${chip.label}`);
    button.append(chip.label, make("span", "filter-chip__x", "\u00d7"));
    item.append(button);
    return item;
  });
  document.getElementById("active-filter-list").replaceChildren(...items);
}

function renderTaxonomy() {
  for (const facet of FACETS) {
    const group = document.getElementById(`${facet.key}-facet`);
    const options = document.getElementById(`${facet.key}-options`);
    const labels = taxonomy[facet.key];
    if (labels.length === 0) {
      group.hidden = true;
      options.replaceChildren();
      continue;
    }
    const list = make("div", "govuk-checkboxes govuk-checkboxes--small");
    labels.forEach((label, index) => {
      const id = `${facet.key}-tag-${index}`;
      const item = make("div", "govuk-checkboxes__item");
      const input = make("input", "govuk-checkboxes__input");
      input.type = "checkbox";
      input.name = facet.key;
      input.value = label;
      input.id = id;
      input.checked = filters[facet.key].includes(label);
      const labelNode = make("label", "govuk-label govuk-checkboxes__label");
      labelNode.htmlFor = id;
      const count = make("span", "count");
      count.dataset.facetCount = facet.key;
      count.dataset.tag = label;
      labelNode.append(label, " ", count);
      item.append(input, labelNode);
      list.append(item);
    });
    options.replaceChildren(list);
    group.hidden = false;
  }
}
function renderFacetCounts() {
  const counts = facetCounts(entries, filters, taxonomy);
  for (const node of document.querySelectorAll("[data-facet-count]")) {
    const facet = node.dataset.facetCount;
    node.textContent = `(${counts[facet]?.[node.dataset.tag] ?? 0})`;
  }
}
function syncControls() {
  document.getElementById("search-input").value = filters.q;
  document.getElementById("sort-select").value = filters.sort;
  for (const box of document.querySelectorAll('input[name="status"]')) {
    box.checked = filters.statuses.includes(box.value);
  }
  for (const box of document.querySelectorAll('input[name="format"]')) {
    box.checked = filters.formats.includes(box.value);
  }
  for (const facet of FACETS) {
    for (const box of document.querySelectorAll(`input[name="${facet.key}"]`)) {
      box.checked = filters[facet.key].includes(box.value);
    }
  }
  document.getElementById("cost-free").checked = filters.freeOnly;
}

function pageHref(page) {
  return urlWithQuery(filtersToQuery({ ...filters, page }));
}

function renderPagination(paging) {
  const nav = document.getElementById("pagination");
  const previous = document.getElementById("page-prev");
  const next = document.getElementById("page-next");
  const list = document.getElementById("pagination-list");
  nav.hidden = paging.totalPages <= 1;
  if (nav.hidden) {
    previous.hidden = true;
    next.hidden = true;
    list.replaceChildren();
    return;
  }
  previous.hidden = paging.page <= 1;
  next.hidden = paging.page >= paging.totalPages;
  previous.firstElementChild.href = pageHref(paging.page - 1);
  previous.firstElementChild.dataset.page = String(paging.page - 1);
  next.firstElementChild.href = pageHref(paging.page + 1);
  next.firstElementChild.dataset.page = String(paging.page + 1);

  const items = pageWindow(paging.page, paging.totalPages).map((entryPage) => {
    if (entryPage === "gap") {
      const gap = make("li", "govuk-pagination__item govuk-pagination__item--ellipses", "\u22ef");
      gap.setAttribute("aria-hidden", "true");
      return gap;
    }
    const current = entryPage === paging.page;
    const item = make(
      "li",
      `govuk-pagination__item${current ? " govuk-pagination__item--current" : ""}`,
    );
    const link = make("a", "govuk-link govuk-pagination__link", String(entryPage));
    link.href = pageHref(entryPage);
    link.dataset.page = String(entryPage);
    link.setAttribute("aria-label", `Page ${entryPage}`);
    if (current) link.setAttribute("aria-current", "page");
    item.append(link);
    return item;
  });
  list.replaceChildren(...items);
}

function countText(paging) {
  if (paging.total === 0) return "No guides found";
  if (paging.total === 1) return "Showing 1 guide";
  return `Showing ${paging.start} to ${paging.end} of ${paging.total} guides`;
}

function render() {
  if (!catalogueLoaded) return;
  currentMatches = sortEntries(filterEntries(entries, filters), filters);
  const paging = paginate(currentMatches, filters.page);
  filters.page = paging.page;

  saveFilters();
  syncControls();
  renderChips();
  renderFacetCounts();

  const empty = paging.total === 0;
  document.getElementById("results-list").hidden = empty;
  document.getElementById("empty-state").hidden = !empty;
  document.getElementById("export-button").hidden = empty;
  document.getElementById("results-count").textContent = countText(paging);
  document.getElementById("results-count").classList.remove("govuk-visually-hidden");
  document.getElementById("loading-panel").hidden = true;
  document.getElementById("sort-control").hidden = false;
  document.getElementById("results-list").replaceChildren(...paging.items.map(buildEntryCard));
  renderPagination(paging);
}

function renderCounts() {
  const counts = new Map();
  const increment = (key) => counts.set(key, (counts.get(key) ?? 0) + 1);
  for (const entry of entries) {
    increment(`status:${classify(entry)}`);
    for (const format of entry.available_as ?? []) increment(`format:${format}`);
    if (entry.is_free) increment("free");
  }
  for (const node of document.querySelectorAll("[data-count]")) {
    node.textContent = `(${counts.get(node.dataset.count) ?? 0})`;
  }
}

// ---------- events ----------

function checkedValues(name) {
  return [...document.querySelectorAll(`input[name="${name}"]:checked`)].map((box) => box.value);
}

function wireFilters() {
  document.getElementById("search-input").addEventListener("input", (event) => {
    filters = { ...filters, q: event.target.value, page: 1 };
    render();
  });

  document.getElementById("filter-panel").addEventListener("change", () => {
    const statusKeys = STATUSES.map((status) => status.key);
    filters = {
      ...filters,
      statuses: checkedValues("status").filter((value) => statusKeys.includes(value)),
      formats: checkedValues("format").filter((value) => FORMATS.includes(value)),
      taxon: checkedValues("taxon"),
      habitat: checkedValues("habitat"),
      freeOnly: document.getElementById("cost-free").checked,
      page: 1,
    };
    render();
  });

  document.getElementById("sort-select").addEventListener("change", (event) => {
    filters = { ...filters, sort: event.target.value, page: 1 };
    render();
  });

  document.getElementById("reset-filters").addEventListener("click", resetFilters);
  document.getElementById("empty-reset").addEventListener("click", resetFilters);

  document.getElementById("active-filter-list").addEventListener("click", (event) => {
    const button = event.target.closest(".filter-chip");
    if (!button) return;
    const { kind, value } = button.dataset;
    const next = { ...filters, page: 1 };
    if (kind === "q") next.q = "";
    if (kind === "status") next.statuses = filters.statuses.filter((key) => key !== value);
    if (kind === "format") next.formats = filters.formats.filter((format) => format !== value);
    if (FACETS.some((facet) => facet.key === kind)) {
      next[kind] = filters[kind].filter((label) => label !== value);
    }
    if (kind === "free") next.freeOnly = false;
    filters = next;
    render();
  });

  document.getElementById("pagination").addEventListener("click", (event) => {
    const link = event.target.closest("a[data-page]");
    if (!link) return;
    event.preventDefault();
    filters = { ...filters, page: Number(link.dataset.page) };
    render();
    document.getElementById("results-count").focus();
  });

  document.getElementById("results-list").addEventListener("click", (event) => {
    const badge = event.target.closest(".tag-badge");
    if (!badge) return;
    const { facet, tag } = badge.dataset;
    if (!FACETS.some((item) => item.key === facet)) return;
    const selected = filters[facet];
    filters = {
      ...filters,
      [facet]: selected.includes(tag)
        ? selected.filter((label) => label !== tag)
        : [...selected, tag],
      page: 1,
    };
    render();
  });
  document.getElementById("export-button").addEventListener("click", downloadCsv);
}

function wireFilterToggle() {
  const button = document.getElementById("filter-toggle");
  const panel = document.getElementById("filter-panel");
  const setPanelOpen = (open) => {
    panel.classList.toggle("is-open", open);
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Hide filters" : "Show filters";
  };
  button.addEventListener("click", () => {
    setPanelOpen(!panel.classList.contains("is-open"));
  });
  window.matchMedia(MOBILE_QUERY).addEventListener("change", (event) => {
    if (!event.matches) setPanelOpen(false);
  });
}

function downloadCsv() {
  const blob = new Blob(["\ufeff", toCsv(currentMatches)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = make("a");
  link.href = url;
  link.download = `id-resource-signpost-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------- theme ----------

function wireTheme() {
  const root = document.documentElement;
  const button = document.getElementById("theme-toggle");
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  let memoryOverride = null;

  const stored = () => {
    try {
      return window.localStorage.getItem(THEME_KEY);
    } catch {
      return memoryOverride;
    }
  };

  const apply = () => {
    const choice = stored();
    if (choice === "light" || choice === "dark") root.setAttribute("data-theme", choice);
    else root.removeAttribute("data-theme");
    button.setAttribute("aria-pressed", String(effectiveTheme(choice, media.matches) === "dark"));
  };

  button.addEventListener("click", () => {
    const next = nextOverride(stored(), media.matches);
    memoryOverride = next;
    try {
      if (next) window.localStorage.setItem(THEME_KEY, next);
      else window.localStorage.removeItem(THEME_KEY);
    } catch {
      // Keep the override in memory when storage is unavailable.
    }
    apply();
  });
  media.addEventListener("change", apply);
  apply();
}

// ---------- start ----------

async function loadCatalogue(signal) {
  let lastError = null;
  for (const url of DATA_URLS) {
    try {
      const response = await fetch(url, { signal });
      if (!response.ok) throw new Error(`HTTP ${response.status} for ${url}`);
      const data = await response.json();
      if (signal.aborted) throw new Error("timed out after 15 seconds");
      return data;
    } catch (error) {
      lastError = error;
      if (signal.aborted) break;
    }
  }
  if (signal.aborted) throw new Error("timed out after 15 seconds");
  throw lastError ?? new Error("No catalogue data found");
}

function loadCatalogueWithTimeout() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), CATALOGUE_TIMEOUT_MS);
  return loadCatalogue(controller.signal).finally(() => clearTimeout(timer));
}
async function loadTaxonomy() {
  for (const url of TAXONOMY_URLS) {
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`HTTP ${response.status} for ${url}`);
      const data = await response.json();
      if (!data || !Array.isArray(data.tags)) throw new Error(`Invalid taxonomy at ${url}`);
      return data;
    } catch {
      // Try the next candidate. The page works without a Taxonomy.
    }
  }
  return null;
}
function tagFacetMap(groups) {
  const map = new Map();
  for (const facet of FACETS) {
    for (const label of groups[facet.key]) map.set(label, facet.key);
  }
  return map;
}

function showError(error) {
  document.getElementById("error-message").textContent =
    `Could not load the catalogue (${error.message}). Check your connection, then try again.`;
  document.getElementById("error-summary").hidden = false;
  document.getElementById("loading-panel").hidden = true;
  const resultsCount = document.getElementById("results-count");
  resultsCount.classList.remove("govuk-visually-hidden");
  resultsCount.textContent = "No guides loaded";
  document.getElementById("results-list").hidden = true;
}

async function loadAndRenderCatalogue() {
  document.getElementById("error-summary").hidden = true;
  document.getElementById("loading-panel").hidden = false;
  const resultsCount = document.getElementById("results-count");
  resultsCount.classList.add("govuk-visually-hidden");
  resultsCount.textContent = "Loading guides";
  let loadedEntries;
  try {
    loadedEntries = await loadCatalogueWithTimeout();
  } catch (error) {
    showError(error);
    return;
  }
  entries = loadedEntries;
  catalogueLoaded = true;
  if (taxonomyLoaded) filters = pruneFacetFilters(filters, taxonomy);
  renderCounts();
  render();
}

async function start() {
  wireTheme();
  wireFilterToggle();
  wireFilters();
  syncControls();
  document.getElementById("retry-load").addEventListener("click", () => {
    void loadAndRenderCatalogue();
    document.getElementById("results-count").focus();
  });
  loadTaxonomy().then((taxonomyData) => {
    taxonomy = taxonomyGroups(taxonomyData);
    taxonomyByTag = tagFacetMap(taxonomy);
    taxonomyLoaded = true;
    renderTaxonomy();
    if (catalogueLoaded) {
      filters = pruneFacetFilters(filters, taxonomy);
      render();
    }
  });
  await loadAndRenderCatalogue();
}

start();
