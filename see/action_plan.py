from __future__ import annotations

from pathlib import Path
from typing import Any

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


def render_action_plan_markdown(plan: dict[str, Any]) -> str:
    return f"""# Action Plan

## Current State

- Run ID: {plan.get("run_id")}
- Round: {plan.get("round")}
- Round Status: {plan.get("round_status")}

## Recommended Action

{plan.get("recommended_action")}

## Recommended Commands

{_bullet_list(plan.get("recommended_commands", []))}

## Requires User Confirmation

{plan.get("requires_user_confirmation")}

## Risk Level

{plan.get("risk_level")}

## Reason

{plan.get("reason")}

## Evidence Files

{_bullet_list(plan.get("evidence_files", []))}

## Warnings

{_bullet_list(plan.get("warnings", []))}

## Boundaries

- No model API calls.
- No webpage reading.
- No webpage control.
- No automatic apply.
- No automatic test.
- No automatic git commit.
- Dashboard does not execute commands.
"""


def _bullet_list(items: list[str]) -> str:
    if not items:
        return "- None"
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
