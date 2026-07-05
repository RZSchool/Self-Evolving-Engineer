from __future__ import annotations

from pathlib import Path
from typing import Any

from .git_manager import git_status
from .paths import dashboard_dir, result_path, run_meta_path, runs_dir
from .run_state import current_round_dir, current_run_dir, load_result
from .text_utils import iso_now, read_json, read_text, round_name, write_json, write_text


def _base_plan(
    *,
    run_id: str | None,
    round_number: int | None,
    round_status: str,
    recommended_action: str,
    commands: list[str],
    risk_level: str,
    reason: str,
    evidence_files: list[str],
    blocked: bool = False,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "status": "generated",
        "run_id": run_id,
        "round": round_number,
        "round_status": round_status,
        "recommended_action": recommended_action,
        "recommended_commands": commands,
        "requires_user_confirmation": True,
        "risk_level": risk_level,
        "reason": reason,
        "evidence_files": evidence_files,
        "blocked": blocked,
        "warnings": warnings or [],
        "generated_at": iso_now(),
    }


def _project_root_from_round_path(round_path: Path) -> Path:
    try:
        return round_path.parents[3]
    except IndexError:
        return Path.cwd()


def _git_worktree_is_clean(round_path: Path) -> bool:
    status = git_status(_project_root_from_round_path(round_path))
    return status.exit_code == 0 and status.output.strip() == ""


def build_action_plan_data(run_id: str, round_number: int, round_path: Path) -> dict[str, Any]:
    result = load_result(round_path)
    status = str(result.get("status", "created"))
    patch_preview = read_json(round_path / "patch_preview.json")
    if patch_preview.get("blocked") is True:
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="regenerate_patch",
            commands=["python see.py import-response model_response.md"],
            risk_level="high",
            reason="Patch preview indicates the patch is blocked by safety checks. Do not apply it.",
            evidence_files=["patch_preview.json", "patch_preview.md", "04_response_patch.diff"],
            blocked=True,
            warnings=list(patch_preview.get("blocked_reasons", [])),
        )
    if patch_preview and patch_preview.get("blocked") is False and status == "patch_extracted":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="apply_patch_after_review",
            commands=["python see.py apply"],
            risk_level="medium",
            reason="Patch preview did not block the patch. Review the diff, then apply manually if acceptable.",
            evidence_files=["patch_preview.json", "patch_preview.md", "04_response_patch.diff"],
        )
    if status == "created":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="collect_context",
            commands=["python see.py collect", "python see.py dashboard --open"],
            risk_level="low",
            reason="The round exists but context has not been collected yet.",
            evidence_files=["10_result.json"],
        )
    if status == "collected":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="import_model_response",
            commands=["python see.py import-response model_response.md"],
            risk_level="low",
            reason="Ask files have been generated. Send 02_copy_to_model.txt to the web model, then import the response.",
            evidence_files=["02_copy_to_model.txt", "10_result.json"],
        )
    if status == "response_saved" and result.get("patch_extracted") is False:
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="import_valid_patch",
            commands=["python see.py import-response model_response.md"],
            risk_level="low",
            reason="A model response was saved, but no valid unified diff patch was extracted.",
            evidence_files=["03_model_response_raw.md", "10_result.json"],
            warnings=["No valid patch has been extracted."],
        )
    if status == "patch_extracted":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="preview_patch",
            commands=["python see.py preview-patch"],
            risk_level="medium",
            reason="A patch has been extracted but should be previewed before applying.",
            evidence_files=["04_response_patch.diff", "10_result.json"],
        )
    if status == "patch_blocked":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="replace_blocked_patch",
            commands=["python see.py import-response model_response.md"],
            risk_level="high",
            reason="The patch was blocked by safety scanning and must be replaced.",
            evidence_files=["apply_result.log", "04_response_patch.diff", "10_result.json"],
            blocked=True,
            warnings=list(result.get("blocked_reason", [])),
        )
    if status == "patch_check_failed":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="regenerate_patch_after_check_failed",
            commands=["python see.py import-response model_response.md", "python see.py preview-patch"],
            risk_level="medium",
            reason="git apply --check failed. Ask the model for a corrected patch and import it.",
            evidence_files=["apply_result.log", "04_response_patch.diff", "10_result.json"],
            warnings=["Patch check failed."],
        )
    if status == "patch_applied":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="run_tests",
            commands=["python see.py test"],
            risk_level="medium",
            reason="The patch has been applied. Run configured tests before continuing.",
            evidence_files=["06_git_diff_after.diff", "changed_files.txt", "10_result.json"],
        )
    if status == "tests_failed":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="generate_next_round",
            commands=["python see.py next", "python see.py dashboard --open"],
            risk_level="medium",
            reason="Tests failed. Create a new round with failure evidence.",
            evidence_files=["08_test_after.log", "09_round_report.md", "10_result.json"],
            warnings=["Tests failed."],
        )
    if status == "tests_passed":
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="generate_final_report",
            commands=["python see.py report"],
            risk_level="low",
            reason="Tests passed. Generate the final report before manual review and commit.",
            evidence_files=["08_test_after.log", "09_round_report.md", "10_result.json"],
        )
    if status == "reported":
        if _git_worktree_is_clean(round_path):
            return _base_plan(
                run_id=run_id,
                round_number=round_number,
                round_status=status,
                recommended_action="round_complete_clean_worktree",
                commands=['python see.py start "your next task"', "python see.py collect"],
                risk_level="low",
                reason=(
                    "Final report exists and git working tree is clean. "
                    "This round is complete; start the next task when ready."
                ),
                evidence_files=["final_report.md", "09_round_report.md", "10_result.json"],
            )
        return _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status=status,
            recommended_action="manual_commit_review",
            commands=["Review final_report.md and commit manually if satisfied."],
            risk_level="low",
            reason="Final report exists. Review all evidence and commit manually if satisfied.",
            evidence_files=["final_report.md", "09_round_report.md", "10_result.json"],
        )
    return _base_plan(
        run_id=run_id,
        round_number=round_number,
        round_status=status,
        recommended_action="inspect_state",
        commands=["python see.py status", "python see.py dashboard --open"],
        risk_level="medium",
        reason=f"Unrecognized round status: {status}",
        evidence_files=["10_result.json"],
        warnings=[f"Unrecognized round status: {status}"],
    )


