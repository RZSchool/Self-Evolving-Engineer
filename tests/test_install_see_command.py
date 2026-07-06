from __future__ import annotations

import os
from pathlib import Path

from scripts.install_see_command import (
    bootstrap_project_environment,
    default_bin_dir,
    install,
    path_contains,
    project_bin_dir,
    project_venv_python,
    render_project_windows_cmd,
    render_windows_cmd,
    resolve_python_executable,
    write_launcher,
)


def test_render_windows_cmd_forwards_all_arguments() -> None:
    content = render_windows_cmd(Path("C:/Python/python.exe"), Path("E:/workspace/SEE/see.py"))
    assert content.startswith("@echo off")
    normalized = content.replace("\\", "/")
    assert '"C:/Python/python.exe" "E:/workspace/SEE/see.py" %*' in normalized


def test_path_contains_normalizes_entries(tmp_path: Path) -> None:
    target = tmp_path / "bin"
    path_value = os.pathsep.join([str(tmp_path / "other"), str(target)])
    assert path_contains(path_value, target)


def test_install_writes_launcher_without_updating_path(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")

    launcher, path_updated = install(see_py, bin_dir=tmp_path / "bin", update_path=False)

    assert path_updated is False
    assert launcher.exists()
    content = launcher.read_text(encoding="utf-8")
    assert str(see_py.resolve()) in content
    if os.name == "nt":
        assert launcher.name == "see.cmd"
        assert "%*" in content
    else:
        assert launcher.name == "see"
        assert '"$@"' in content


def test_default_bin_dir_uses_project_local_bin(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")

    assert default_bin_dir(see_py) == see_py.parent.resolve() / "bin"


def test_install_defaults_to_project_local_launcher(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")

    launcher, path_updated = install(see_py, update_path=False)

    assert path_updated is False
    assert launcher.parent == project_bin_dir(see_py)
    assert launcher.exists()
    content = launcher.read_text(encoding="utf-8")
    if os.name == "nt":
        assert launcher.name == "see.cmd"
        assert "%SEE_HOME%" in content
        assert ".venv\\Scripts\\python.exe" in content
    else:
        assert launcher.name == "see"
        assert "$SEE_HOME/.venv/bin/python" in content


def test_project_windows_launcher_uses_relative_see_home() -> None:
    content = render_project_windows_cmd()
    assert "set \"SEE_HOME=%~dp0..\"" in content
    assert "%SEE_HOME%\\.venv\\Scripts\\python.exe" in content
    assert "%SEE_HOME%\\see.py" in content

def test_resolve_python_executable_prefers_project_venv(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")

    if os.name == "nt":
        venv_python = see_py.parent / ".venv" / "Scripts" / "python.exe"
    else:
        venv_python = see_py.parent / ".venv" / "bin" / "python"

    venv_python.parent.mkdir(parents=True)
    venv_python.write_text("", encoding="utf-8")

    assert resolve_python_executable(see_py) == venv_python.resolve()


def test_resolve_python_executable_falls_back_to_sys_executable(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")

    resolved = resolve_python_executable(see_py)

    assert resolved.exists()
    assert resolved.name.lower().startswith("python")


def test_write_launcher_accepts_explicit_python_executable(tmp_path: Path) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    python_exe = tmp_path / "SEE" / ".venv" / "Scripts" / "python.exe"
    see_py.parent.mkdir()
    python_exe.parent.mkdir(parents=True)
    see_py.write_text("print('see')\n", encoding="utf-8")
    python_exe.write_text("", encoding="utf-8")

    launcher = write_launcher(see_py, tmp_path / "bin", python_exe=python_exe)
    content = launcher.read_text(encoding="utf-8")

    assert str(python_exe.resolve()) in content
    assert str(see_py.resolve()) in content


def test_bootstrap_project_environment_creates_venv_and_installs_requirements(tmp_path: Path, monkeypatch) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")
    requirements = see_py.parent / "requirements.txt"
    requirements.write_text("rich\n", encoding="utf-8")
    venv_python = project_venv_python(see_py)

    calls: list[tuple[list[str], Path]] = []

    def fake_run_bootstrap_command(args: list[str], cwd: Path) -> None:
        calls.append((args, cwd))
        if args[1:3] == ["-m", "venv"]:
            venv_python.parent.mkdir(parents=True)
            venv_python.write_text("", encoding="utf-8")

    monkeypatch.setattr("scripts.install_see_command.run_bootstrap_command", fake_run_bootstrap_command)

    result = bootstrap_project_environment(see_py)

    assert result == venv_python.resolve()
    assert any(args[1:3] == ["-m", "venv"] for args, _cwd in calls)
    assert any(args[-2:] == ["-r", str(requirements)] for args, _cwd in calls)
    assert all(cwd == see_py.parent.resolve() for _args, cwd in calls)


def test_install_can_bootstrap_before_writing_launcher(tmp_path: Path, monkeypatch) -> None:
    see_py = tmp_path / "SEE" / "see.py"
    see_py.parent.mkdir()
    see_py.write_text("print('see')\n", encoding="utf-8")
    bootstrapped: list[Path] = []

    def fake_bootstrap(path: Path) -> Path:
        bootstrapped.append(path.resolve())
        return project_venv_python(path)

    monkeypatch.setattr("scripts.install_see_command.bootstrap_project_environment", fake_bootstrap)

    launcher, path_updated = install(see_py, update_path=False, bootstrap=True)

    assert path_updated is False
    assert bootstrapped == [see_py.resolve()]
    assert launcher.exists()
