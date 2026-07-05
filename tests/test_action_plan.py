from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli
from see.action_plan import generate_action_plan
from see.command_runner import CommandResult
from see.dashboard_builder import build_dashboard


def set_result(run_path: Path, **updates) -> Path:
    round_path = run_path / "round_001"
    result_path = round_path / "10_result.json"
    data = json.loads(result_path.read_text(encoding="utf-8"))
    data.update(updates)
    result_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return round_path


def test_plan_for_created_recommends_collect(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    round_path, plan = generate_action_plan(tmp_path)
    assert round_path == run_path / "round_001"
    assert plan["recommended_action"] == "collect_context"
    assert "python see.py collect" in plan["recommended_commands"]
    assert plan["risk_level"] == "low"


def test_plan_for_collected_recommends_import_response(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="collected")
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "import_model_response"
    assert plan["recommended_commands"] == ["python see.py import-response model_response.md"]


def test_plan_for_patch_extracted_recommends_preview_patch(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="patch_extracted", patch_extracted=True)
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "preview_patch"
    assert "python see.py preview-patch" in plan["recommended_commands"]
    assert plan["risk_level"] == "medium"


def test_plan_for_patch_preview_blocked_recommends_regenerate(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    round_path = set_result(run_path, status="patch_extracted", patch_extracted=True)
    (round_path / "patch_preview.json").write_text(
        json.dumps({"blocked": True, "blocked_reasons": ["modifies .env"]}),
        encoding="utf-8",
    )
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "regenerate_patch"
    assert plan["blocked"] is True
    assert plan["risk_level"] == "high"
    assert "modifies .env" in plan["warnings"]


def test_plan_for_patch_preview_safe_recommends_apply(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    round_path = set_result(run_path, status="patch_extracted", patch_extracted=True)
    (round_path / "patch_preview.json").write_text(json.dumps({"blocked": False}), encoding="utf-8")
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "apply_patch_after_review"
    assert plan["recommended_commands"] == ["python see.py apply"]


def test_plan_for_patch_applied_recommends_test(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="patch_applied", patch_applied=True)
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "run_tests"
    assert plan["recommended_commands"] == ["python see.py test"]


def test_plan_for_tests_failed_recommends_next(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="tests_failed", tests_passed=False)
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "generate_next_round"
    assert "python see.py next" in plan["recommended_commands"]


def test_plan_generates_json_and_md(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "plan")
    assert result.returncode == 0, result.stdout
    round_path = run_path / "round_001"
    assert (round_path / "action_plan.json").exists()
    assert (round_path / "action_plan.md").exists()
    data = json.loads((round_path / "action_plan.json").read_text(encoding="utf-8"))
    markdown = (round_path / "action_plan.md").read_text(encoding="utf-8")
    assert data["status"] == "generated"
    assert "# 下一步建议" in markdown
    assert "## 建议命令" in markdown


def test_dashboard_includes_action_plan(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    generate_action_plan(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "下一步建议" in html
    assert "action_plan.md" in html
    assert "recommended_action" in html or "collect_context" in html
    assert "python see.py collect" in html


def test_plan_for_reported_recommends_manual_commit_review(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="reported")
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "manual_commit_review"
    assert "commit manually" in plan["recommended_commands"][0]


def test_plan_for_patch_check_failed_does_not_recommend_apply(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="patch_check_failed", patch_extracted=True, patch_applied=False)
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "regenerate_patch_after_check_failed"
    assert "python see.py apply" not in plan["recommended_commands"]


def test_action_plan_markdown_is_chinese_and_uses_empty_warning_label(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "plan")
    assert result.returncode == 0, result.stdout
    markdown = (run_path / "round_001" / "action_plan.md").read_text(encoding="utf-8")
    assert "# 下一步建议" in markdown
    assert "## 当前状态" in markdown
    assert "## 建议命令" in markdown
    assert "## 原因" in markdown
    assert "## 边界" in markdown
    assert "低" in markdown
    assert "- 无" in markdown
    assert "## Current State" not in markdown
    assert "## Recommended Commands" not in markdown
    assert "## Reason" not in markdown
    assert "Risk Level" not in markdown
    assert "- None" not in markdown


def test_reported_clean_git_worktree_marks_round_complete(tmp_path: Path, monkeypatch) -> None:
    run_path = init_and_start(tmp_path)
    set_result(run_path, status="reported")

    def fake_git_status(_root: Path) -> CommandResult:
        return CommandResult(command="git status --short", exit_code=0, output="")

    monkeypatch.setattr("see.action_plan.git_status", fake_git_status)
    _round_path, plan = generate_action_plan(tmp_path)
    assert plan["recommended_action"] == "round_complete_clean_worktree"
    assert 'python see.py start "your next task"' in plan["recommended_commands"]
    markdown = (run_path / "round_001" / "action_plan.md").read_text(encoding="utf-8")
    assert "本轮已完成，可以开始下一轮任务" in markdown
    assert "git 工作区干净" in markdown
    assert "人工检查后手动提交" not in markdown
