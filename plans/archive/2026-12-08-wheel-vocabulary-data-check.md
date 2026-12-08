---
title: Check bundled vocabulary data in the built wheel
date: 2026-12-08
status: completed
commit_range: 89cd856..4ee5ff9
---

# Plan: Check bundled vocabulary data in the built wheel

Issue: #42

## Acceptance criteria

- [x] CI builds a wheel on Ubuntu and Windows.
  Evidence: CI run 48096197423 passed on both operating systems; the Windows log printed `dist\idsignpost-0.1.0-py3-none-any.whl: bundled vocabulary data present`.
- [x] The check fails if either `idsignpost/data/uksi-taxon-groups.json` or `idsignpost/data/eunis-habitat-map.json` is missing from the wheel.
  Evidence: `tests/test_wheel_data.py` covers complete and incomplete wheels; `.github/scripts/check_wheel_data.py` returns 1 and names each absent file.
- [x] No new dependency is added.
  Evidence: the script uses only `sys`, `zipfile` and `pathlib`; `pyproject.toml` and `uv.lock` are unchanged.
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check` and `uv run pytest -q` pass locally.
  Evidence: 766 passed, 2 deselected on 8 December 2026; ruff, format and ty passed.
