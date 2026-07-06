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
    assert "directly importable Markdown file named model_response.md" in ask
    assert "python see.py import-response model_response.md" in ask
    assert "If your interface cannot create files, output only a unified diff patch" in ask
    assert "response.md is the human synchronization note" in ask
    assert "Do not output response.md as a separate Markdown block outside the patch." in ask
    assert "Do not require a visible diff code block before the patch." in ask
    assert "04_response_patch.diff" in ask
    assert "## Patch Summary" in ask
    assert "app.py" in ask
    collect_result = json.loads((round_path / "collect_result.json").read_text(encoding="utf-8"))
    copy_to_model = (round_path / "02_copy_to_model.txt").read_text(encoding="utf-8")
    assert collect_result["copy_to_model_bytes"] == len(copy_to_model.encode("utf-8"))
    assert collect_result["copy_to_model_lines"] == len(copy_to_model.splitlines())
    assert collect_result["copy_to_model_size_warning"] is False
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


def test_collect_excludes_tmp_and_round_artifacts(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('safe')\n", encoding="utf-8")
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tmp" / "response.md").write_text("old response\n", encoding="utf-8")
    (tmp_path / "tmp" / "scratch.py").write_text("print('tmp')\n", encoding="utf-8")
    (tmp_path / "model_response.md").write_text("old model response\n", encoding="utf-8")
    (tmp_path / "response.md").write_text("old sync note\n", encoding="utf-8")
    (tmp_path / "04_response_patch.diff").write_text("diff --git a/x b/x\n", encoding="utf-8")
    (tmp_path / "debug.log").write_text("log\n", encoding="utf-8")

    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "collect")
    assert result.returncode == 0, result.stdout

    project_tree = (run_path / "round_001" / "project_tree.txt").read_text(encoding="utf-8")
    selected = (run_path / "round_001" / "selected_files.md").read_text(encoding="utf-8")
    assert "app.py" in selected
    assert "tmp/" not in project_tree
    assert "tmp/response.md" not in selected
    assert "scratch.py" not in selected
    assert "model_response.md" not in selected
    assert "response.md" not in selected
    assert "04_response_patch.diff" not in selected
    assert "debug.log" not in selected


def test_collect_twice_does_not_grow_copy_to_model(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('stable')\n", encoding="utf-8")
    run_path = init_and_start(tmp_path)
    assert run_cli(tmp_path, "collect").returncode == 0
    copy_to_model = run_path / "round_001" / "02_copy_to_model.txt"
    first_size = copy_to_model.stat().st_size
    assert run_cli(tmp_path, "collect").returncode == 0
    second_size = copy_to_model.stat().st_size
    assert second_size == first_size
