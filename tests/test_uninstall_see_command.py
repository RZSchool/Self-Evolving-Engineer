from __future__ import annotations

import os
from pathlib import Path

from scripts.uninstall_see_command import remove_path_entry_text, uninstall


def test_remove_path_entry_text_normalizes_entries(tmp_path: Path) -> None:
    target = tmp_path / "bin"
    path_value = os.pathsep.join([str(tmp_path / "other"), str(target), str(tmp_path / "more")])

    updated, removed = remove_path_entry_text(path_value, target)

    assert removed is True
    assert str(target) not in updated
    assert str(tmp_path / "other") in updated
    assert str(tmp_path / "more") in updated


def test_uninstall_removes_project_launcher_but_keeps_venv(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    launcher = see_py.parent / "bin" / ("see.cmd" if os.name == "nt" else "see")
    venv_python = (
        see_py.parent / ".venv" / "Scripts" / "python.exe"
        if os.name == "nt"
        else see_py.parent / ".venv" / "bin" / "python"
    )
    see_py.parent.mkdir()
    launcher.parent.mkdir()
    venv_python.parent.mkdir(parents=True)
    see_py.write_text("print('see')\n", encoding="utf-8")
    launcher.write_text("launcher\n", encoding="utf-8")
    venv_python.write_text("", encoding="utf-8")

    result = uninstall(see_py, update_path=False)

    assert not launcher.exists()
    assert venv_python.exists()
    assert str(launcher) in result["removed_files"]
    assert result["venv_removed"] is False


def test_uninstall_can_remove_project_venv(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    venv_dir = see_py.parent / ".venv"
    see_py.parent.mkdir()
    venv_dir.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")

    result = uninstall(see_py, update_path=False, remove_venv=True)

    assert not venv_dir.exists()
    assert result["venv_removed"] is True
