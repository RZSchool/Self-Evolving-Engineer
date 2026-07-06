from __future__ import annotations

from pathlib import Path

from .text_utils import read_text, round_name

ASK_TAIL = """Please provide a directly importable Markdown file named model_response.md when your interface supports file delivery.
model_response.md must contain the unified diff patch as its main content.
The user should be able to run: python see.py import-response model_response.md

If your interface cannot create files, output only a unified diff patch that the user can save as model_response.md.
Do not output explanations.
Do not output complete files.
Do not modify unrelated files.
Do not skip tests.
Do not remove existing functionality.
Do not modify .env, keys, cookies, or tokens.
Do not modify .see/runs history.
The patch should create or update a root-level response.md file.
response.md is the human synchronization note for this model response.
Replace response.md with the current response summary; do not append old round history.
Do not output response.md as a separate Markdown block outside the patch.
Do not require a visible diff code block before the patch.
If the user wants to inspect the actual patch, they can open 04_response_patch.diff.

response.md should include:

# response.md

## Context Recovery Summary

## Patch Summary

## Files Changed

## Tests / Not Run

## Risks

## Next Steps

If information is insufficient, make only the smallest safe patch.
"""


def previous_round_summary(run_path: Path, current_round: int) -> str:
    if current_round <= 1:
        return "No previous round.\n"
    prev = run_path / round_name(current_round - 1)
    parts = []
    for filename in [
        "03_model_response_raw.md",
        "04_response_patch.diff",
        "06_git_diff_after.diff",
        "08_test_after.log",
        "09_round_report.md",
        "10_result.json",
    ]:
        parts.append(f"### {filename}\n\n{read_text(prev / filename, '[missing]\\n')}\n")
    return "\n".join(parts)


def build_ask(
    run_path: Path,
    round_number: int,
    task: str,
    git_status: str,
    git_diff: str,
    project_tree: str,
    selected_files: str,
    is_next_round: bool = False,
) -> str:
    if is_next_round:
        previous = previous_round_summary(run_path, round_number)
        previous_block = f"""## Previous Round Failure

Previous patch has already been applied.
Current failure log and evidence are below.
Fix only the current failure.
Do not perform large refactors.
Do not roll back unrelated changes.
Continue to provide a directly importable model_response.md file when supported, and include the current response.md update inside the patch.

{previous}
"""
    else:
        previous_block = "## Previous Round Failure\n\n" + (
            previous_round_summary(run_path, round_number) if round_number > 1 else "This is round 1.\n"
        )
    return f"""# SEE Workbench Round Package Ask

## Task Goal

{task}

## Current Round

Round {round_number:03d}

## Project Rules

- No model API integration.
- No browser automation.
- Do not modify .see/runs history.
- Provide a directly importable model_response.md file when supported; otherwise output a unified diff patch.
- Keep Windows compatibility.
- Use pathlib for paths.
- Write files with utf-8.

## Git Status

```text
{git_status}
```

## Current Diff

```diff
{git_diff}
```

## Project Tree

```text
{project_tree}
```

## Relevant Files

{selected_files}

{previous_block}

## Output Requirements

{ASK_TAIL}
"""
