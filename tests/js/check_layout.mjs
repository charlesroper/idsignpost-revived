#!/usr/bin/env node
// Headless Chromium layout & interaction check (320x568 reflow floor, mobile
// 390x844 and desktop 1280x800).
// Resolves CHROME_PATH -> PRoot-safe Chromium 153 cache -> Playwright default -> system Chromium.
import assert from "node:assert/strict";
import { accessSync, constants, existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const WEB_DIR = path.join(REPO_ROOT, "src", "idsignpost", "web");
const LOCAL_PLAYWRIGHT = path.join(WEB_DIR, "node_modules", "playwright-core");

function readBrowsersConfig() {
  try {
    const configHome =
      process.env.AGENT_CONFIG_HOME ||
      (process.env.XDG_CONFIG_HOME
        ? path.join(process.env.XDG_CONFIG_HOME, "agent")
        : path.join(os.homedir(), ".config", "agent"));
    const file = path.join(configHome, "browsers.json");
    if (!existsSync(file)) return null;
    return JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return null;
  }
}

async function loadChromium() {
  if (existsSync(LOCAL_PLAYWRIGHT)) {
    const requireFromWeb = createRequire(path.join(WEB_DIR, "package.json"));
    return requireFromWeb("playwright-core").chromium;
  }
  const corePath = readBrowsersConfig()?.playwrightCorePath;
  if (corePath && existsSync(corePath)) {
    const mod = await import(pathToFileURL(corePath).href);
    return mod.chromium;
  }
  throw new Error("playwright-core is not installed locally or in browsers.json");
}

const chromium = await loadChromium();
const LAYOUT_TAXONOMY = {
  version: 1,
  provenance: { taxon: "layout fixture", habitat: "layout fixture" },
  tags: [
    { label: "Birds", facet: "taxon", description: "Birds", standard_ref: "layout fixture" },
    { label: "Beetles", facet: "taxon", description: "Beetles", standard_ref: "layout fixture" },
    {
      label: "Broadleaved woodland",
      facet: "habitat",
      description: "Woodland",
      standard_ref: "layout fixture",
    },
    {
      label: "Standing water",
      facet: "habitat",
      description: "Water",
      standard_ref: "layout fixture",
    },
  ],
};
let layoutCatalogue = null;
function layoutCatalogueJson() {
  if (!layoutCatalogue) {
    layoutCatalogue = JSON.parse(readFileSync(path.join(REPO_ROOT, "idsignpost.json"), "utf8"));
    layoutCatalogue.forEach((entry, index) => {
      entry.tags =
        index % 2 === 0
          ? ["Birds", "Broadleaved woodland"]
          : ["Beetles", "Standing water"];
    });
  }
  return JSON.stringify(layoutCatalogue);
}

const CONTENT_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

function isExecutable(file) {
  try {
    if (!file || !statSync(file).isFile()) return false;
    accessSync(file, constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

function findChromiumExecutable() {
  if (process.env.CHROME_PATH && isExecutable(process.env.CHROME_PATH)) {
    return process.env.CHROME_PATH;
  }
  const hostExe = readBrowsersConfig()?.engines?.chromium?.executablePath;
  if (hostExe && isExecutable(hostExe)) {
    return hostExe;
  }
  const cacheDir =
    process.env.PLAYWRIGHT_BROWSERS_PATH || path.join(os.homedir(), ".cache", "ms-playwright");
  const preferredRoot = path.join(cacheDir, "chromium_headless_shell-1243");
  if (existsSync(preferredRoot)) {
    for (const child of readdirSync(preferredRoot, { withFileTypes: true })) {
      if (!child.isDirectory()) continue;
      for (const bin of ["chrome-headless-shell", "chrome-headless-shell.exe"]) {
        const candidate = path.join(preferredRoot, child.name, bin);
        if (isExecutable(candidate)) return candidate;
      }
    }
  }
  const pwDefault = chromium.executablePath();
  if (isExecutable(pwDefault)) return pwDefault;
  for (const cmd of ["chromium", "chromium-browser", "google-chrome"]) {
    for (const dir of (process.env.PATH || "").split(path.delimiter)) {
      const candidate = path.join(dir, cmd);
      if (isExecutable(candidate)) return candidate;
    }
  }
  return null;
}

function startStaticServer() {
  return http.createServer((req, res) => {
    const cleanPath = (req.url || "/").split("?")[0];
    const rel = cleanPath === "/" ? "index.html" : cleanPath.replace(/^\/+/, "");
    if (rel === "taxonomy.json") {
      res.writeHead(200, { "Content-Type": CONTENT_TYPES[".json"] });
      res.end(JSON.stringify(LAYOUT_TAXONOMY));
      return;
    }
    if (rel === "idsignpost.json") {
      res.writeHead(200, { "Content-Type": CONTENT_TYPES[".json"] });
      res.end(layoutCatalogueJson());
      return;
    }
    const target = path.join(WEB_DIR, rel);
    if (!existsSync(target) || !statSync(target).isFile()) {
      res.writeHead(404);
      res.end("Not found");
      return;
    }
    const ext = path.extname(target);
    res.writeHead(200, { "Content-Type": CONTENT_TYPES[ext] || "application/octet-stream" });
    res.end(readFileSync(target));
  });
}

async function waitForCatalogue(page) {
  await page.waitForFunction(
    () => (document.getElementById("results-count")?.textContent || "").includes("Showing 1 to 25"),
    { timeout: 10000 },
  );
}

async function checkViewport(browser, baseUrl, viewport, isMobile) {
  const context = await browser.newContext({ viewport, reducedMotion: "reduce" });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));

  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);

  const metrics = await page.evaluate(() => {
    const doc = document.documentElement;
    const header = document.querySelector(".site-header").getBoundingClientRect();
    const title = document.querySelector(".brand__title").getBoundingClientRect();
    const titleNode = document.querySelector(".brand__title");
    const titleLineHeight = parseFloat(getComputedStyle(titleNode).lineHeight);
    const toggle = document.getElementById("theme-toggle").getBoundingClientRect();
    return {
      scrollWidth: doc.scrollWidth,
      innerWidth: window.innerWidth,
      headerTop: header.top,
      headerRight: header.right,
      titleRight: title.right,
      titleHeight: title.height,
      titleLineHeight,
      toggleTop: toggle.top,
      toggleLeft: toggle.left,
      toggleRight: toggle.right,
      toggleWidth: toggle.width,
      toggleHeight: toggle.height,
    };
  });

  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  assert.ok(
    metrics.scrollWidth <= metrics.innerWidth,
    `Horizontal overflow at ${viewport.width}px: ${metrics.scrollWidth} > ${metrics.innerWidth}`,
  );
  assert.ok(metrics.toggleWidth >= 44 && metrics.toggleHeight >= 44, "Theme toggle < 44x44");
  assert.ok(metrics.toggleTop - metrics.headerTop <= 16, "Theme toggle is not at top of header");
  assert.ok(
    metrics.toggleLeft >= metrics.titleRight - 2 || metrics.toggleRight <= metrics.headerRight,
    "Theme toggle collides with title",
  );
  assert.ok(
    metrics.titleHeight <= metrics.titleLineHeight * 1.4,
    `Brand title wrapped onto multiple lines (height ${metrics.titleHeight} > 1.4 * ${metrics.titleLineHeight})`,
  );

  // Check two-state theme toggle updates DOM and contrast surface colour cleanly
  const initialBg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  await page.click("#theme-toggle");
  const toggled = await page.evaluate(() => ({
    theme: document.documentElement.getAttribute("data-theme"),
    pressed: document.getElementById("theme-toggle").getAttribute("aria-pressed"),
    bg: getComputedStyle(document.body).backgroundColor,
    bodyColor: getComputedStyle(document.body).color,
    countColor: getComputedStyle(document.getElementById("results-count")).color,
  }));
  assert.ok(toggled.theme === "dark" || toggled.theme === "light");
  assert.notEqual(toggled.bg, initialBg, "Theme toggle did not change body backgroundColor");
  if (toggled.theme === "dark") {
    assert.equal(
      toggled.countColor,
      toggled.bodyColor,
      `Dark-mode .govuk-body text kept default colour ${toggled.countColor} instead of ${toggled.bodyColor}`,
    );
  }
  await page.click("#theme-toggle");

  // Expand first Details disclosure & measure touch spacing, focus contrast, card span, and font size
  const firstCard = page.locator("#results-list .entry-card").first();
  const detailsToggle = firstCard.locator(".row-details summary");
  await detailsToggle.click();
  assert.equal(await firstCard.locator(".row-details").getAttribute("open"), "");
  const focusSummaryBg = await detailsToggle.evaluate((el) => {
    el.focus();
    return getComputedStyle(el).backgroundColor;
  });
  assert.equal(
    focusSummaryBg,
    "rgba(0, 0, 0, 0)",
    `Details summary focus background should stay transparent, got ${focusSummaryBg}`,
  );
  for (const selector of [".entry-actions__link", ".site-footer a"]) {
    const focusLinkBg = await page.locator(selector).first().evaluate((el) => {
      el.focus();
      return getComputedStyle(el).backgroundColor;
    });
    assert.equal(
      focusLinkBg,
      "rgba(0, 0, 0, 0)",
      `${selector} focus background should stay transparent, got ${focusLinkBg}`,
    );
  }

  const paginationBg = await page.evaluate(() => {
    const li = document.querySelector(".govuk-pagination__item--current");
    return li ? getComputedStyle(li).backgroundColor : null;
  });
  assert.equal(
    paginationBg,
    "rgba(0, 0, 0, 0)",
    `Current pagination item li background should be transparent, got ${paginationBg}`,
  );

  const cardMetrics = await firstCard.evaluate((card) => {
    const cardRect = card.getBoundingClientRect();
    const titleRect = card.querySelector(".entry-card__title").getBoundingClientRect();
    const actionsRect = card.querySelector(".entry-actions").getBoundingClientRect();
    const metaRects = [...card.querySelectorAll(".entry-meta__item")].map((item) =>
      item.getBoundingClientRect(),
    );
    const actionLinks = [...card.querySelectorAll(".entry-actions a")].map((link) =>
      link.getBoundingClientRect(),
    );
    const toggle = card.querySelector(".row-details summary");
    const toggleRect = toggle.getBoundingClientRect();
    const detailsBody = card.querySelector(".row-details__body");
    const detailsRect = detailsBody.getBoundingClientRect();
    const metaValue = card.querySelector(".entry-meta__value");
    const dd = card.querySelector(".details-list dd");
    return {
      cardLeft: cardRect.left,
      cardRight: cardRect.right,
      cardWidth: cardRect.width,
      titleWidth: titleRect.width,
      actionsBottom: actionsRect.bottom,
      metaTops: metaRects.map((rect) => rect.top),
      metaRightMax: Math.max(...metaRects.map((rect) => rect.right)),
      actionLinks,
      toggleHeight: toggleRect.height,
      toggleTop: toggleRect.top,
      detailsTop: detailsRect.top,
      detailsWidth: detailsRect.width,
      metaFontSize: getComputedStyle(metaValue).fontSize,
      toggleFontSize: getComputedStyle(toggle).fontSize,
      detailsFontSize: getComputedStyle(dd).fontSize,
    };
  });

  assert.equal(
    cardMetrics.toggleFontSize,
    cardMetrics.metaFontSize,
    `Details toggle font size ${cardMetrics.toggleFontSize} != meta ${cardMetrics.metaFontSize}`,
  );
  assert.equal(
    cardMetrics.detailsFontSize,
    cardMetrics.metaFontSize,
    `Details body font size ${cardMetrics.detailsFontSize} != meta ${cardMetrics.metaFontSize}`,
  );
  assert.ok(
    cardMetrics.metaRightMax <= cardMetrics.cardRight + 1,
    `Card metadata overflowed card (${cardMetrics.metaRightMax} > ${cardMetrics.cardRight})`,
  );
  assert.ok(
    cardMetrics.titleWidth >= cardMetrics.cardWidth * 0.8,
    `Card title did not span card width (${cardMetrics.titleWidth} vs ${cardMetrics.cardWidth})`,
  );
  assert.ok(
    cardMetrics.toggleHeight >= 44,
    `Details toggle target < 44px (${cardMetrics.toggleHeight})`,
  );
  assert.ok(
    cardMetrics.toggleTop - cardMetrics.actionsBottom >= 10,
    `Details toggle too close to actions (${cardMetrics.toggleTop - cardMetrics.actionsBottom}px)`,
  );
  for (let i = 1; i < cardMetrics.actionLinks.length; i += 1) {
    const prev = cardMetrics.actionLinks[i - 1];
    const curr = cardMetrics.actionLinks[i];
    if (curr.top >= prev.bottom - 1) {
      assert.ok(
        curr.top - prev.bottom >= 10,
        `Wrapped action links too close vertically (${curr.top - prev.bottom}px)`,
      );
    }
  }
  for (const linkRect of cardMetrics.actionLinks) {
    assert.ok(linkRect.height >= 44, `Action link target < 44px (${linkRect.height})`);
    assert.ok(
      linkRect.right <= cardMetrics.cardRight + 1,
      `Action link overflowed card (${linkRect.right} > ${cardMetrics.cardRight})`,
    );
  }
  const blankTargetCount = await page.evaluate(
    () => document.querySelectorAll('a[target="_blank"]').length,
  );
  assert.equal(blankTargetCount, 0, 'External links should open in the same tab (no target="_blank")');
  assert.ok(
    cardMetrics.detailsTop > cardMetrics.toggleTop,
    `Expanded details (${cardMetrics.detailsTop}) should appear below toggle (${cardMetrics.toggleTop})`,
  );
  assert.ok(
    cardMetrics.detailsWidth >= cardMetrics.cardWidth * 0.78,
    `Details body too narrow (${cardMetrics.detailsWidth} vs card ${cardMetrics.cardWidth})`,
  );
  if (!isMobile) {
    const distinctTops = new Set(cardMetrics.metaTops.map((top) => Math.round(top)));
    assert.equal(
      distinctTops.size,
      1,
      `Desktop metadata columns should align on one row, got tops: ${[...distinctTops]}`,
    );
  }

  const fontSizes = await page.evaluate(() => {
    const px = (selector) => {
      const node = document.querySelector(selector);
      return node ? parseFloat(getComputedStyle(node).fontSize) : null;
    };
    const lh = (selector) => {
      const node = document.querySelector(selector);
      return node ? getComputedStyle(node).lineHeight : null;
    };
    const introParagraphs = [...document.querySelectorAll("main > p.intro")].map((node) => {
      const style = getComputedStyle(node);
      return {
        fontSize: style.fontSize,
        lineHeight: style.lineHeight,
        maxWidth: style.maxWidth,
      };
    });
    const topDetails = document.querySelector("main > .govuk-details > summary");
    return {
      body: px("#results-count"),
      searchInput: px("#search-input"),
      sortSelect: px("#sort-select"),
      checkboxLabel: px(".govuk-checkboxes__label"),
      metaValue: px(".entry-meta__value"),
      cardTitle: px(".entry-card__title"),
      actionLink: px(".entry-actions__link"),
      activeFiltersHeading: px(".active-filters__heading"),
      footerHeading: px(".site-footer h2"),
      hint: px(".govuk-hint"),
      metaTerm: px(".entry-meta__term"),
      statusTag: px(".status-tag"),
      tagBadge: px(".tag-badge"),
      facetSummary: px("#taxon-facet .govuk-details__summary"),
      subtitle: px(".brand__subtitle"),
      footerAbout: px(".footer-about"),
      introParagraphs,
      topDetailsHeight: topDetails ? topDetails.getBoundingClientRect().height : null,
      lineHeights: {
        body: lh("#results-count"),
        metaValue: lh(".entry-meta__value"),
        actionLink: lh(".entry-actions__link"),
        detailsDd: lh(".details-list dd"),
        hint: lh(".govuk-hint"),
        metaTerm: lh(".entry-meta__term"),
        footerAbout: lh(".footer-about"),
        footerLink: lh(".footer-links .govuk-link"),
      },
    };
  });
  assert.equal(fontSizes.introParagraphs.length, 1, "Expected one opening .intro paragraph");
  assert.ok(
    fontSizes.topDetailsHeight !== null && fontSizes.topDetailsHeight >= 44,
    `Top details summary target < 44px (${fontSizes.topDetailsHeight})`,
  );
  await page.click("main > .govuk-details > summary");
  const statusHelpRows = await page.evaluate(() =>
    [...document.querySelectorAll(".status-help > div")].map((row) => {
      const dt = row.querySelector("dt").getBoundingClientRect();
      const dd = row.querySelector("dd").getBoundingClientRect();
      return {
        dtLeft: Math.round(dt.left),
        dtBottom: Math.round(dt.bottom),
        ddLeft: Math.round(dd.left),
        ddTop: Math.round(dd.top),
      };
    }),
  );
  assert.equal(statusHelpRows.length, 6, "Expected six status-help rows");
  if (viewport.width <= 640) {
    for (const row of statusHelpRows) {
      assert.ok(
        row.ddTop >= row.dtBottom - 1,
        `Status help dd (${row.ddTop}) must drop below dt (${row.dtBottom}) on narrow viewports`,
      );
    }
  } else {
    const ddLefts = new Set(statusHelpRows.map((row) => row.ddLeft));
    assert.equal(
      ddLefts.size,
      1,
      `Status help dd columns should align on desktop/tablet, got lefts: ${[...ddLefts]}`,
    );
  }
  await page.click("main > .govuk-details > summary");
  assert.equal(fontSizes.lineHeights.metaValue, fontSizes.lineHeights.body);
  assert.equal(fontSizes.lineHeights.actionLink, fontSizes.lineHeights.body);
  assert.equal(fontSizes.lineHeights.detailsDd, fontSizes.lineHeights.body);
  assert.equal(fontSizes.lineHeights.hint, fontSizes.lineHeights.footerAbout);
  assert.equal(fontSizes.lineHeights.metaTerm, fontSizes.lineHeights.footerAbout);
  assert.equal(fontSizes.lineHeights.footerLink, fontSizes.lineHeights.footerAbout);
  assert.ok(
    fontSizes.cardTitle !== null && fontSizes.cardTitle >= 24,
    `Card title font size ${fontSizes.cardTitle}px is below 24px GOV.UK medium heading scale`,
  );
  for (const key of [
    "body",
    "searchInput",
    "sortSelect",
    "checkboxLabel",
    "metaValue",
    "actionLink",
    "activeFiltersHeading",
    "footerHeading",
  ]) {
    assert.ok(
      fontSizes[key] !== null && fontSizes[key] >= 19,
      `Primary font size ${key}=${fontSizes[key]}px is below 19px GOV.UK minimum`,
    );
  }
  for (const key of ["hint", "metaTerm", "statusTag", "tagBadge", "facetSummary", "subtitle", "footerAbout"]) {
    assert.ok(
      fontSizes[key] !== null && fontSizes[key] >= 16,
      `Secondary font size ${key}=${fontSizes[key]}px is below 16px floor`,
    );
  }

  const fontFamilies = await page.evaluate(() => {
    const pick = (selector) => {
      const node = document.querySelector(selector);
      return node ? getComputedStyle(node).fontFamily : null;
    };
    return {
      body: pick("body"),
      actionLink: pick(".entry-actions__link"),
      detailsSummary: pick(".row-details summary"),
      footerLink: pick(".footer-links a"),
      paginationLink: pick(".govuk-pagination__link"),
      skipLink: pick(".govuk-skip-link"),
      insetText: pick(".govuk-inset-text"),
    };
  });
  for (const [key, family] of Object.entries(fontFamilies)) {
    if (family === null) continue;
    assert.ok(
      family.includes("Alegreya Sans"),
      `Expected Alegreya Sans on ${key}, got ${family}`,
    );
  }

  if (isMobile) {
    await page.click("#filter-toggle");
    assert.equal(await page.getAttribute("#filter-toggle", "aria-expanded"), "true");
    assert.ok(await page.locator("#filter-panel").isVisible(), "Mobile filter panel did not open");
  }

  await context.close();
}

async function checkReloadScroll(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 720 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  await page.evaluate(() => window.scrollTo(0, 1500));
  await page.waitForTimeout(100);
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  await page.waitForTimeout(200);
  const { scrollY, maxScroll } = await page.evaluate(() => ({
    scrollY: Math.round(window.scrollY),
    maxScroll: document.documentElement.scrollHeight - window.innerHeight,
  }));
  assert.ok(
    scrollY < maxScroll - 1000,
    `Reload jumped to bottom of page (scrollY=${scrollY}, maxScroll=${maxScroll})`,
  );
  await context.close();
}

async function openAndReadDetailRows(card) {
  if ((await card.locator(".row-details").getAttribute("open")) === null) {
    await card.locator(".row-details summary").click();
  }
  return card.evaluate((el) =>
    [...el.querySelectorAll(".details-list dt")].map((dt) => {
      const dd = dt.nextElementSibling;
      const anchor = dd ? dd.querySelector("a.govuk-link") : null;
      return {
        label: dt.textContent.trim(),
        href: anchor ? anchor.getAttribute("href") : null,
      };
    }),
  );
}

async function assertBadgeFitsCard(card, selector, label) {
  const { badgeRight, cardRight } = await card.evaluate((el, sel) => {
    const badge = el.querySelector(sel);
    return {
      badgeRight: badge ? badge.getBoundingClientRect().right : null,
      cardRight: el.getBoundingClientRect().right,
    };
  }, selector);
  assert.ok(
    badgeRight !== null && badgeRight <= cardRight + 1,
    `Status pill overflowed card (${label}: ${badgeRight} > ${cardRight})`,
  );
}

async function checkAlternativeDetails(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  await page.goto(`${baseUrl}?status=alternative`, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  const firstCard = page.locator("#results-list .entry-card").first();
  const altLink = firstCard.locator(".entry-actions__link").first();
  const altHref = await altLink.getAttribute("href");
  const altDomain = altHref ? new URL(altHref).hostname.replace(/^www\./, "") : "";
  assert.ok(altDomain, "Alternative link should have a domain");
  assert.ok(
    !(await altLink.textContent()).includes(`(${altDomain})`),
    "Domain in brackets must not be inside the alternative hyperlink",
  );
  assert.ok(
    (await firstCard.locator(".entry-actions").textContent()).includes(`(${altDomain})`),
    "Domain in brackets should follow the alternative link",
  );
  const detailRows = await openAndReadDetailRows(firstCard);
  const origIndex = detailRows.findIndex((r) => r.label === "Original URL");
  const altIndex = detailRows.findIndex((r) => r.label === "Alternative URL");
  assert.ok(origIndex !== -1 && altIndex !== -1, "Missing Original URL or Alternative URL row");
  assert.ok(origIndex < altIndex, `Original URL (${origIndex}) must precede Alternative URL (${altIndex})`);
  assert.ok(detailRows[origIndex].href?.startsWith("http"), "Original URL must be a clickable link");
  assert.ok(detailRows[altIndex].href?.startsWith("http"), "Alternative URL must be a clickable link");
  await context.close();
}

async function checkArchiveOnlyDetails(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  await page.goto(`${baseUrl}?status=archive-only`, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  const firstCard = page.locator("#results-list .entry-card").first();
  const statusBadge = firstCard.locator(".status-tag--archive-only");
  assert.equal((await statusBadge.textContent()).trim(), "Internet Archive");
  await assertBadgeFitsCard(firstCard, ".status-tag--archive-only", "390px");
  const actionTexts = await firstCard.locator(".entry-actions__link").allTextContents();
  assert.ok(
    actionTexts.some((text) => text.startsWith("Open Internet Archive snapshot")),
    `Expected Wayback snapshot link, got ${JSON.stringify(actionTexts)}`,
  );
  assert.ok(
    !actionTexts.some((text) => text.startsWith("Open resource") || text.startsWith("Open alternative")),
    `Archive-only card should not show live or alternative primary link: ${JSON.stringify(actionTexts)}`,
  );
  const detailRows = await openAndReadDetailRows(firstCard);
  const origRow = detailRows.find((r) => r.label === "Original URL");
  assert.ok(origRow?.href?.startsWith("http"), "Archive-only details must show clickable Original URL");
  assert.equal(
    detailRows.some((r) => r.label === "Alternative URL"),
    false,
    "Archive-only card should not show Alternative URL",
  );
  await context.close();
}

async function checkTaxonomyFacets(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  await page.click("main > .govuk-details > summary");
  await page.click("#filter-toggle");
  const taxonGroup = page.locator("#taxon-facet");
  const habitatGroup = page.locator("#habitat-facet");
  assert.ok(await taxonGroup.isVisible(), "Taxon group facet did not render");
  assert.ok(await habitatGroup.isVisible(), "Habitat facet did not render");
  assert.equal(await taxonGroup.getAttribute("open"), null, "Taxon group should start collapsed");
  const summaryBox = await taxonGroup.locator("summary").boundingBox();
  assert.ok(summaryBox && summaryBox.height >= 44, "Taxon group summary target < 44px");
  await taxonGroup.locator("summary").click();
  assert.equal(await taxonGroup.getAttribute("open"), "");
  const taxonBoxes = taxonGroup.locator('input[name="taxon"]');
  assert.equal(await taxonBoxes.count(), 2, "Expected two Taxon group options");
  assert.match((await taxonGroup.locator(".count").first().textContent()).trim(), /^\(\d+\)$/);
  const badgeMetrics = await page.evaluate(() =>
    [...document.querySelectorAll(".tag-badge")].map((badge) => {
      const rect = badge.getBoundingClientRect();
      const card = badge.closest(".entry-card").getBoundingClientRect();
      const row = badge.closest(".entry-tags");
      const rowGap = parseFloat(getComputedStyle(row).rowGap);
      return { height: rect.height, right: rect.right, cardRight: card.right, rowGap };
    }),
  );
  assert.ok(badgeMetrics.length > 0, "Expected Tag badges on guide cards");
  for (const badge of badgeMetrics) {
    assert.ok(badge.height >= 32, `Tag badge target < 32px (${badge.height})`);
    assert.ok(badge.rowGap >= 10, `Tag badge row gap < 10px (${badge.rowGap})`);
    assert.ok(badge.right <= badge.cardRight + 1, "Tag badge overflowed its card");
  }
  const firstBox = taxonBoxes.first();
  const taxonLabel = await firstBox.getAttribute("value");
  await firstBox.check();
  await page.waitForFunction(() => window.location.search.includes("taxon="));
  assert.deepEqual(
    await page.evaluate(() => new URLSearchParams(window.location.search).getAll("taxon")),
    [taxonLabel],
  );
  assert.equal(await page.locator('#active-filter-list .filter-chip[data-kind="taxon"]').count(), 1);
  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  assert.deepEqual(
    await page.evaluate(() => new URLSearchParams(window.location.search).getAll("taxon")),
    [taxonLabel],
    "Session storage should restore the Taxon filter",
  );
  assert.equal(
    await page.evaluate(
      (value) =>
        [...document.querySelectorAll('input[name="taxon"]')].find((box) => box.value === value)
          ?.checked,
      taxonLabel,
    ),
    true,
  );
  if (!(await page.locator("#filter-panel").isVisible())) await page.click("#filter-toggle");
  await page.click("#reset-filters");
  assert.equal(await page.evaluate(() => window.location.search), "");
  assert.equal(
    await page.evaluate(() => sessionStorage.getItem("idsignpost-filters")),
    null,
    "Reset should clear session storage",
  );
  const firstBadge = page.locator("#results-list .tag-badge").first();
  const badgeLabel = (await firstBadge.textContent()).trim();
  await firstBadge.click();
  await page.waitForFunction(
    () => window.location.search.includes("taxon=") || window.location.search.includes("habitat="),
  );
  assert.deepEqual(
    await page.evaluate(() => new URLSearchParams(window.location.search).getAll("taxon")),
    [badgeLabel],
    "Card Tag badge should toggle the matching Taxon group filter",
  );
  assert.equal(
    await page.locator("#results-list .tag-badge").first().getAttribute("aria-pressed"),
    "true",
  );
  await page.click('#active-filter-list .filter-chip[data-kind="taxon"]');
  assert.equal(await page.evaluate(() => window.location.search), "");
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}
async function checkUnavailableTaxonomy(browser, baseUrl, response) {
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  await page.route("**/taxonomy.json", (route) => route.fulfill(response));
  await page.goto(`${baseUrl}?taxon=Birds`, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  await page.waitForFunction(() => window.location.search === "");
  assert.equal(await page.locator("#taxon-facet").isVisible(), false);
  assert.equal(await page.locator("#habitat-facet").isVisible(), false);
  assert.equal(await page.locator("#results-list .tag-badge").count(), 0);
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}
async function checkTaxonomyFallbacks(browser, baseUrl) {
  await checkUnavailableTaxonomy(browser, baseUrl, {
    status: 404,
    contentType: "text/plain",
    body: "Not found",
  });
  await checkUnavailableTaxonomy(browser, baseUrl, {
    status: 200,
    contentType: "application/json",
    body: "{not json",
  });
}
async function checkReflowFloor(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 320, height: 568 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  await page.goto(`${baseUrl}?status=archive-only`, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);
  await page.click("main > .govuk-details > summary");
  await page.click("#filter-toggle");
  await page.click("#taxon-facet summary");
  await page.click("#habitat-facet summary");
  const { scrollWidth, innerWidth } = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  assert.ok(scrollWidth <= innerWidth, `Horizontal overflow at 320px: ${scrollWidth} > ${innerWidth}`);
  await assertBadgeFitsCard(
    page.locator("#results-list .entry-card").first(),
    ".status-tag--archive-only",
    "320px",
  );
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}
async function checkPagination(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));

  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await waitForCatalogue(page);

  // Multi-page view: pagination is visible and ellipses align vertically with current page item
  assert.equal(await page.locator("#pagination").isVisible(), true);
  const alignment = await page.evaluate(() => {
    const current = document.querySelector(".govuk-pagination__item--current");
    const ellipses = document.querySelector(".govuk-pagination__item--ellipses");
    if (!current || !ellipses) return null;
    const cRect = current.getBoundingClientRect();
    const eRect = ellipses.getBoundingClientRect();
    return {
      currentCenterY: (cRect.top + cRect.bottom) / 2,
      ellipsesCenterY: (eRect.top + eRect.bottom) / 2,
    };
  });
  assert.ok(alignment, "Expected current page item and ellipses on page 1");
  assert.ok(
    Math.abs(alignment.currentCenterY - alignment.ellipsesCenterY) <= 2,
    `Pagination ellipses (${alignment.ellipsesCenterY}) misaligned with current item (${alignment.currentCenterY})`,
  );

  // Narrowing to <= 1 page hides pagination and clears stale multi-page controls
  await page.fill("#search-input", "Pennine");
  await page.waitForFunction(
    () => !(document.getElementById("results-count")?.textContent || "").includes("to 25"),
    { timeout: 5000 },
  );
  assert.equal(
    await page.locator("#pagination").isVisible(),
    false,
    "Pagination must be hidden when results fit on a single page",
  );
  const singlePageDom = await page.evaluate(() => ({
    listItems: document.getElementById("pagination-list")?.children.length ?? -1,
    prevHidden: document.getElementById("page-prev")?.hidden,
    nextHidden: document.getElementById("page-next")?.hidden,
  }));
  assert.equal(singlePageDom.listItems, 0, "Stale page items should be cleared on single-page results");
  assert.equal(singlePageDom.prevHidden, true);
  assert.equal(singlePageDom.nextHidden, true);

  // Zero results hides both results list and pagination
  await page.fill("#search-input", "zzzznonexistentquery");
  await page.waitForFunction(
    () => (document.getElementById("results-count")?.textContent || "").includes("No guides found"),
    { timeout: 5000 },
  );
  assert.equal(await page.locator("#results-list").isVisible(), false, "Results list must be hidden when empty");
  assert.equal(await page.locator("#pagination").isVisible(), false, "Pagination must be hidden when empty");
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}

async function checkLoadingState(browser, baseUrl, viewport) {
  const context = await browser.newContext({
    viewport,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  let releaseCatalogue;
  const gate = new Promise((resolve) => {
    releaseCatalogue = resolve;
  });
  await page.route("**/idsignpost.json", async (route) => {
    await gate;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: layoutCatalogueJson(),
    });
  });
  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  assert.ok(await page.locator("#loading-panel").isVisible(), "Loading panel should show while catalogue loads");
  assert.equal(await page.locator("#sort-control").isHidden(), true, "Sort control should stay hidden while loading");
  assert.equal(
    await page.evaluate(() => document.getElementById("results-count").classList.contains("govuk-visually-hidden")),
    true,
    "Results count should be visually hidden (but announced) while loading",
  );
  assert.equal(await page.locator("#empty-state").isHidden(), true, "Empty state must not flash before data loads");
  // Taxonomy (10 KB) renders without waiting for the catalogue (1.2 MB).
  await page.waitForFunction(
    () =>
      !document.getElementById("taxon-facet").hidden &&
      document.getElementById("results-count").textContent === "Loading guides",
    { timeout: 10000 },
  );
  releaseCatalogue();
  await waitForCatalogue(page);
  assert.equal(await page.locator("#loading-panel").isHidden(), true, "Loading panel should hide once guides render");
  assert.ok(await page.locator("#sort-control").isVisible(), "Sort control should appear once guides render");
  assert.equal(
    await page.evaluate(() => document.getElementById("results-count").classList.contains("govuk-visually-hidden")),
    false,
    "Results count should become visible once guides render",
  );
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}

async function checkCatalogueRetry(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  let failCatalogue = true;
  await page.route("**/idsignpost.json", async (route) => {
    if (failCatalogue) {
      await route.fulfill({ status: 500, contentType: "text/plain", body: "boom" });
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: layoutCatalogueJson(),
    });
  });
  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#error-summary:not([hidden])", { timeout: 10000 });
  assert.equal(await page.locator("#loading-panel").isHidden(), true, "Loading panel should hide on failure");
  assert.equal(await page.locator("#sort-control").isHidden(), true, "Sort control should stay hidden on failure");
  failCatalogue = false;
  await page.click("#retry-load");
  assert.ok(await page.locator("#loading-panel").isVisible(), "Loading panel should return while retrying");
  assert.equal(
    await page.evaluate(() => document.activeElement?.id),
    "results-count",
    "Focus should move to the status region when retrying",
  );
  await waitForCatalogue(page);
  assert.equal(await page.locator("#error-summary").isHidden(), true, "Error summary should hide after successful retry");
  assert.equal(await page.locator("#loading-panel").isHidden(), true, "Loading panel should hide after retry succeeds");
  assert.ok(await page.locator("#sort-control").isVisible(), "Sort control should appear after retry succeeds");
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}

async function checkTaxonomyAfterCatalogue(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  let releaseTaxonomy;
  const gate = new Promise((resolve) => {
    releaseTaxonomy = resolve;
  });
  await page.route("**/taxonomy.json", async (route) => {
    await gate;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(LAYOUT_TAXONOMY),
    });
  });
  await page.goto(`${baseUrl}?taxon=Nope`, { waitUntil: "domcontentloaded" });
  // Catalogue renders first: the unpruned taxon filter matches nothing yet.
  await page.waitForFunction(
    () => (document.getElementById("results-count")?.textContent || "").includes("No guides found"),
    { timeout: 10000 },
  );
  assert.equal(
    await page.locator("#taxon-facet").isHidden(),
    true,
    "Taxon facet should stay hidden until taxonomy arrives",
  );
  assert.ok(
    new URLSearchParams(await page.evaluate(() => window.location.search)).has("taxon"),
    "Facet filter should not be pruned before taxonomy arrives",
  );
  releaseTaxonomy();
  await page.waitForFunction(() => window.location.search === "", { timeout: 10000 });
  await waitForCatalogue(page);
  assert.ok(await page.locator("#taxon-facet").isVisible(), "Taxon facet should render once taxonomy arrives");
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}

