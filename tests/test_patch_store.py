from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli
from see.patch_store import extract_patch


PATCH = """diff --git a/foo.py b/foo.py
--- a/foo.py
+++ b/foo.py
@@ -1 +1 @@
-old
+new
"""


def test_paste_extracts_markdown_diff_block(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    response = f"Explanation\n```diff\n{PATCH}```\nEOF\n"
    result = run_cli(tmp_path, "paste", input_text=response)
    assert result.returncode == 0, result.stdout
    extracted = (run_path / "round_001" / "04_response_patch.diff").read_text(encoding="utf-8")
    assert extracted.startswith("diff --git")
    assert "Explanation" not in extracted


def test_paste_extracts_plain_diff(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "paste", input_text=PATCH + "EOF\n")
    assert result.returncode == 0, result.stdout
    result_json = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_saved"] is True
    assert result_json["patch_extracted"] is True
    assert result_json["status"] == "patch_extracted"


def test_paste_without_diff_marks_patch_extracted_false(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "paste", input_text="No patch today\nEOF\n")
    assert result.returncode == 0, result.stdout
    result_json = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_saved"] is True
    assert result_json["patch_extracted"] is False
    assert result_json["status"] == "response_saved"
    assert result_json["next_action"] == "paste a valid unified diff patch"


def test_extract_patch_keeps_multiple_files() -> None:
    raw = PATCH + "\ndiff --git a/bar.py b/bar.py\n--- a/bar.py\n+++ b/bar.py\n@@ -1 +1 @@\n-a\n+b\n"
    extracted = extract_patch(raw)
    assert extracted.count("diff --git") == 2



def test_extract_patch_keeps_markdown_fences_inside_readme_diff() -> None:
    raw = (
        "Intro\n"
        "```diff\n"
        "diff --git a/README.md b/README.md\n"
        "--- a/README.md\n"
        "+++ b/README.md\n"
        "@@ -1,3 +1,7 @@\n"
        " # Title\n"
        " ```\n"
        "+```bash\n"
        "+python see.py dashboard\n"
        "+```\n"
        "diff --git a/see/dashboard_builder.py b/see/dashboard_builder.py\n"
        "--- a/see/dashboard_builder.py\n"
        "+++ b/see/dashboard_builder.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new\n"
        "```\n"
        "tail\n"
    )
    extracted = extract_patch(raw)
    assert extracted.count("diff --git") == 2
    assert "diff --git a/README.md b/README.md" in extracted
    assert "diff --git a/see/dashboard_builder.py b/see/dashboard_builder.py" in extracted
    assert "+```bash" in extracted
    assert "tail" not in extracted


def test_extract_patch_plain_diff_keeps_text_to_end() -> None:
    raw = PATCH + "\ndiff --git a/bar.py b/bar.py\n--- a/bar.py\n+++ b/bar.py\n@@ -1 +1 @@\n-a\n+b\n"
    extracted = extract_patch(raw)
    assert extracted.endswith("+b\n")
    assert extracted.count("diff --git") == 2


def test_extract_patch_without_diff_returns_empty() -> None:
    assert extract_patch("No patch in this response") == ""
