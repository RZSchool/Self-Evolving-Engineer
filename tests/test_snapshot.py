from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli
from see.snapshot import build_snapshot, render_snapshot_markdown


def test_snapshot_command_generates_json_and_markdown(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path, task="snapshot sync")
    result = run_cli(tmp_path, "snapshot")
    assert result.returncode == 0, result.stdout

    snapshot_json = tmp_path / ".see" / "snapshot.json"
    snapshot_md = tmp_path / ".see" / "snapshot.md"
    assert snapshot_json.exists()
    assert snapshot_md.exists()

    data = json.loads(snapshot_json.read_text(encoding="utf-8"))
    markdown = snapshot_md.read_text(encoding="utf-8")
    assert data["project"] == "SEE Workbench / Self-Evolving Engineer"
    assert data["current_run"] == run_path.name
    assert data["current_round"] == 1
    assert data["round_status"] == "created"
    assert "SEE Project Snapshot" in markdown
    assert "当前状态" in markdown
    assert "Git 状态" in markdown
    assert "新对话同步提示" in markdown
    assert data["sync"]["mode"] == "SEE 自迭代"
    assert data["sync"]["do_not_default_to_codex_prompt"] is True
    assert data["sync"]["requires_git_apply_check"] is True
    assert data["sync"]["requires_current_file_context"] is True
    assert "SEE 自迭代同步规则" in markdown
    assert "标准工作流程" in markdown
    assert "常用命令" in markdown


def test_snapshot_command_without_current_run_does_not_crash(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "snapshot")
    assert result.returncode == 0, result.stdout

    snapshot_json = tmp_path / ".see" / "snapshot.json"
    snapshot_md = tmp_path / ".see" / "snapshot.md"
    assert snapshot_json.exists()
    assert snapshot_md.exists()

    data = json.loads(snapshot_json.read_text(encoding="utf-8"))
    assert data["current_run"] is None
    assert data["run_status"] == "no_current_run"


def test_snapshot_markdown_contains_required_boundaries(tmp_path: Path) -> None:
    snapshot = build_snapshot(tmp_path)
    markdown = render_snapshot_markdown(snapshot)
    assert "不调用模型 API" in markdown
    assert "不读取网页" in markdown
    assert "不控制网页" in markdown
    assert "不修改 .see/runs 历史" in markdown
    assert "不自动 git commit" in markdown



def test_snapshot_syncs_self_iteration_workflow_and_commands(tmp_path: Path) -> None:
    snapshot = build_snapshot(tmp_path)
    markdown = render_snapshot_markdown(snapshot)
    sync = snapshot["sync"]

    assert "我们现在使用 SEE 自迭代。" in markdown
    assert "后续项目推进不再默认生成 Codex 提示词。" in markdown
    assert "同步文件必须同时包含当前状态、SEE 自迭代工作流程、常用命令、边界规则和下一步操作建议。" in markdown
    assert "新对话恢复后，不要要求用户重复解释 SEE 的命令与工作流程。" in markdown
    assert "无论 SEE 迭代自身还是迭代其它本地工程" in markdown
    assert "迭代其它工程时的同步要求" in markdown
    assert "当前目标工程路径" in markdown
    assert "当前目标工程测试命令" in markdown
    assert "生成补丁前必须以用户当前本地文件内容为准" in markdown
    assert "preview-patch 只代表安全扫描通过，不代表补丁格式可应用" in markdown
    assert "git apply --check" in markdown
    assert any(item["command"] == "python see.py import-response model_response.md" for item in sync["commands"])
    assert any(item["command"] == "python see.py snapshot" for item in sync["commands"])
    assert any("git apply --check" in item["command"] for item in sync["commands"])
    assert sync["requires_git_apply_check"] is True
    assert sync["requires_current_file_context"] is True


def test_snapshot_is_registered_in_cli_structure() -> None:
    cli_source = Path("see/cli.py").read_text(encoding="utf-8")
    assert '@app.command("snapshot")' in cli_source
    assert '"snapshot": lambda args: snapshot_command(),' in cli_source
    assert 'args[1] == "snapshot"' not in cli_source
