from __future__ import annotations

from pathlib import Path
from typing import Any

from .paths import current_run_path, result_path, run_meta_path, runs_dir, see_dir
from .text_utils import iso_now, read_json, read_text, round_name, slugify, write_json, write_text

ALLOWED_STATUSES = {
    "created",
    "collected",
    "response_saved",
    "patch_extracted",
    "patch_check_failed",
    "patch_blocked",
    "patch_applied",
    "tests_passed",
    "tests_failed",
    "reported",
}


def initial_round_result(round_number: int, next_action: str = "copy 02_copy_to_model.txt to model") -> dict[str, Any]:
    return {
        "round": round_number,
        "status": "created",
        "patch_saved": False,
        "patch_extracted": False,
        "patch_applied": False,
        "tests_passed": None,
        "failed_command": None,
        "exit_code": None,
        "next_action": next_action,
    }


def ensure_initialized(root: Path) -> None:
    if not see_dir(root).exists():
        raise RuntimeError("SEE is not initialized. Run: python see.py init")


def create_run(root: Path, task: str, max_rounds: int) -> Path:
    timestamp = iso_now().replace("-", "").replace(":", "").replace("T", "_")
    run_id = f"{timestamp}_{slugify(task)}"
    run_path = runs_dir(root) / run_id
    run_path.mkdir(parents=True, exist_ok=False)
    round_path = run_path / round_name(1)
    round_path.mkdir()
    meta = {
        "run_id": run_id,
        "task": task,
        "status": "running",
        "started_at": iso_now(),
        "current_round": 1,
        "max_rounds": max_rounds,
        "project_root": str(root),
    }
    write_json(run_meta_path(run_path), meta)
    write_json(result_path(round_path), initial_round_result(1, "run python see.py collect"))
    write_text(current_run_path(root), run_id + "\n")
    return run_path


def current_run_dir(root: Path) -> Path:
    ensure_initialized(root)
    run_id = read_text(current_run_path(root)).strip()
    if not run_id:
        raise RuntimeError('No current run. Run: python see.py start "task description"')
    run_path = runs_dir(root) / run_id
    if not run_path.exists():
        raise RuntimeError(f"Current run directory is missing: {run_path}")
    return run_path


def load_run_meta(run_path: Path) -> dict[str, Any]:
    return read_json(run_meta_path(run_path))


def save_run_meta(run_path: Path, meta: dict[str, Any]) -> None:
    write_json(run_meta_path(run_path), meta)


def current_round_dir(run_path: Path) -> Path:
    meta = load_run_meta(run_path)
    number = int(meta.get("current_round", 1))
    path = run_path / round_name(number)
    path.mkdir(parents=True, exist_ok=True)
    if not result_path(path).exists():
        write_json(result_path(path), initial_round_result(number))
    return path


def load_result(round_path: Path) -> dict[str, Any]:
    result = initial_round_result(int(round_path.name.split("_")[-1]))
    result.update(read_json(result_path(round_path)))
    return result


def update_result(round_path: Path, **updates: Any) -> dict[str, Any]:
    result = load_result(round_path)
    if "status" in updates and updates["status"] not in ALLOWED_STATUSES:
        raise ValueError(f"Invalid round status: {updates['status']}")
    result.update(updates)
    write_json(result_path(round_path), result)
    return result


def create_next_round(run_path: Path) -> Path:
    meta = load_run_meta(run_path)
    current = int(meta.get("current_round", 1))
    new_number = current + 1
    new_round = run_path / round_name(new_number)
    if new_round.exists():
        raise RuntimeError(f"Refusing to overwrite existing round: {new_round}")
    new_round.mkdir()
    meta["current_round"] = new_number
    meta["status"] = "running"
    save_run_meta(run_path, meta)
    write_json(result_path(new_round), initial_round_result(new_number))
    return new_round
