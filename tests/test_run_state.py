from __future__ import annotations

import json
from pathlib import Path

from conftest import current_run, init_and_start, run_cli


def test_start_creates_run_current_run_and_round(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    assert current_run(tmp_path) == run_path
    assert (run_path / "round_001").is_dir()
    result = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result["round"] == 1
    assert result["status"] == "created"
    assert result["patch_saved"] is False


def test_status_reports_next_action(tmp_path: Path) -> None:
    init_and_start(tmp_path)
    result = run_cli(tmp_path, "status")
    assert result.returncode == 0
    assert "Current run:" in result.stdout
    assert "Next:" in result.stdout
