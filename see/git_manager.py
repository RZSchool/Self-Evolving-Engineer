from __future__ import annotations

import subprocess
from pathlib import Path

from .command_runner import CommandResult


def _run_git(project_root: Path, args: list[str]) -> CommandResult:
    command = "git " + " ".join(args)
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=project_root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        return CommandResult(command=command, exit_code=completed.returncode, output=completed.stdout)
    except Exception as exc:  # noqa: BLE001
        return CommandResult(command=command, exit_code=1, output=f"git command failed to start: {exc}\n", degraded=True)


def detect_git_repo(project_root: Path) -> bool:
    result = _run_git(project_root, ["rev-parse", "--is-inside-work-tree"])
    return result.exit_code == 0 and result.output.strip().lower() == "true"


def _degraded(command: str, project_root: Path, label: str) -> CommandResult:
    return CommandResult(
        command=command,
        exit_code=1,
        output=f"[degraded mode] {label}: {project_root} is not a git repository.\n",
        degraded=True,
    )


def git_status(project_root: Path) -> CommandResult:
    if not detect_git_repo(project_root):
        return _degraded("git status --short", project_root, "Unable to collect git status")
    return _run_git(project_root, ["status", "--short"])


def git_diff(project_root: Path) -> CommandResult:
    if not detect_git_repo(project_root):
        return _degraded("git diff", project_root, "Unable to collect git diff")
    return _run_git(project_root, ["diff"])


def git_diff_stat(project_root: Path) -> CommandResult:
    if not detect_git_repo(project_root):
        return _degraded("git diff --stat", project_root, "Unable to collect git diff stat")
    return _run_git(project_root, ["diff", "--stat"])


def git_apply_check(project_root: Path, patch_path: Path) -> CommandResult:
    if not detect_git_repo(project_root):
        return _degraded(f"git apply --check {patch_path}", project_root, "Unable to check patch")
    return _run_git(project_root, ["apply", "--check", str(patch_path)])


def git_apply(project_root: Path, patch_path: Path) -> CommandResult:
    if not detect_git_repo(project_root):
        return _degraded(f"git apply {patch_path}", project_root, "Unable to apply patch")
    return _run_git(project_root, ["apply", str(patch_path)])


def changed_files_from_diff(diff_text: str) -> list[str]:
    files: list[str] = []
    for line in diff_text.splitlines():
        if not line.startswith("diff --git "):
            continue
        parts = line.split()
        if len(parts) >= 4:
            path = parts[3]
            if path.startswith("b/"):
                path = path[2:]
            files.append(path)
    return sorted(set(files))
