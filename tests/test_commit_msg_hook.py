"""Tests for .githooks commit-msg and pre-commit helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys

HOOKS_DIR = Path(__file__).resolve().parents[1] / ".githooks"
COMMIT_MSG_SCRIPT = HOOKS_DIR / "check_commit_msg.py"
PRE_COMMIT_SCRIPT = HOOKS_DIR / "run_pre_commit.py"


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_commit_hook(msg_file: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(COMMIT_MSG_SCRIPT), str(msg_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_accepts_valid_conventional_and_merge_messages() -> None:
    mod = _load_module(COMMIT_MSG_SCRIPT, "check_commit_msg")
    conventional = (
        "fix(pipeline): scope http semaphore to fetches\n"
        "\n"
        "Move semaphore acquisition into Verifier._facts so slow Wayback saves\n"
        "and Gemini calls do not stall fast HTTP checks.\n"
    )
    merge_msg = "Merge feat/issue-15-audit-hardening into main\n"
    assert mod.validate_commit_message(conventional) == []
    assert mod.validate_commit_message(merge_msg) == []


def test_rejects_empty_and_overlong_header() -> None:
    mod = _load_module(COMMIT_MSG_SCRIPT, "check_commit_msg")
    assert mod.validate_commit_message("\n# comment only\n")
    overlong = "fix(scope): " + ("a" * 61)
    assert len(overlong) == 73
    errors = mod.validate_commit_message(overlong + "\n")
    assert any("72" in err for err in errors)


def test_requires_blank_line_between_header_and_body() -> None:
    mod = _load_module(COMMIT_MSG_SCRIPT, "check_commit_msg")
    msg = "fix(urls): keep encoded query characters\nMissing blank separator line.\n"
    errors = mod.validate_commit_message(msg)
    assert any("blank" in err.lower() for err in errors)


def test_rejects_overlong_body_lines_and_prose_with_urls_but_exempts_urls_and_code() -> (
    None
):
    mod = _load_module(COMMIT_MSG_SCRIPT, "check_commit_msg")
    bad_body = "fix(export): guard csv cells\n\n" + ("x" * 73) + "\n"
    assert any("72" in err for err in mod.validate_commit_message(bad_body))

    overlong_prose_with_url = (
        "fix(export): guard csv cells\n\n" + ("word " * 15) + "https://example.com\n"
    )
    assert any(
        "72" in err for err in mod.validate_commit_message(overlong_prose_with_url)
    )

    ok_url_and_code = (
        "fix(export): guard csv cells\n"
        "\n"
        "See https://example.com/very/long/path/that/exceeds/seventy/two/characters/total\n"
        "    indented_code_example_that_exceeds_seventy_two_characters_without_wrapping()\n"
        "```python\n"
        "very_long_fenced_code_line_that_exceeds_seventy_two_characters_in_commit_body()\n"
        "```\n"
    )
    assert mod.validate_commit_message(ok_url_and_code) == []


def test_rejects_em_dash_and_ignores_git_scissors_comments() -> None:
    mod = _load_module(COMMIT_MSG_SCRIPT, "check_commit_msg")
    em_dash_msg = "fix(cli): clarify error \u2014 details\n"
    errors = mod.validate_commit_message(em_dash_msg)
    assert any("em-dash" in err.lower() for err in errors)

    scissors_msg = (
        "fix(cli): clarify error details\n"
        "\n"
        "# Please enter the commit message for your changes.\n"
        "# ------------------------ >8 ------------------------\n"
        "# Everything below scissors should be ignored even with \u2014 or "
        + ("z" * 100)
        + "\n"
        "diff --git a/foo b/foo " + ("y" * 100) + "\n"
    )
    assert mod.validate_commit_message(scissors_msg) == []


def test_cli_entrypoint_exits_nonzero_on_invalid_file(tmp_path: Path) -> None:
    msg_file = tmp_path / "COMMIT_EDITMSG"
    msg_file.write_text("fix(a): " + ("x" * 70) + "\n", encoding="utf-8")
    bad = _run_commit_hook(msg_file)
    assert bad.returncode != 0
    assert "72" in (bad.stderr + bad.stdout)

    msg_file.write_text("fix(a): valid summary\n", encoding="utf-8")
    good = _run_commit_hook(msg_file)
    assert good.returncode == 0


def test_pre_commit_browser_gate_triggers_only_on_web_or_catalog_json() -> None:
    mod = _load_module(PRE_COMMIT_SCRIPT, "run_pre_commit")
    assert not mod.should_run_browser_tests(["src/idsignpost/urls.py", "README.md"])
    assert mod.should_run_browser_tests(["src/idsignpost/web/styles.css"])
    assert mod.should_run_browser_tests(["tests/js/check_layout.mjs"])
    assert mod.should_run_browser_tests(["tests/test_web_catalogue.py"])
    assert mod.should_run_browser_tests(["idsignpost.json"])
