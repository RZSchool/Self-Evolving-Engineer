from __future__ import annotations

from pathlib import Path

from see.cli import _project_root


def test_setup_py_registers_see_console_script() -> None:
    source = Path("setup.py").read_text(encoding="utf-8")
    assert "entry_points" in source
    assert "see=see.cli:main" in source


def test_project_root_uses_current_working_directory(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert _project_root() == tmp_path
