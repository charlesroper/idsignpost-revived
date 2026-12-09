# Environment and Shell Tooling

Platform notes for Windows (PowerShell), WSL2 Ubuntu (Bash), WSL2 Arch (Fish) and Debian on PRoot.

## Shell and virtual environment rules

- Prefer Python (`uv run python`, `pytest`, `pathlib`) over shell utilities (`grep`, `sed`, `awk`, `/bin/sh`).
- Always invoke project tools through `uv run <command>` rather than `.venv/bin/*` or inline `VAR=val cmd` prefixes.
- Create git worktrees inside `.worktrees/<name>` (gitignored on the same filesystem) and run `uv run <command>` inside each worktree; do not place worktrees in `/tmp`. If running browser checks inside a worktree without a global `browsers.json` (`playwrightCorePath`), install `npm --prefix src/idsignpost/web ci` in the worktree too.
- Keep `.venv` separate between Windows and WSL2 (use separate clones or `UV_PROJECT_ENVIRONMENT` in WSL2).
- For multi-line `git commit` or `gh` bodies, pass multiple `-m` flags, `-F <path>` or `--body-file <path>` instead of shell heredocs.

## Filesystems without symlinks (PRoot)

If `uv sync` fails with `Permission denied` while creating `.venv/bin/python` or `.venv/lib64`, place the environment outside the repository in copy mode:

```bash
export TMPDIR=/tmp/opencode
export UV_PROJECT_ENVIRONMENT=/tmp/opencode/idsignpost-venv
uv sync --link-mode copy
```

If a cached wheel extracts incompletely, reinstall with `uv sync --reinstall --no-cache --link-mode copy`. Keep `TMPDIR` set for `uv run` commands and never commit the external environment path.

## Git hooks

Activate repository-managed hooks in each clone or worktree:

```bash
git config core.hooksPath .githooks
```

- `.githooks/pre-commit` runs `ruff`, `ty` and `uv run pytest -q`, plus `uv run pytest -q -m browser` when a staged path triggers the browser checks. See `docs/agents/browser-verification.md` for the trigger list.
- `.githooks/commit-msg` validates header length (72 characters), blank separator line and zero em-dashes (`\u2014`); see `.githooks/check_commit_msg.py`.
- During TDD loops, run targeted test files (for example `uv run pytest tests/test_urls.py`) and let `pre-commit` run the full offline suite once at commit time.

## Rewriting unpushed history

Use this only for local, unpushed branches. Tag the pre-rewrite history and record its tree first:

```bash
git tag backup/<name>
git rev-parse HEAD^{tree}
```

Reset the index to the base branch, leaving the working tree intact, then stage and commit one logical change at a time:

```bash
git reset origin/main
git add -- <paths>
git commit
```

Verify the rewrite before deleting the tag:

```bash
git diff --stat backup/<name> HEAD   # must be empty
git rev-parse HEAD^{tree}            # must equal the recorded tree
uv run pytest -q
uv run pytest -q -m browser
```

Do not push or force-push unless instructed, and do not push the backup tag.

## Background work

A background research sub-agent owns its output file until it reports idle. Do not edit that file before then.
