from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli


def test_collect_generates_round_package_files(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('hello')\n", encoding="utf-8")
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "collect")
    assert result.returncode == 0, result.stdout
    round_path = run_path / "round_001"
    for name in [
        "01_ask_chatgpt.md",
        "02_copy_to_model.txt",
        "05_git_diff_before.diff",
        "07_test_before.log",
        "project_tree.txt",
        "selected_files.md",
        "git_status.txt",
        "collect_result.json",
        "09_round_report.md",
    ]:
        assert (round_path / name).exists(), name
    ask = (round_path / "01_ask_chatgpt.md").read_text(encoding="utf-8")
    assert "Please output only a unified diff patch" in ask
    assert "app.py" in ask
    result_json = json.loads((round_path / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["status"] == "collected"


def test_collect_excludes_sensitive_files(tmp_path: Path) -> None:
    (tmp_path / "safe.py").write_text("print('safe')\n", encoding="utf-8")
    (tmp_path / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (tmp_path / "api_token.py").write_text("TOKEN='secret'\n", encoding="utf-8")
    run_path = init_and_start(tmp_path)
    assert run_cli(tmp_path, "collect").returncode == 0
    selected = (run_path / "round_001" / "selected_files.md").read_text(encoding="utf-8")
    assert "safe.py" in selected
    assert ".env" not in selected
    assert "api_token.py" not in selected
    collect_result = json.loads((run_path / "round_001" / "collect_result.json").read_text(encoding="utf-8"))
    assert collect_result["skipped_files_count"] >= 2
