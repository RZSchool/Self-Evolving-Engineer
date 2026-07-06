from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli
from see.dashboard_builder import _commands_for_status, build_dashboard


def make_dashboard_run(tmp_path: Path) -> Path:
    run_id = "20260629_120000_dashboard"
    run_path = tmp_path / ".see" / "runs" / run_id
    round_path = run_path / "round_001"
    round_path.mkdir(parents=True)
    (tmp_path / ".see" / "current_run.txt").write_text(run_id + "\n", encoding="utf-8")
    (run_path / "run_meta.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "task": "build dashboard",
                "status": "running",
                "started_at": "2026-06-29T12:00:00",
                "current_round": 1,
                "max_rounds": 5,
                "project_root": str(tmp_path),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (round_path / "10_result.json").write_text(
        json.dumps(
            {
                "round": 1,
                "status": "collected",
                "patch_saved": True,
                "patch_extracted": True,
                "patch_applied": False,
                "tests_passed": None,
                "failed_command": None,
                "exit_code": None,
                "next_action": "run python see.py apply",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (round_path / "01_ask_chatgpt.md").write_text("# Ask\nPlease patch.\n", encoding="utf-8")
    (round_path / "04_response_patch.diff").write_text(
        "diff --git a/a.py b/a.py\n"
        "index 1111111..2222222 100644\n"
        "--- a/a.py\n"
        "+++ b/a.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new\n",
        encoding="utf-8",
    )
    (round_path / "08_test_after.log").write_text("Tests not run.\n", encoding="utf-8")
    (round_path / "09_round_report.md").write_text("# Round 001 Report\n", encoding="utf-8")
    return run_path


def test_dashboard_generates_index_html(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html_path = build_dashboard(tmp_path)
    assert html_path == tmp_path / ".see" / "dashboard" / "index.html"
    assert html_path.exists()
    html = html_path.read_text(encoding="utf-8")
    assert "SEE Dashboard" in html
    assert "Project Summary" in html


def test_dashboard_contains_round_status(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "Round 001" in html or "第 001 轮" in html
    assert "collected" in html or "已收集上下文" in html or "已收集上下文" in html
    assert "run python see.py apply" in html


def test_dashboard_marks_missing_files(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "03_model_response_raw.md" in html
    assert "missing" in html or "缺失" in html
    assert "exists" in html or "已存在" in html


def test_dashboard_result_json(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    build_dashboard(tmp_path)
    result_path = tmp_path / ".see" / "dashboard" / "dashboard_result.json"
    assert result_path.exists()
    data = json.loads(result_path.read_text(encoding="utf-8"))
    assert data["status"] == "generated"
    assert data["run_id"] == "20260629_120000_dashboard"
    assert data["dashboard_path"] == ".see/dashboard/index.html"
    assert data["rounds_count"] == 1


def test_dashboard_cli_command(tmp_path: Path) -> None:
    init_and_start(tmp_path, task="dashboard cli")
    result = run_cli(tmp_path, "dashboard")
    assert result.returncode == 0, result.stdout
    assert (tmp_path / ".see" / "dashboard" / "index.html").exists()
    assert (tmp_path / ".see" / "dashboard" / "dashboard_result.json").exists()


def test_dashboard_empty_state_generates_html(tmp_path: Path) -> None:
    html_path = build_dashboard(tmp_path)
    assert html_path.exists()
    html = html_path.read_text(encoding="utf-8")
    assert "No current SEE run found" in html
    assert "python see.py start" in html


def test_dashboard_result_json_empty_state(tmp_path: Path) -> None:
    build_dashboard(tmp_path)
    data = json.loads((tmp_path / ".see" / "dashboard" / "dashboard_result.json").read_text(encoding="utf-8"))
    assert data["status"] == "empty"
    assert data["reason"] == "no_current_run"
    assert data["dashboard_path"] == ".see/dashboard/index.html"


def test_dashboard_run_id_not_found(tmp_path: Path) -> None:
    html_path = build_dashboard(tmp_path, run_id="missing_run")
    html = html_path.read_text(encoding="utf-8")
    data = json.loads((tmp_path / ".see" / "dashboard" / "dashboard_result.json").read_text(encoding="utf-8"))
    assert "Run not found: missing_run" in html
    assert data["status"] == "error"
    assert data["reason"] == "run_not_found"
    assert data["run_id"] == "missing_run"


def test_dashboard_run_id_success(tmp_path: Path) -> None:
    run_path = make_dashboard_run(tmp_path)
    (tmp_path / ".see" / "current_run.txt").unlink()
    html_path = build_dashboard(tmp_path, run_id=run_path.name)
    data = json.loads((tmp_path / ".see" / "dashboard" / "dashboard_result.json").read_text(encoding="utf-8"))
    assert html_path.exists()
    assert data["status"] == "generated"
    assert data["run_id"] == run_path.name


def test_dashboard_contains_copy_buttons(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "copyPre('tab-content')" in html
    assert "Copy Extracted Diff" in html
    assert html.count(">Copy<") >= 2


def test_dashboard_contains_manual_response_helper(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "Manual Model Response Helper" in html
    assert "<textarea" in html
    assert "Extract Diff Preview" in html
    assert "python see.py paste" in html


def test_dashboard_contains_tabs(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    for label in ["Ask", "Copy To Model", "Patch", "Test Log", "Round Report"]:
        assert label in html


def test_dashboard_open_uses_local_html_uri(tmp_path: Path, monkeypatch) -> None:
    make_dashboard_run(tmp_path)
    opened: list[str] = []

    def fake_open(uri: str) -> bool:
        opened.append(uri)
        return True

    monkeypatch.setattr("see.dashboard_builder.webbrowser.open", fake_open)
    html_path = build_dashboard(tmp_path, open_browser=True)
    assert opened == [html_path.resolve().as_uri()]


def test_dashboard_includes_command_guide(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "Command Guide" in html
    assert "python see.py preview-patch" in html
    assert "static dashboard never executes local commands" in html


def test_dashboard_includes_patch_preview_files(tmp_path: Path) -> None:
    run_path = make_dashboard_run(tmp_path)
    round_path = run_path / "round_001"
    (round_path / "patch_preview.md").write_text("# Patch Preview\n\nsafe\n", encoding="utf-8")
    (round_path / "patch_preview.json").write_text('{"status": "safe"}\n', encoding="utf-8")
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "Patch Preview / Safety Preview" in html
    assert "patch_preview.md" in html
    assert "patch_preview.json" in html
    assert "# Patch Preview" in html or "# 补丁预览" in html


def test_dashboard_has_three_column_layout(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "Local Execution" in html
    assert "Evidence Workspace" in html
    assert "Web Model Assistant" in html


def test_dashboard_right_panel_has_external_model_links(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "ChatGPT" in html
    assert "DeepSeek" in html
    assert "Gemini" in html
    assert 'target="_blank"' in html
    assert 'rel="noopener noreferrer"' in html


def test_dashboard_boundary_notice(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "SEE does not read, scrape, or control model webpages." in html
    assert "Dashboard cannot execute local commands." in html


def test_dashboard_result_three_column_metadata(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    build_dashboard(tmp_path)
    data = json.loads((tmp_path / ".see" / "dashboard" / "dashboard_result.json").read_text(encoding="utf-8"))
    assert data["layout"] == "three_column_static_workbench"
    assert data["left_panel"] is True
    assert data["center_panel"] is True
    assert data["right_panel"] is True
    assert data["web_model_links"] is True
    assert data["executes_local_commands"] is False
    assert data["embeds_model_webpages"] is False


def test_dashboard_evidence_tabs_include_action_plan_and_result_json(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    for label in [
        "提问文件",
        "复制给模型",
        "模型原始回复",
        "补丁",
        "补丁预览",
        "修改前 Diff",
        "修改后 Diff",
        "测试日志",
        "本轮报告",
        "最终报告",
        "下一步建议 JSON",
        "结果 JSON",
    ]:
        assert label in html


def test_dashboard_no_iframe(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "<iframe" not in html.lower()


def test_dashboard_diff_highlighting_classes(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "diff-added" in html
    assert "diff-removed" in html
    assert "diff-hunk" in html
    assert "diff-file" in html
    assert "diff-meta" in html


def test_dashboard_state_flow(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "State Flow" in html or "状态流程" in html
    assert "created" in html or "已创建" in html
    assert "collected" in html or "已收集上下文" in html or "已收集上下文" in html
    assert "response_saved" in html or "已保存模型回复" in html
    assert "patch_extracted" in html or "已提取补丁" in html
    assert "patch_applied" in html or "补丁已应用" in html
    assert "tests_passed" in html or "测试通过" in html
    assert "tests_failed" in html or "测试失败" in html
    assert "reported" in html or "已生成报告" in html
    assert "state-current" in html


def test_dashboard_package_health(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    data = json.loads((tmp_path / ".see" / "dashboard" / "dashboard_result.json").read_text(encoding="utf-8"))
    assert "Package Health" in html
    assert data["package_health"] in {"healthy", "warning", "incomplete"}


def test_dashboard_file_status_classes(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "file-exists" in html
    assert "file-missing" in html


def test_dashboard_action_plan_risk_classes(tmp_path: Path) -> None:
    run_path = make_dashboard_run(tmp_path)
    round_path = run_path / "round_001"
    (round_path / "action_plan.json").write_text(
        json.dumps(
            {
                "recommended_action": "apply",
                "recommended_commands": ["python see.py apply"],
                "risk_level": "high",
                "blocked": False,
                "requires_user_confirmation": True,
            }
        ),
        encoding="utf-8",
    )
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "risk-low" in html
    assert "risk-medium" in html
    assert "risk-high" in html
    assert "Requires User Confirmation" in html or "是否需要用户确认" in html


def test_dashboard_blocked_patch_warning(tmp_path: Path) -> None:
    run_path = make_dashboard_run(tmp_path)
    round_path = run_path / "round_001"
    (round_path / "action_plan.json").write_text(
        json.dumps({"risk_level": "high", "blocked": True, "requires_user_confirmation": True}),
        encoding="utf-8",
    )
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "blocked-true" in html
    assert "Do not apply this patch. Regenerate or review manually." in html or "当前补丁不可应用" in html


def test_dashboard_result_readability_metadata(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    build_dashboard(tmp_path)
    data = json.loads((tmp_path / ".see" / "dashboard" / "dashboard_result.json").read_text(encoding="utf-8"))
    assert data["diff_highlighting"] is True
    assert data["state_flow"] is True
    assert data["action_plan_risk_visible"] is True
    assert data["executes_local_commands"] is False
    assert data["embeds_model_webpages"] is False


def test_dashboard_still_has_no_iframe(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "<iframe" not in html.lower()


def test_dashboard_contains_chinese_localizer_labels(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "本地执行区" in html
    assert "证据工作区" in html
    assert "网页模型助手" in html
    assert "不读取" in html
    assert "不控制" in html
    assert "不调用模型 API" in html
    assert "不执行本地命令" in html


def test_dashboard_patch_check_failed_commands_do_not_apply() -> None:
    commands = _commands_for_status("patch_check_failed")
    assert "python see.py import-response model_response.md" in commands
    assert "python see.py preview-patch" in commands
    assert "python see.py apply" not in commands


def test_dashboard_patch_extracted_requires_preview_before_apply() -> None:
    commands = _commands_for_status("patch_extracted")
    assert commands == ["python see.py preview-patch"]


def test_dashboard_chinese_missing_file_explanations(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "尚未导入模型回复" in html or "缺失" in html
    assert "测试日志" in html or "08_test_after.log" in html or "Tests not run" in html


def test_dashboard_chinese_rendering_preserves_machine_classes(tmp_path: Path) -> None:
    make_dashboard_run(tmp_path)
    html = build_dashboard(tmp_path).read_text(encoding="utf-8")
    assert "file-exists" in html
    assert "file-missing" in html
    assert "file-已存在" not in html
    assert "file-缺失" not in html
