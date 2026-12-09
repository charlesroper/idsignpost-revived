"""Seam 2: run Node syntax checks, unit tests and optional headless layout checks."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "src" / "idsignpost" / "web"
JS_TESTS = REPO_ROOT / "tests" / "js"
PLAYWRIGHT_CORE = WEB_DIR / "node_modules" / "playwright-core"


def _has_playwright_core() -> bool:
    if PLAYWRIGHT_CORE.exists():
        return True
    config_home = Path(
        os.environ.get("AGENT_CONFIG_HOME")
        or (
            Path(os.environ["XDG_CONFIG_HOME"]) / "agent"
            if os.environ.get("XDG_CONFIG_HOME")
            else Path.home() / ".config" / "agent"
        )
    )
    browsers_file = config_home / "browsers.json"
    if not browsers_file.is_file():
        return False
    try:
        data = json.loads(browsers_file.read_text(encoding="utf-8"))
    except ValueError:
        return False
    core_path = data.get("playwrightCorePath")
    return isinstance(core_path, str) and Path(core_path).is_file()


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_web_js_syntax_and_catalogue_logic_pass_under_node() -> None:
    for js_file in sorted(WEB_DIR.glob("*.js")):
        syntax = subprocess.run(
            ["node", "--check", str(js_file)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=30,
        )
        assert syntax.returncode == 0, syntax.stdout + syntax.stderr

    result = subprocess.run(
        ["node", "--test", *map(str, sorted(JS_TESTS.glob("*.test.mjs")))],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.browser
@pytest.mark.skipif(
    shutil.which("node") is None or not _has_playwright_core(),
    reason="Node.js or playwright-core is not installed",
)
def test_web_layout_passes_in_headless_browser() -> None:
    result = subprocess.run(
        ["node", str(JS_TESTS / "check_layout.mjs")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=240,
    )
    if result.returncode == 2:
        pytest.skip(result.stderr.strip() or "No Chromium binary available")
    assert result.returncode == 0, result.stdout + result.stderr
