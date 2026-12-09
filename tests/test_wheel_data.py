"""Tests for the built-wheel vocabulary data check."""

from __future__ import annotations

import importlib.util
import zipfile
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / ".github" / "scripts" / "check_wheel_data.py"
)

# Independent oracle: the wheel must contain these package paths.
EXPECTED_WHEEL_FILES = (
    "idsignpost/data/eunis-habitat-map.json",
    "idsignpost/data/uksi-taxon-groups.json",
)


def _load_module():
    spec = importlib.util.spec_from_file_location("check_wheel_data", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_wheel(path: Path, names: tuple[str, ...]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.writestr(name, "{}")
    return path


def test_missing_data_accepts_a_complete_wheel(tmp_path: Path) -> None:
    mod = _load_module()
    wheel = _make_wheel(
        tmp_path / "idsignpost-0.1.0-py3-none-any.whl", EXPECTED_WHEEL_FILES
    )
    assert mod.missing_data(wheel) == []


def test_missing_data_reports_each_absent_file(tmp_path: Path) -> None:
    mod = _load_module()
    wheel = _make_wheel(tmp_path / "idsignpost-0.1.0-py3-none-any.whl", ())
    assert mod.missing_data(wheel) == list(EXPECTED_WHEEL_FILES)


def test_main_ignores_wheels_from_other_projects(tmp_path: Path, capsys) -> None:
    mod = _load_module()
    _make_wheel(tmp_path / "other-1.0.whl", EXPECTED_WHEEL_FILES)
    assert mod.main([str(tmp_path)]) == 1
    assert "idsignpost wheel" in capsys.readouterr().err.lower()


def test_main_fails_when_a_data_file_is_absent(tmp_path: Path, capsys) -> None:
    mod = _load_module()
    _make_wheel(
        tmp_path / "idsignpost-0.1.0-py3-none-any.whl",
        (EXPECTED_WHEEL_FILES[1],),
    )
    assert mod.main([str(tmp_path)]) == 1
    assert EXPECTED_WHEEL_FILES[0] in capsys.readouterr().err


def test_main_accepts_a_complete_wheel(tmp_path: Path, capsys) -> None:
    mod = _load_module()
    _make_wheel(tmp_path / "idsignpost-0.1.0-py3-none-any.whl", EXPECTED_WHEEL_FILES)
    assert mod.main([str(tmp_path)]) == 0
    assert "present" in capsys.readouterr().out
