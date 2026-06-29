from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    return Path.cwd()


def see_dir(root: Path) -> Path:
    return root / ".see"


def config_path(root: Path) -> Path:
    return see_dir(root) / "config.yaml"


def runs_dir(root: Path) -> Path:
    return see_dir(root) / "runs"


def templates_dir(root: Path) -> Path:
    return see_dir(root) / "templates"


def dashboard_dir(root: Path) -> Path:
    return see_dir(root) / "dashboard"


def current_run_path(root: Path) -> Path:
    return see_dir(root) / "current_run.txt"


def run_meta_path(run_path: Path) -> Path:
    return run_path / "run_meta.json"


def result_path(round_path: Path) -> Path:
    return round_path / "10_result.json"
