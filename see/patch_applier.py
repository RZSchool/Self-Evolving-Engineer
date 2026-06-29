from __future__ import annotations

from pathlib import Path
from typing import Any

from .git_manager import changed_files_from_diff, git_apply, git_apply_check, git_diff
from .patch_store import patch_paths
from .run_state import load_result, update_result
from .safety import scan_patch_safety
from .text_utils import read_text, write_text


def apply_patch(project_root: Path, round_path: Path, config: dict[str, Any]) -> bool:
    result = load_result(round_path)
    if result.get("patch_extracted") is not True:
        write_text(round_path / "apply_result.log", "Apply blocked: patch_extracted=true is required.\n")
        update_result(round_path, status="patch_check_failed", patch_applied=False, next_action="paste a valid unified diff patch")
        return False
    patch_path = round_path / "04_response_patch.diff"
    patch_text = read_text(patch_path)
    if not patch_text.strip():
        write_text(round_path / "apply_result.log", "Patch file is missing or empty.\n")
        update_result(round_path, status="patch_check_failed", patch_applied=False, next_action="paste a valid unified diff patch")
        return False
    before = git_diff(project_root)
    write_text(round_path / "05_git_diff_before.diff", before.output)
    safe, reasons = scan_patch_safety(patch_text, config)
    if not safe:
        log = "Patch blocked by safety scan:\n" + "\n".join(f"- {reason}" for reason in reasons) + "\n"
        write_text(round_path / "apply_result.log", log)
        update_result(
            round_path,
            status="patch_blocked",
            patch_applied=False,
            blocked_reason=reasons,
            next_action="inspect blocked patch",
        )
        return False
    check = git_apply_check(project_root, patch_path)
    if check.exit_code != 0:
        write_text(round_path / "apply_result.log", check.as_log() + "\n")
        update_result(
            round_path,
            status="patch_check_failed",
            patch_applied=False,
            failed_command=check.command,
            exit_code=check.exit_code,
            next_action="paste a corrected patch",
        )
        return False
    applied = git_apply(project_root, patch_path)
    write_text(round_path / "apply_result.log", check.as_log() + "\n\n" + applied.as_log() + "\n")
    after = git_diff(project_root)
    write_text(round_path / "06_git_diff_after.diff", after.output)
    changed = changed_files_from_diff(after.output) or patch_paths(patch_text)
    write_text(round_path / "changed_files.txt", "\n".join(changed) + ("\n" if changed else ""))
    update_result(
        round_path,
        status="patch_applied" if applied.exit_code == 0 else "patch_check_failed",
        patch_applied=applied.exit_code == 0,
        failed_command=None if applied.exit_code == 0 else applied.command,
        exit_code=applied.exit_code,
        changed_files=changed,
        next_action="run python see.py test" if applied.exit_code == 0 else "paste a corrected patch",
    )
    return applied.exit_code == 0
