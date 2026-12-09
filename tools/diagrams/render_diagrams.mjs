#!/usr/bin/env node
/**
 * Deterministically render Mermaid diagrams in docs/assets/ to light and dark SVGs.
 *
 * Usage:
 *   npm --prefix tools/diagrams ci
 *   npm --prefix tools/diagrams run render-diagrams
 *   npm --prefix tools/diagrams run check-diagrams
 */

import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { THEMES, renderMermaidSVG } from "beautiful-mermaid";

const ASSETS_DIR = resolve(dirname(fileURLToPath(import.meta.url)), "../../docs/assets");
const CHECK_ONLY = process.argv.includes("--check");

const DIAGRAMS = [
  {
    source: "pipeline.mmd",
    variants: [
      { output: "pipeline-light.svg", theme: THEMES["github-light"] },
      { output: "pipeline-dark.svg", theme: THEMES["github-dark"] },
    ],
  },
];

let stale = false;

for (const diagram of DIAGRAMS) {
  const sourcePath = resolve(ASSETS_DIR, diagram.source);
  const mermaidText = readFileSync(sourcePath, "utf8");

  for (const variant of diagram.variants) {
    const outputPath = resolve(ASSETS_DIR, variant.output);
    const rendered = `${renderMermaidSVG(mermaidText, variant.theme).trimEnd()}\n`;

    if (CHECK_ONLY) {
      const current = existsSync(outputPath)
        ? readFileSync(outputPath, "utf8").replace(/\r\n/g, "\n")
        : "";
      if (current !== rendered) {
        console.error(`Stale diagram: docs/assets/${variant.output}`);
        stale = true;
      }
    } else {
      writeFileSync(outputPath, rendered, "utf8");
      console.log(`Rendered docs/assets/${variant.output}`);
    }
  }
}

if (CHECK_ONLY) {
  if (stale) {
    console.error(
      "Run `npm --prefix tools/diagrams run render-diagrams` to regenerate."
    );
    process.exit(1);
  }
  console.log("All diagrams are up to date.");
}