STATUS_DISPLAY_ZH = {
    "created": "已创建",
    "collected": "已收集上下文",
    "response_saved": "已保存模型回复",
    "patch_extracted": "已提取补丁",
    "patch_check_failed": "补丁检查失败",
    "patch_blocked": "补丁被安全规则阻止",
    "patch_applied": "补丁已应用",
    "tests_passed": "测试通过",
    "tests_failed": "测试失败",
    "reported": "已生成报告",
    "no_current_run": "无当前运行",
}

ACTION_DISPLAY_ZH = {
    "collect_context": "收集项目上下文",
    "import_model_response": "导入模型回复",
    "import_valid_patch": "导入包含有效补丁的模型回复",
    "preview_patch": "预览补丁并进行安全检查",
    "apply_patch_after_review": "人工检查后应用补丁",
    "regenerate_patch": "重新生成安全补丁",
    "regenerate_patch_after_check_failed": "重新生成或粘贴修正后的补丁",
    "replace_blocked_patch": "替换被安全规则阻止的补丁",
    "run_tests": "运行测试",
    "generate_next_round": "生成下一轮修复任务",
    "generate_final_report": "生成最终报告",
    "manual_commit_review": "人工检查后手动提交",
    "round_complete_clean_worktree": "本轮已完成，可以开始下一轮任务",
    "inspect_state": "检查当前状态",
    "start_run": "开始新的 SEE 运行",
}

RISK_DISPLAY_ZH = {
    "low": "低",
    "medium": "中",
    "high": "高",
    "unknown": "未知",
}

REASON_DISPLAY_ZH = {
    "The round exists but context has not been collected yet.": "当前轮次已创建，但尚未收集上下文。",
    "Ask files have been generated. Send 02_copy_to_model.txt to the web model, then import the response.": (
        "提问文件已生成。请把 02_copy_to_model.txt 发送给网页模型，然后导入模型回复。"
    ),
    "A model response was saved, but no valid unified diff patch was extracted.": (
        "模型回复已保存，但没有提取到有效的 unified diff 补丁。"
    ),
    "A patch has been extracted but should be previewed before applying.": (
        "已提取补丁，但应用前必须先预览并检查安全结果。"
    ),
    "Patch preview indicates the patch is blocked by safety checks. Do not apply it.": (
        "补丁预览显示该补丁被安全检查阻止。不要应用该补丁。"
    ),
    "git apply --check failed. Ask the model for a corrected patch and import it.": (
        "git apply --check 失败。请让模型重新生成修正后的补丁并导入。"
    ),
    "The patch was blocked by safety scanning and must be replaced.": (
        "补丁被安全扫描阻止，必须替换为新的安全补丁。"
    ),
    "The patch has been applied. Run configured tests before continuing.": (
        "补丁已应用。继续之前请运行配置好的测试。"
    ),
    "Tests failed. Create a new round with failure evidence.": (
        "测试失败。请携带失败证据创建下一轮修复任务。"
    ),
    "Tests passed. Generate the final report before manual review and commit.": (
        "测试已通过。请先生成最终报告，再人工检查并提交。"
    ),
    "Final report exists. Review all evidence and commit manually if satisfied.": (
        "最终报告已存在。请检查全部证据文件，确认无误后手动提交。"
    ),
    "Final report exists and git working tree is clean. This round is complete; start the next task when ready.": (
        "最终报告已存在，且 git 工作区干净。本轮已完成，可以开始下一轮任务。"
    ),
}

