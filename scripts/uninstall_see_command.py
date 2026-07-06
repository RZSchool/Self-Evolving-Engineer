from __future__ import annotations

import os
import shutil
import site
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.install_see_command import broadcast_windows_environment_change, project_bin_dir


def normalize_path_entry(value: str) -> str:
    expanded = os.path.expandvars(value.strip().strip('"'))
    if not expanded:
        return ""
    try:
        return os.path.normcase(os.path.normpath(str(Path(expanded).expanduser())))
    except OSError:
        return os.path.normcase(os.path.normpath(expanded))


def remove_path_entry_text(path_value: str, target: Path) -> tuple[str, bool]:
    target_text = normalize_path_entry(str(target))
    kept: list[str] = []
    removed = False

    for entry in path_value.split(os.pathsep):
        if not entry.strip():
            continue
        if normalize_path_entry(entry) == target_text:
            removed = True
            continue
        kept.append(entry)

    return os.pathsep.join(kept), removed


def remove_windows_user_path(bin_dir: Path) -> bool:
    if os.name != "nt":
        return False
    import winreg

    key_path = "Environment"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current_path, value_type = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            return False

        updated_path, removed = remove_path_entry_text(str(current_path), bin_dir)
        if not removed:
            return False

        winreg.SetValueEx(key, "Path", 0, value_type, updated_path)

    broadcast_windows_environment_change()
    return True


def python_user_scripts_dir() -> Path:
    if os.name == "nt":
        return Path(site.USER_BASE) / "Scripts"
    return Path(site.USER_BASE) / "bin"


def remove_file(path: Path) -> bool:
    if not path.exists():
        return False
    path.unlink()
    return True


def remove_empty_dir(path: Path) -> bool:
    if not path.exists() or not path.is_dir():
        return False
    try:
        next(path.iterdir())
    except StopIteration:
        path.rmdir()
        return True
    return False


def remove_launcher_files(bin_dir: Path) -> list[Path]:
    removed: list[Path] = []
    for name in ["see.cmd", "see.exe", "see-script.py", "see"]:
        path = bin_dir / name
        if remove_file(path):
            removed.append(path)
    remove_empty_dir(bin_dir)
    return removed


def uninstall(
    see_py: Path,
    *,
    update_path: bool = True,
    remove_venv: bool = False,
    remove_legacy_launchers: bool = True,
) -> dict[str, object]:
    see_py = see_py.expanduser().resolve()
    project_root = see_py.parent
    project_bin = project_bin_dir(see_py)
    removed_files: list[str] = []
    removed_path_entries: list[str] = []

    for path in remove_launcher_files(project_bin):
        removed_files.append(str(path))

    if update_path and os.name == "nt" and remove_windows_user_path(project_bin):
        removed_path_entries.append(str(project_bin))

    if remove_legacy_launchers:
        legacy_bin = Path.home() / ".see" / "bin"
        for path in remove_launcher_files(legacy_bin):
            removed_files.append(str(path))
        if update_path and os.name == "nt" and remove_windows_user_path(legacy_bin):
            removed_path_entries.append(str(legacy_bin))

        user_scripts = python_user_scripts_dir()
        for name in ["see.exe", "see-script.py", "see.exe.manifest", "see"]:
            path = user_scripts / name
            if remove_file(path):
                removed_files.append(str(path))

    venv_removed = False
    if remove_venv:
        venv_dir = project_root / ".venv"
        if venv_dir.exists():
            shutil.rmtree(venv_dir)
            venv_removed = True

    return {
        "project_root": str(project_root),
        "removed_files": removed_files,
        "removed_path_entries": removed_path_entries,
        "venv_removed": venv_removed,
    }


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    remove_venv = "--remove-venv" in args
    args = [arg for arg in args if arg != "--remove-venv"]
    see_py = Path(args[0]) if args else Path(__file__).resolve().parents[1] / "see.py"

    result = uninstall(see_py, remove_venv=remove_venv)

    print("SEE uninstall cleanup complete.")
    print(f"Project root: {result['project_root']}")
    print("Removed files:")
    removed_files = list(result["removed_files"])
    if removed_files:
        for item in removed_files:
            print(f"- {item}")
    else:
        print("- None")

    print("Removed PATH entries:")
    removed_path_entries = list(result["removed_path_entries"])
    if removed_path_entries:
        for item in removed_path_entries:
            print(f"- {item}")
    else:
        print("- None")

    if result["venv_removed"]:
        print("Removed project virtual environment: .venv")
    else:
        print("Project virtual environment kept.")

    if os.name == "nt":
        print("Open a new PowerShell window, then run: where.exe see")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
