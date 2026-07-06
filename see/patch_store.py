from __future__ import annotations

from pathlib import Path

from .text_utils import normalize_patch_newlines, write_text

PATCH_FILE_NAME = "04_response_patch.diff"


def extract_patch(raw_response: str) -> str:
    text = normalize_patch_newlines(raw_response)
    lines = text.split("\n")
    start: int | None = None
    for index, line in enumerate(lines):
        if line.startswith("diff --git "):
            start = index
            break
    if start is None:
        return ""
    patch_lines: list[str] = []
    for line in lines[start:]:
        if line == "```":
            break
        patch_lines.append(line)
    while patch_lines and patch_lines[-1] == "":
        patch_lines.pop()
    return "\n".join(patch_lines) + ("\n" if patch_lines else "")


def save_model_response(round_path: Path, raw_response: str) -> tuple[bool, str]:
    patch = extract_patch(raw_response)
    write_text(round_path / "03_model_response_raw.md", raw_response)
    if patch:
        write_text(round_path / PATCH_FILE_NAME, patch, newline="\n")
    else:
        write_text(round_path / PATCH_FILE_NAME, "", newline="\n")
    return bool(patch), patch


def patch_paths(patch_text: str) -> list[str]:
    paths: list[str] = []
    for line in normalize_patch_newlines(patch_text).splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            for item in parts[2:4]:
                if item.startswith(("a/", "b/")):
                    paths.append(item[2:])
        elif line.startswith(("--- ", "+++ ")):
            item = line[4:].strip()
            if item != "/dev/null" and item.startswith(("a/", "b/")):
                paths.append(item[2:])
    return sorted(set(paths))


def deleted_file_count(patch_text: str) -> int:
    count = 0
    for line in normalize_patch_newlines(patch_text).splitlines():
        if line.startswith("deleted file mode "):
            count += 1
    return count
