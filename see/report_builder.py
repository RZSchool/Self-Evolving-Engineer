from __future__ import annotations

from pathlib import Path

from .git_manager import git_diff_stat
from .paths import result_path, run_meta_path
from .run_state import load_result, update_result
from .text_utils import read_json, read_text, write_text, write_json

ROUND_FILES = [
    "01_ask_chatgpt.md",
    "02_copy_to_model.txt",
    "03_model_response_raw.md",
    "04_response_patch.diff",
    "05_git_diff_before.diff",
    "06_git_diff_after.diff",
    "07_test_before.log",
    "08_test_after.log",
    "09_round_report.md",
    "10_result.json",
    "apply_result.log",
    "changed_files.txt",
    "project_tree.txt",
    "selected_files.md",
    "git_status.txt",
    "collect_result.json",
]


def write_round_report(run_path: Path, round_path: Path) -> None:
    meta = read_json(run_meta_path(run_path))
    result = load_result(round_path)
    round_number = int(round_path.name.split("_")[-1])
    generated = [name for name in ROUND_FILES if (round_path / name).exists()]
    raw_saved = (round_path / "03_model_response_raw.md").exists()
    patch_saved = bool(read_text(round_path / "04_response_patch.diff").strip())
    changed = read_text(round_path / "changed_files.txt", "").strip() or "No changed files recorded."
    content = f"""# Round {round_number:03d} Report

## Task

{meta.get("task", "")}

## Round Status

{result.get("status", "created")}

## Files Generated

{chr(10).join(f"- {name}" for name in generated)}

## Model Response

{"Saved in 03_model_response_raw.md" if raw_saved else "No model response saved yet."}

## Patch

{"Saved in 04_response_patch.diff" if patch_saved else "No patch extracted yet."}

## Changed Files

```text
{changed}
```

## Test Result

{result.get("tests_passed")}

## Evidence Files

- 01_ask_chatgpt.md
- 03_model_response_raw.md
- 04_response_patch.diff
- 06_git_diff_after.diff
- 08_test_after.log
- 09_round_report.md
- 10_result.json

## Next Action

{result.get("next_action", "")}
"""
    write_text(round_path / "09_round_report.md", content)


def build_final_report(project_root: Path, run_path: Path) -> Path:
    meta = read_json(run_meta_path(run_path))
    rounds = sorted(path for path in run_path.glob("round_*") if path.is_dir())
    diff_stat = git_diff_stat(project_root)
    lines = [
        "# SEE Final Report",
        "",
        "## Task",
        "",
        str(meta.get("task", "")),
        "",
        "## Run ID",
        "",
        str(meta.get("run_id", run_path.name)),
        "",
        "## Status",
        "",
        str(meta.get("status", "running")),
        "",
        "## Started At",
        "",
        str(meta.get("started_at", "")),
        "",
        "## Current Round",
        "",
        str(meta.get("current_round", "")),
        "",
        "## Round Summary",
        "",
        "| Round | Status | Patch | Applied | Tests | Report |",
        "|---|---|---|---|---|---|",
    ]
    for round_path in rounds:
        result = load_result(round_path)
        patch = round_path / "04_response_patch.diff"
        report = round_path / "09_round_report.md"
        lines.append(
            f"| {round_path.name} | {result.get('status')} | {patch} | {result.get('patch_applied')} | "
            f"{result.get('tests_passed')} | {report} |"
        )
    lines.extend(["", "## Evidence Files", ""])
    for round_path in rounds:
        lines.append(f"### {round_path.name}")
        for filename in [
            "01_ask_chatgpt.md",
            "03_model_response_raw.md",
            "04_response_patch.diff",
            "06_git_diff_after.diff",
            "08_test_after.log",
            "09_round_report.md",
            "10_result.json",
        ]:
            lines.append(f"- {round_path / filename}")
        lines.append("")
    lines.extend(
        [
            "## Final Git Diff Stat",
            "",
            "```text",
            diff_stat.output,
            "```",
            "",
            "## Risks",
            "",
            "- No git commit was created automatically.",
            "- Safety scan is static and heuristic, not a proof of safety.",
            "- Model-generated patches may still be incorrect.",
            "",
            "## Suggested Commit Message",
            "",
            "```text",
            f"SEE: {str(meta.get('task', 'update')).strip()[:72]}",
            "```",
        ]
    )
    report_path = run_path / "final_report.md"
    write_text(report_path, "\n".join(lines) + "\n")
    if rounds:
        last_round = rounds[-1]
        update_result(last_round, status="reported", next_action="review final_report.md and commit manually")
    meta["status"] = "reported"
    write_json(run_meta_path(run_path), meta)
    return report_path
