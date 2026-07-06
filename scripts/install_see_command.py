from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path


def path_contains(path_value: str, target: Path) -> bool:
    target_text = os.path.normcase(os.path.normpath(str(target)))
    for entry in path_value.split(os.pathsep):
        if not entry.strip():
            continue
        if os.path.normcase(os.path.normpath(entry.strip())) == target_text:
            return True
    return False


def render_windows_cmd(python_exe: Path, see_py: Path) -> str:
    return f'@echo off\r\n"{python_exe}" "{see_py}" %*\r\n'


def render_posix_script(python_exe: Path, see_py: Path) -> str:
    return f'#!/usr/bin/env sh\nexec "{python_exe}" "{see_py}" "$@"\n'


def project_root_from_see_py(see_py: Path) -> Path:
    return see_py.expanduser().resolve().parent


def project_venv_python(see_py: Path) -> Path:
    project_root = project_root_from_see_py(see_py)
    if os.name == "nt":
        return project_root / ".venv" / "Scripts" / "python.exe"
    return project_root / ".venv" / "bin" / "python"


def project_requirements_file(see_py: Path) -> Path:
    return project_root_from_see_py(see_py) / "requirements.txt"


def run_bootstrap_command(args: list[str], cwd: Path) -> None:
    completed = subprocess.run(args, cwd=cwd, text=True)
    if completed.returncode != 0:
        command = " ".join(str(item) for item in args)
        raise RuntimeError(f"Bootstrap command failed with exit code {completed.returncode}: {command}")


def bootstrap_project_environment(
    see_py: Path,
    *,
    upgrade_pip: bool = True,
    install_requirements: bool = True,
) -> Path:
    see_py = see_py.expanduser().resolve()
    project_root = project_root_from_see_py(see_py)
    venv_python = project_venv_python(see_py)
    venv_dir = project_root / ".venv"

    if not venv_python.exists():
        print(f"Creating virtual environment: {venv_dir}")
        run_bootstrap_command([sys.executable, "-m", "venv", str(venv_dir)], cwd=project_root)

    if upgrade_pip:
        print("Upgrading pip in project virtual environment...")
        run_bootstrap_command([str(venv_python), "-m", "pip", "install", "-U", "pip"], cwd=project_root)

    requirements = project_requirements_file(see_py)
    if install_requirements and requirements.exists():
        print(f"Installing requirements: {requirements}")
        run_bootstrap_command([str(venv_python), "-m", "pip", "install", "-r", str(requirements)], cwd=project_root)

    return venv_python.resolve()


def resolve_python_executable(see_py: Path, preferred_python: Path | None = None) -> Path:
    if preferred_python is not None:
        return preferred_python.expanduser().resolve()

    venv_python = project_venv_python(see_py)
    if venv_python.exists():
        return venv_python.resolve()

    return Path(sys.executable).resolve()


def project_bin_dir(see_py: Path) -> Path:
    return project_root_from_see_py(see_py) / "bin"


def default_bin_dir(see_py: Path | None = None) -> Path:
    if see_py is not None:
        return project_bin_dir(see_py)
    if os.name == "nt":
        return Path.home() / ".see" / "bin"
    return Path.home() / ".local" / "bin"


def render_project_windows_cmd() -> str:
    return (
        "@echo off\r\n"
        "set \"SEE_HOME=%~dp0..\"\r\n"
        "if exist \"%SEE_HOME%\\.venv\\Scripts\\python.exe\" (\r\n"
        "    \"%SEE_HOME%\\.venv\\Scripts\\python.exe\" \"%SEE_HOME%\\see.py\" %*\r\n"
        ") else (\r\n"
        "    python \"%SEE_HOME%\\see.py\" %*\r\n"
        ")\r\n"
    )


