"""Tests for the .githooks/commit-msg validator."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys

HOOK_SCRIPT = Path(__file__).resolve().parents[1] / ".githooks" / "check_commit_msg.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("check_commit_msg", HOOK_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_accepts_valid_conventional_and_merge_messages() -> None:
    mod = _load_module()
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
    mod = _load_module()
    assert mod.validate_commit_message("\n# comment only\n")
    overlong = "fix(scope): " + ("a" * 61)
    assert len(overlong) == 73
    errors = mod.validate_commit_message(overlong + "\n")
    assert any("72" in err for err in errors)


def test_requires_blank_line_between_header_and_body() -> None:
    mod = _load_module()
    msg = "fix(urls): keep encoded query characters\nMissing blank separator line.\n"
    errors = mod.validate_commit_message(msg)
    assert any("blank" in err.lower() for err in errors)


def test_rejects_overlong_body_lines_but_exempts_urls_and_code() -> None:
    mod = _load_module()
    bad_body = "fix(export): guard csv cells\n\n" + ("x" * 73) + "\n"
    assert any("72" in err for err in mod.validate_commit_message(bad_body))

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
    mod = _load_module()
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
    bad = subprocess.run(
        [sys.executable, str(HOOK_SCRIPT), str(msg_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert bad.returncode != 0
    assert "72" in (bad.stderr + bad.stdout)

    msg_file.write_text("fix(a): valid summary\n", encoding="utf-8")
    good = subprocess.run(
        [sys.executable, str(HOOK_SCRIPT), str(msg_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert good.returncode == 0
