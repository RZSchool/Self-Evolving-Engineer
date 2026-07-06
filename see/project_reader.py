from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any


HIGH_VALUE_FILES = ["README.md", "pyproject.toml", "package.json", "requirements.txt", "pytest.ini", "AGENTS.md", "task.txt"]
HIGH_VALUE_DIRS = {"src", "app", "tests"}


def matches_any(value: str, patterns: list[str]) -> bool:
    lower = value.lower()
    return any(fnmatch.fnmatch(lower, pattern.lower()) for pattern in patterns)


def is_excluded(path: Path, root: Path, exclude_dirs: list[str]) -> bool:
    rel_path = path.relative_to(root)
    rel = rel_path.as_posix().lower()
    parts = [part.lower() for part in rel_path.parts]
    normalized_patterns = [item.replace("\\", "/").strip("/").lower() for item in exclude_dirs]
    for pattern in normalized_patterns:
        if not pattern:
            continue
        if "/" in pattern:
            if rel == pattern or rel.startswith(pattern + "/"):
                return True
            continue
        if pattern in parts:
            return True
    return False


def is_excluded_file(path: Path, root: Path, patterns: list[str]) -> bool:
    rel = path.relative_to(root).as_posix()
    return matches_any(path.name, patterns) or matches_any(rel, patterns)


def is_sensitive(path: Path, root: Path, patterns: list[str]) -> bool:
    rel = path.relative_to(root).as_posix()
    return matches_any(path.name, patterns) or matches_any(rel, patterns)


def is_probably_binary(path: Path) -> bool:
    try:
        sample = path.read_bytes()[:2048]
    except OSError:
        return True
    return b"\x00" in sample


def _priority(path: Path, root: Path) -> tuple[int, str]:
    rel = path.relative_to(root).as_posix()
    if path.name in HIGH_VALUE_FILES:
        return (0, rel.lower())
    if path.relative_to(root).parts and path.relative_to(root).parts[0] in HIGH_VALUE_DIRS:
        return (1, rel.lower())
    return (2, rel.lower())


def iter_project_files(root: Path, config: dict[str, Any]) -> tuple[list[Path], int]:
    include_patterns = list(config.get("include_patterns", []))
    exclude_dirs = list(config.get("exclude_dirs", []))
    exclude_files = list(config.get("exclude_files", []))
    sensitive_patterns = list(config.get("sensitive_patterns", []))
    skipped = 0
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if is_excluded(path, root, exclude_dirs):
            skipped += 1
            continue
        if is_excluded_file(path, root, exclude_files):
            skipped += 1
            continue
        rel = path.relative_to(root).as_posix()
        if is_sensitive(path, root, sensitive_patterns) or is_probably_binary(path):
            skipped += 1
            continue
        if matches_any(path.name, include_patterns) or matches_any(rel, include_patterns):
            files.append(path)
        else:
            skipped += 1
    return sorted(files, key=lambda item: _priority(item, root)), skipped


def build_project_tree(root: Path, config: dict[str, Any], max_entries: int = 500) -> tuple[str, bool]:
    exclude_dirs = list(config.get("exclude_dirs", []))
    exclude_files = list(config.get("exclude_files", []))
    sensitive_patterns = list(config.get("sensitive_patterns", []))
    lines = [root.name or str(root)]
    truncated = False
    count = 0
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix().lower()):
        if count >= max_entries:
            truncated = True
            break
        if is_excluded(path, root, exclude_dirs):
            continue
        if path.is_file() and is_excluded_file(path, root, exclude_files):
            continue
        if path.is_file() and is_sensitive(path, root, sensitive_patterns):
            continue
        rel = path.relative_to(root)
        depth = len(rel.parts) - 1
        prefix = "  " * depth + "- "
        suffix = "/" if path.is_dir() else ""
        lines.append(f"{prefix}{path.name}{suffix}")
        count += 1
    if truncated:
        lines.append(f"... truncated at {max_entries} entries")
    return "\n".join(lines) + "\n", truncated


def build_selected_files(root: Path, config: dict[str, Any]) -> tuple[str, list[str], int]:
    max_files = int(config.get("max_selected_files", 80))
    max_lines = int(config.get("single_file_max_lines", 300))
    files, skipped = iter_project_files(root, config)
    selected = files[:max_files]
    skipped += max(0, len(files) - len(selected))
    sections: list[str] = []
    rel_paths: list[str] = []
    for path in selected:
        rel = path.relative_to(root).as_posix()
        rel_paths.append(rel)
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError as exc:
            skipped += 1
            sections.append(f"## {rel}\n\nUnable to read file: {exc}\n")
            continue
        body = "\n".join(lines[:max_lines])
        note = f"\n\n[truncated: showing first {max_lines} of {len(lines)} lines]\n" if len(lines) > max_lines else ""
        sections.append(f"## {rel}\n\n```text\n{body}\n```\n{note}")
    return ("\n".join(sections) if sections else "No files selected.\n"), rel_paths, skipped
