"""Run repository pre-commit checks, gating browser layout tests to web changes."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

BROWSER_TRIGGER_PREFIXES = ("src/idsignpost/web/", "tests/js/")
BROWSER_TRIGGER_FILES = frozenset(
    {"tests/test_web_catalogue.py", "idsignpost.json", "taxonomy.json"}
)
DIAGRAM_TRIGGER_PREFIXES = ("docs/assets/", "tools/diagrams/")


def should_run_browser_tests(staged_paths: list[str]) -> bool:
    """Return True when any staged path affects web UI layout or fixture JSON."""
    return any(
        path.startswith(BROWSER_TRIGGER_PREFIXES) or path in BROWSER_TRIGGER_FILES
        for path in staged_paths
    )


def should_run_diagram_checks(staged_paths: list[str]) -> bool:
    """Return True when any staged path affects Mermaid diagram sources or tooling."""
    return any(path.startswith(DIAGRAM_TRIGGER_PREFIXES) for path in staged_paths)


def _staged_files() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _run(cmd: list[str]) -> int:
    return subprocess.run(cmd, check=False).returncode


def main() -> int:
    """Run ruff, ty, default pytest, and conditional browser layout checks."""
    staged = _staged_files()
    checks: list[list[str]] = [
        ["uv", "run", "ruff", "check", "."],
        ["uv", "run", "ruff", "format", "--check", "."],
        ["uv", "run", "rumdl", "check", "."],
        ["uv", "run", "ty", "check"],
        ["uv", "run", "pytest", "-q"],
    ]
    if should_run_diagram_checks(staged):
        npm = shutil.which("npm")
        diagram_modules = (
            Path(__file__).resolve().parent.parent
            / "tools"
            / "diagrams"
            / "node_modules"
        )
        if npm and diagram_modules.is_dir():
            checks.append([npm, "--prefix", "tools/diagrams", "run", "check-diagrams"])
    if should_run_browser_tests(staged):
        checks.append(["uv", "run", "pytest", "-q", "-m", "browser"])

    for cmd in checks:
        code = _run(cmd)
        if code != 0:
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
