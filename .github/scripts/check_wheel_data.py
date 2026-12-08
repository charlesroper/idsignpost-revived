"""Check that the built wheel contains the bundled vocabulary data."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

EXPECTED_WHEEL_FILES = (
    "idsignpost/data/eunis-habitat-map.json",
    "idsignpost/data/uksi-taxon-groups.json",
)


def find_wheel(dist: Path) -> Path:
    """Return the single idsignpost wheel in the dist directory."""
    wheels = list(dist.glob("idsignpost-*.whl"))
    if len(wheels) != 1:
        raise FileNotFoundError(
            f"expected one idsignpost wheel in {dist}, found {len(wheels)}"
        )
    return wheels[0]


def missing_data(wheel: Path) -> list[str]:
    """Return expected package paths that are absent from the wheel."""
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
    return [name for name in EXPECTED_WHEEL_FILES if name not in names]


def main(argv: list[str] | None = None) -> int:
    """Check the wheel and return a process exit code."""
    dist = Path(argv[0]) if argv else Path("dist")
    try:
        wheel = find_wheel(dist)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 1
    missing = missing_data(wheel)
    if missing:
        print(f"{wheel}: missing bundled vocabulary data:", file=sys.stderr)
        for name in missing:
            print(f"  {name}", file=sys.stderr)
        return 1
    print(f"{wheel}: bundled vocabulary data present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