COMMAND_DISPLAY_ZH = {
    "Review final_report.md and commit manually if satisfied.": "检查 final_report.md，确认无误后手动提交。",
}

BOUNDARY_ITEMS_ZH = [
    "不调用模型 API。",
    "不读取网页。",
    "不控制网页。",
    "不自动应用补丁。",
    "不自动运行测试。",
    "不自动 git commit。",
    "Dashboard 不执行本地命令。",
]


def _display_status(value: Any) -> str:
    text = "" if value is None else str(value)
    return STATUS_DISPLAY_ZH.get(text, text)


def _display_action(value: Any) -> str:
    text = "" if value is None else str(value)
    return ACTION_DISPLAY_ZH.get(text, text)


def _display_risk(value: Any) -> str:
    text = "" if value is None else str(value)
    return RISK_DISPLAY_ZH.get(text, text)


def _display_bool(value: Any) -> str:
    if value is True:
        return "是"
    if value is False:
        return "否"
    if value is None:
        return "未运行"
    return str(value)


def _display_reason(value: Any) -> str:
    text = "" if value is None else str(value)
    return REASON_DISPLAY_ZH.get(text, text)


def _display_command(value: Any) -> str:
    text = "" if value is None else str(value)
    return COMMAND_DISPLAY_ZH.get(text, text)


def _display_warning(value: Any) -> str:
    if value is None:
        return "无"
    text = str(value)
    if text in {"None", "null", ""}:
        return "无"
    translations = {
        "No valid patch has been extracted.": "尚未提取到有效补丁。",
        "Patch check failed.": "补丁检查失败。",
        "Tests failed.": "测试失败。",
    }
    return translations.get(text, text)


def render_action_plan_markdown(plan: dict[str, Any]) -> str:
    warnings = [_display_warning(item) for item in plan.get("warnings", [])]
    commands = [_display_command(item) for item in plan.get("recommended_commands", [])]
    return f"""# 下一步建议

## 当前状态

- 运行 ID: {plan.get("run_id")}
- 轮次: {plan.get("round")}
- 轮次状态: {_display_status(plan.get("round_status"))}

## 建议操作

{_display_action(plan.get("recommended_action"))}

## 建议命令

{_bullet_list(commands)}

## 是否需要用户确认

{_display_bool(plan.get("requires_user_confirmation"))}

## 风险等级

{_display_risk(plan.get("risk_level"))}

## 原因

{_display_reason(plan.get("reason"))}

## 证据文件

{_bullet_list(plan.get("evidence_files", []))}

## 警告

{_bullet_list(warnings)}

## 边界

{_bullet_list(BOUNDARY_ITEMS_ZH)}
"""


def _bullet_list(items: list[str]) -> str:
    if not items:
        return "- 无"
    return "\n".join(f"- {item}" for item in items)


def write_action_plan(round_path: Path, plan: dict[str, Any]) -> None:
    write_json(round_path / "action_plan.json", plan)
    write_text(round_path / "action_plan.md", render_action_plan_markdown(plan))


def generate_action_plan(root: Path, run_id: str | None = None, round_number: int | None = None) -> tuple[Path, dict[str, Any]]:
    try:
        if run_id:
            run_path = runs_dir(root) / run_id
            if not run_path.exists():
                raise RuntimeError(f"Run not found: {run_id}")
        else:
            run_path = current_run_dir(root)
        meta = read_json(run_meta_path(run_path))
        selected_round = int(round_number or meta.get("current_round", 1))
        round_path = run_path / round_name(selected_round)
        if not round_path.exists():
            raise RuntimeError(f"Round not found: {round_name(selected_round)}")
        plan = build_action_plan_data(run_path.name, selected_round, round_path)
        write_action_plan(round_path, plan)
        return round_path, plan
    except RuntimeError as exc:
        out_dir = dashboard_dir(root)
        out_dir.mkdir(parents=True, exist_ok=True)
        plan = _base_plan(
            run_id=run_id,
            round_number=round_number,
            round_status="no_current_run",
            recommended_action="start_run",
            commands=["python see.py init", 'python see.py start "your task"', "python see.py collect"],
            risk_level="low",
            reason=str(exc),
            evidence_files=[],
            warnings=[str(exc)],
        )
        write_json(out_dir / "action_plan.json", plan)
        write_text(out_dir / "action_plan.md", render_action_plan_markdown(plan))
        return out_dir, plan