def render_project_posix_script() -> str:
    return (
        "#!/usr/bin/env sh\n"
        "SCRIPT_DIR=$(CDPATH= cd -- \"$(dirname -- \"$0\")\" && pwd)\n"
        "SEE_HOME=$(dirname \"$SCRIPT_DIR\")\n"
        "if [ -x \"$SEE_HOME/.venv/bin/python\" ]; then\n"
        "    PYTHON_EXE=\"$SEE_HOME/.venv/bin/python\"\n"
        "else\n"
        "    PYTHON_EXE=\"python3\"\n"
        "fi\n"
        "exec \"$PYTHON_EXE\" \"$SEE_HOME/see.py\" \"$@\"\n"
    )


def broadcast_windows_environment_change() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        hwnd_broadcast = 0xFFFF
        wm_settingchange = 0x001A
        smto_abortifhung = 0x0002
        ctypes.windll.user32.SendMessageTimeoutW(
            hwnd_broadcast,
            wm_settingchange,
            0,
            "Environment",
            smto_abortifhung,
            5000,
            None,
        )
    except Exception:
        return


def add_windows_user_path(bin_dir: Path) -> bool:
    if os.name != "nt":
        return False
    import winreg

    key_path = "Environment"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current_path, value_type = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current_path = ""
            value_type = winreg.REG_EXPAND_SZ

        if path_contains(str(current_path), bin_dir):
            return False

        separator = "" if not current_path or str(current_path).endswith(";") else ";"
        updated_path = f"{current_path}{separator}{bin_dir}"
        winreg.SetValueEx(key, "Path", 0, value_type, updated_path)

    broadcast_windows_environment_change()
    return True


def write_launcher(see_py: Path, bin_dir: Path, python_exe: Path | None = None) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    see_py = see_py.resolve()
    bin_dir = bin_dir.resolve()
    use_project_local_launcher = python_exe is None and bin_dir == project_bin_dir(see_py)

    if os.name == "nt":
        launcher = bin_dir / "see.cmd"
        content = (
            render_project_windows_cmd()
            if use_project_local_launcher
            else render_windows_cmd(resolve_python_executable(see_py, python_exe), see_py)
        )
        launcher.write_text(content, encoding="utf-8", newline="\r\n")
        return launcher

    launcher = bin_dir / "see"
    content = (
        render_project_posix_script()
        if use_project_local_launcher
        else render_posix_script(resolve_python_executable(see_py, python_exe), see_py)
    )
    launcher.write_text(content, encoding="utf-8", newline="\n")
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return launcher


def install(
    see_py: Path,
    bin_dir: Path | None = None,
    update_path: bool = True,
    python_exe: Path | None = None,
    bootstrap: bool = False,
) -> tuple[Path, bool]:
    see_py = see_py.expanduser().resolve()
    if not see_py.exists():
        raise RuntimeError(f"see.py not found: {see_py}")

    if bootstrap:
        bootstrap_project_environment(see_py)

    target_bin_dir = (bin_dir or default_bin_dir(see_py)).expanduser().resolve()
    launcher = write_launcher(see_py, target_bin_dir, python_exe=python_exe)

    path_updated = False
    if update_path and os.name == "nt":
        path_updated = add_windows_user_path(target_bin_dir)

    return launcher, path_updated


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    bootstrap = "--no-bootstrap" not in args
    args = [arg for arg in args if arg != "--no-bootstrap"]
    see_py = Path(args[0]) if args else Path(__file__).resolve().parents[1] / "see.py"

    launcher, path_updated = install(see_py, bootstrap=bootstrap)
    print(f"SEE command launcher installed: {launcher}")
    print(f"Launcher directory: {launcher.parent}")

    if os.name == "nt":
        if launcher.parent == project_bin_dir(see_py):
            print("Using project-local launcher directory.")
        if project_venv_python(see_py).exists():
            print(f"Using project virtual environment Python: {project_venv_python(see_py)}")
        else:
            print("Project virtual environment not found. The project-local launcher will fall back to python on PATH.")
            print("Run install-see.cmd without --no-bootstrap to create .venv and install requirements.")
        if path_updated:
            print("User PATH updated. Open a new PowerShell window, then run: see --help")
        else:
            print("User PATH already contains the launcher directory. Run: see --help")
    else:
        print("If the command is not found, add ~/.local/bin to PATH.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
