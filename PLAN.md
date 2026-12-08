# Plan: Check bundled vocabulary data in the built wheel

Issue: #42

## Acceptance criteria

- [x] CI builds a wheel on Ubuntu and Windows.
  Evidence: `.github/workflows/ci.yml` runs `uv build --wheel --out-dir dist` in the existing Ubuntu and Windows matrix; verified locally.
- [x] The check fails if either `idsignpost/data/uksi-taxon-groups.json` or `idsignpost/data/eunis-habitat-map.json` is missing from the wheel.
  Evidence: `tests/test_wheel_data.py` covers complete and incomplete wheels; `.github/scripts/check_wheel_data.py` returns 1 and names each absent file.
- [x] No new dependency is added.
  Evidence: the script uses only `sys`, `zipfile` and `pathlib`; `pyproject.toml` and `uv.lock` are unchanged.
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check` and `uv run pytest -q` pass locally.
  Evidence: 766 passed, 2 deselected on 8 December 2026; ruff, format and ty passed.