async function checkCatalogueTimeout(browser, baseUrl) {
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));
  await page.route("**/idsignpost.json", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 60000));
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.goto(baseUrl, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#error-summary:not([hidden])", { timeout: 25000 });
  assert.ok(
    (await page.locator("#error-message").textContent()).includes("timed out after 15 seconds"),
    "Stalled catalogue load should surface the timeout message",
  );
  assert.equal(await page.locator("#loading-panel").isHidden(), true, "Loading panel should hide on timeout");
  assert.equal(pageErrors.length, 0, `JS errors: ${pageErrors.join("; ")}`);
  await context.close();
}

async function main() {
  const executablePath = findChromiumExecutable();
  if (!executablePath) {
    console.error("No Chromium executable found; skipping headless layout check.");
    process.exit(2);
  }
  const server = startStaticServer();
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address();
  const baseUrl = `http://127.0.0.1:${port}/`;
  const launchArgs =
    readBrowsersConfig()?.launchArgs ?? (process.platform === "linux" ? ["--no-sandbox"] : []);
  const browser = await chromium.launch({ executablePath, headless: true, args: launchArgs });
  try {
    await checkReflowFloor(browser, baseUrl);
    await checkViewport(browser, baseUrl, { width: 390, height: 844 }, true);
    await checkViewport(browser, baseUrl, { width: 768, height: 1024 }, true);
    await checkViewport(browser, baseUrl, { width: 980, height: 800 }, false);
    await checkViewport(browser, baseUrl, { width: 1280, height: 800 }, false);
    await checkReloadScroll(browser, baseUrl);
    await checkAlternativeDetails(browser, baseUrl);
    await checkArchiveOnlyDetails(browser, baseUrl);
    await checkTaxonomyFacets(browser, baseUrl);
    await checkTaxonomyFallbacks(browser, baseUrl);
    await checkLoadingState(browser, baseUrl, { width: 390, height: 844 });
    await checkLoadingState(browser, baseUrl, { width: 1280, height: 800 });
    await checkCatalogueRetry(browser, baseUrl);
    await checkTaxonomyAfterCatalogue(browser, baseUrl);
    await checkCatalogueTimeout(browser, baseUrl);
    await checkPagination(browser, baseUrl);
    console.log("LAYOUT_CHECK_OK");
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
