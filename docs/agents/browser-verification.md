# Browser Verification

Headless browser verification for the static directory in `src/idsignpost/web/`.

## Setup

`src/idsignpost/web/package.json` pins `playwright-core` (not `playwright`) so `npm --prefix src/idsignpost/web ci` never downloads incompatible browsers automatically:

```bash
npm --prefix src/idsignpost/web ci
node tests/js/check_layout.mjs
```

`tests/js/check_layout.mjs` checks mobile (`390x844`) and desktop (`1280x800`) viewports against a local static server serving `src/idsignpost/web/` and `idsignpost.json`:

- Zero horizontal overflow (`scrollWidth <= innerWidth`)
- Non-overlapping header title and top-right `#theme-toggle` (`>= 44x44`)
- Two-state theme switching (`data-theme` attribute and background contrast change)
- Touch-target separation (`>= 44px` tap targets) on action links and `.row-details summary`
- Full-width **Details** panel inside `.entry-card` and mobile filter disclosure toggle

## Browser resolution order

`check_layout.mjs` resolves `playwright-core` from `src/idsignpost/web/node_modules/playwright-core` first and falls back to `playwrightCorePath` in `browsers.json` (`$AGENT_CONFIG_HOME`, `$XDG_CONFIG_HOME/agent` or `~/.config/agent/browsers.json`) when running inside a git worktree without `node_modules`. It resolves browser executables in this order:

1. `CHROME_PATH` environment variable
2. `engines.chromium.executablePath` in `browsers.json`
3. Cached Chromium 153 headless shell (`chromium_headless_shell-1243`) in `PLAYWRIGHT_BROWSERS_PATH` or `~/.cache/ms-playwright` (newer Chromium builds crash with `SIGTRAP` under Debian PRoot)
4. Default `playwright-core` Chromium executable
5. System `chromium`, `chromium-browser` or `google-chrome` on `PATH`

On Linux, Chromium launches with `--no-sandbox`. `tests/test_web_catalogue.py` marks `test_web_layout_passes_in_headless_browser` with `@pytest.mark.browser`, so default `uv run pytest` skips it (`addopts = "-m 'not live and not browser'"`). `.githooks/pre-commit` runs `uv run pytest -q -m browser` automatically when files under `src/idsignpost/web/`, `tests/js/`, `tests/test_web_catalogue.py`, `idsignpost.json` or `taxonomy.json` are staged, and you can invoke it manually with `uv run pytest -m browser`. It skips cleanly on hosts without a local browser binary.
