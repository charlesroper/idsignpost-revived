"""Validate commit messages against repository commit policy."""

from __future__ import annotations

from pathlib import Path
import re
import sys

MAX_LINE_LENGTH = 72
SCISSORS_LINE = "# ------------------------ >8 ------------------------"
_URL_RE = re.compile(r"https?://\S+")


def _strip_git_comments(text: str) -> list[str]:
    """Strip git scissors diffs, comment lines, and trailing blank lines."""
    lines: list[str] = []
    for raw_line in text.splitlines():
        if raw_line == SCISSORS_LINE:
            break
        if raw_line.startswith("#"):
            continue
        lines.append(raw_line.rstrip())
    while lines and not lines[-1]:
        lines.pop()
    return lines


def validate_commit_message(text: str) -> list[str]:
    """Return policy errors for a commit message string."""
    lines = _strip_git_comments(text)
    if not lines or not lines[0]:
        return ["Commit message header cannot be empty."]

    errors: list[str] = []
    header = lines[0]
    if len(header) > MAX_LINE_LENGTH:
        errors.append(
            f"Commit header exceeds {MAX_LINE_LENGTH} characters ({len(header)})."
        )
    if "\u2014" in "\n".join(lines):
        errors.append("Commit message must not contain em-dashes (U+2014).")

    if len(lines) > 1 and lines[1] != "":
        errors.append("Line 2 must be blank between header and body.")

    in_fence = False
    for line_no, line in enumerate(lines[2:], start=3):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if (
            in_fence
            or line.startswith("    ")
            or (
                _URL_RE.search(line)
                and len(_URL_RE.sub("", line).strip()) <= MAX_LINE_LENGTH
            )
        ):
            continue
        if len(line) > MAX_LINE_LENGTH:
            errors.append(
                f"Body line {line_no} exceeds {MAX_LINE_LENGTH} characters ({len(line)})."
            )

    return errors


def main(argv: list[str] | None = None) -> int:
    """Validate the commit message file passed on the command line."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: check_commit_msg.py <commit-msg-file>", file=sys.stderr)
        return 2

    text = Path(args[0]).read_text(encoding="utf-8")
    errors = validate_commit_message(text)
    if errors:
        for err in errors:
            print(f"commit-msg: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
