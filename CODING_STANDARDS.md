# Coding Standards

Judgement-call standards for `/code-review` and contributors in this repository. Deterministic rules (formatting, lint, static types, em-dash checks, catalog reason checks and commit message policy) run via `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pytest` and `.githooks/commit-msg`.

## Domain vocabulary

- Use canonical terms from `GLOSSARY.md`: **Catalog Entry**, **Candidate**, **Alternative**, **URL Tier**, **Entry Tier**, **Transient Failure** and **Grounded Search**.
- Reject synonyms listed under `_Avoid_` in `GLOSSARY.md` across code, tests, CLI output and documentation.

## Third-party standards

- Record every external taxonomy, classification, dataset or controlled vocabulary in `docs/provenance/standards.json` before naming it in a spec, ADR, code, test, prompt or data file.
- A source whose `licence_status` is not `approved` may not be used in new work. The register records the reason and the follow-up issue.
- A change that introduces or changes an external standard without a complete register entry is a blocking review finding.
- A provenance or hierarchy finding must cite the register entry, research note or ADR that supports it. Check level and code claims against the mapping table before reporting them.

## Module depth and seams

- Prefer deep modules with small interfaces over thin pass-through wrappers.
- Bundle four or more repeated dependency or adapter parameters into a frozen slotted dataclass (such as `VerifyDeps`) instead of forwarding long parameter lists across call sites.
- Keep seams justified by real adapters (for example, production HTTP or Gemini clients paired with offline test fakes); avoid speculative single-adapter wrappers.
- Test observable behaviour through public module interfaces (`Verifier.verify`, `run_verification`, `CatalogCache` methods, `main`) rather than reading private fields or monkeypatching internal hooks.

## Review

- State each finding's severity as `blocker`, `major` or `minor`, and say whether it produced wrong output or only a maintenance risk.
- Keep hard violations separate from judgement calls and baseline smells.

## Tests

- A test that loops over a filtered subset asserts the subset is non-empty before the loop.
- Derive HTML parser and pre-resolver fixtures from verbatim target page excerpts (including surrounding anchor prose) rather than stripped minimal tags.

## Cross-platform Python

- Target Python 3.12+ and preserve portability across Windows (PowerShell), WSL2 Ubuntu (Bash), WSL2 Arch (Fish) and Debian on PRoot.
- Prefer Python (`pathlib.Path`, `pytest`, `uv run`) over shell scripts or POSIX-only utilities (`grep`, `sed`, `awk`, `/bin/sh`).
- Specify `encoding="utf-8"` explicitly on all text file reads and writes.
- Close open file handles before calling `Path.replace()` so atomic file writes succeed on Windows as well as POSIX systems.
- Synchronise concurrent or async tests with deterministic primitives (`threading.Event`, `asyncio.Event`) rather than `time.sleep` versus `time.monotonic()` ordering assertions, which flake on Windows 15.6 ms timer resolution.

## Editorial and prose standards

- Follow `docs/agents/writing-policy.md` and `AGENTS.md`: route each documentation section by reader job (`writing-well`, `ste-80` or `project-narrative`), then pass prose through `style-guardian`.
- Use British English (`-ise`, `-our`), down-style headings and zero Oxford commas unless needed to prevent ambiguity.
- Write `alternative_reasoning` prompts and pre-resolver strings (`src/idsignpost/gemini_finder.py`, `src/idsignpost/pre_resolver.py`) in concise, impersonal third person that states provenance or what the destination offers rather than repeating the title or author.

## Web directory (`src/idsignpost/web/`)

- Call `document.getElementById(...)` directly in DOM wiring rather than hiding element IDs behind wrapper helpers (`byId`), so static markup checks in `tests/test_web.py` verify every ID.
- Keep all UI microcopy, headings, empty states and labels aligned with `GLOSSARY.md` and `docs/agents/writing-policy.md` (including zero Oxford commas in HTML/JS strings).
- Separate interactive touch targets (`>= 10px` vertical breathing room) and verify both mobile (`390x844`) and desktop (`1280x800`) viewports via `node tests/js/check_layout.mjs` after CSS or HTML layout changes.
