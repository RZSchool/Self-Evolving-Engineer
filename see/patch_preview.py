from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import load_config
from .patch_store import patch_paths
from .run_state import current_round_dir, current_run_dir
from .safety import scan_patch_safety
from .text_utils import iso_now, read_text, write_json, write_text


def classify_patch_files(patch_text: str) -> tuple[list[str], list[str], list[str], list[str]]:
    changed: set[str] = set()
    added: set[str] = set()
    deleted: set[str] = set()
    current_file: str | None = None
    for line in patch_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            current_file = None
            if len(parts) >= 4:
                path = parts[3]
                current_file = path[2:] if path.startswith("b/") else path
                changed.add(current_file)
        elif line.startswith("new file mode ") and current_file:
            added.add(current_file)
        elif line.startswith("deleted file mode ") and current_file:
            deleted.add(current_file)
    changed.update(patch_paths(patch_text))
    modified = changed - added - deleted
    return sorted(changed), sorted(added), sorted(modified), sorted(deleted)


def build_patch_preview(project_root: Path, round_path: Path) -> dict[str, Any]:
    patch_file = round_path / "04_response_patch.diff"
    patch_text = read_text(patch_file)
    if not patch_text.strip():
        raise RuntimeError("Patch file is missing or empty: 04_response_patch.diff")
    config = load_config(project_root)
    safe, reasons = scan_patch_safety(patch_text, config)
    changed, added, modified, deleted = classify_patch_files(patch_text)
    suspicious = [reason for reason in reasons if "dangerous command" in reason]
    status = "safe" if safe else "blocked"
    preview = {
        "status": status,
        "patch_file": "04_response_patch.diff",
        "changed_files": changed,
        "added_files": added,
        "deleted_files": deleted,
        "modified_files": modified,
        "blocked": not safe,
        "blocked_reasons": reasons,
        "suspicious_commands": suspicious,
        "generated_at": iso_now(),
    }
    write_json(round_path / "patch_preview.json", preview)
    write_text(round_path / "patch_preview.md", render_patch_preview_markdown(preview))
    return preview


def render_patch_preview_markdown(preview: dict[str, Any]) -> str:
    blocked = preview.get("blocked")
    next_action = "Do not apply. Inspect blocked reasons." if blocked else "Review preview, then run python see.py apply if acceptable."
    return f"""# Patch Preview

## Status

{preview.get("status")}

## Changed Files

{_bullet_list(preview.get("changed_files", []))}

## Added Files

{_bullet_list(preview.get("added_files", []))}

## Modified Files

{_bullet_list(preview.get("modified_files", []))}

## Deleted Files

{_bullet_list(preview.get("deleted_files", []))}

## Safety Result

Blocked: {blocked}

{_bullet_list(preview.get("blocked_reasons", []))}

## Next Action

{next_action}
"""


def _bullet_list(items: list[str]) -> str:
    if not items:
        return "- None"
    return "\n".join(f"- {item}" for item in items)


def preview_current_patch(root: Path) -> tuple[Path, dict[str, Any]]:
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    return round_path, build_patch_preview(root, round_path)
