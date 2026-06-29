from __future__ import annotations

import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

from .patch_store import deleted_file_count, patch_paths
from .project_reader import matches_any
from .text_utils import normalize_patch_newlines

DANGEROUS_COMMAND_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\bdel\s+/s\b",
    r"\bformat\b",
    r"\bshutdown\b",
    r"\bcurl\b.*\|\s*sh\b",
    r"\bwget\b.*\|\s*sh\b",
]


def _is_absolute_or_system_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    if normalized.startswith("/"):
        return True
    if PureWindowsPath(path).is_absolute():
        return True
    first = PurePosixPath(normalized).parts[:1]
    return bool(first and first[0].lower() in {"windows", "system32", "program files", "program files (x86)"} )


def scan_patch_safety(patch_text: str, config: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    text = normalize_patch_newlines(patch_text)
    if "GIT binary patch" in text or "Binary files " in text:
        reasons.append("binary patch is blocked")
    sensitive_patterns = list(config.get("sensitive_patterns", []))
    for rel in patch_paths(text):
        normalized = rel.replace("\\", "/")
        name = PurePosixPath(normalized).name
        if normalized == ".env" or normalized.endswith("/.env"):
            reasons.append(f"modifies .env file: {normalized}")
        if matches_any(name, sensitive_patterns) or matches_any(normalized, sensitive_patterns):
            reasons.append(f"modifies sensitive file: {normalized}")
        if normalized == ".see/runs" or normalized.startswith(".see/runs/"):
            reasons.append(f"modifies .see/runs history: {normalized}")
        if normalized == ".git" or normalized.startswith(".git/"):
            reasons.append(f"modifies .git directory: {normalized}")
        if _is_absolute_or_system_path(rel):
            reasons.append(f"modifies absolute or system path: {rel}")
    if deleted_file_count(text) >= 5:
        reasons.append("deletes too many files")
    deleted_lines = sum(1 for line in text.splitlines() if line.startswith("-") and not line.startswith("---"))
    added_lines = sum(1 for line in text.splitlines() if line.startswith("+") and not line.startswith("+++"))
    if deleted_lines > 1000 or (deleted_lines > 200 and deleted_lines > added_lines * 5):
        reasons.append(f"large deletion is blocked: {deleted_lines} deleted lines, {added_lines} added lines")
    for pattern in DANGEROUS_COMMAND_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL):
            reasons.append(f"dangerous command pattern blocked: {pattern}")
    return not reasons, sorted(set(reasons))
