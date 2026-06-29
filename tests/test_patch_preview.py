from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli


SAFE_PATCH = """diff --git a/sample.py b/sample.py
--- a/sample.py
+++ b/sample.py
@@ -1 +1 @@
-old
+new
"""


def write_patch(run_path: Path, patch_text: str) -> Path:
    round_path = run_path / "round_001"
    (round_path / "04_response_patch.diff").write_text(patch_text, encoding="utf-8")
    return round_path


def test_preview_patch_generates_json_and_md(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    round_path = write_patch(run_path, SAFE_PATCH)
    result = run_cli(tmp_path, "preview-patch")
    assert result.returncode == 0, result.stdout
    assert (round_path / "patch_preview.json").exists()
    assert (round_path / "patch_preview.md").exists()
    data = json.loads((round_path / "patch_preview.json").read_text(encoding="utf-8"))
    assert data["status"] == "safe"
    assert data["blocked"] is False
    assert data["modified_files"] == ["sample.py"]
    markdown = (round_path / "patch_preview.md").read_text(encoding="utf-8")
    assert "# Patch Preview" in markdown
    assert "## Safety Result" in markdown


def test_preview_patch_blocks_sensitive_patch(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    round_path = write_patch(
        run_path,
        """diff --git a/.env b/.env
--- a/.env
+++ b/.env
@@ -1 +1 @@
-A=1
+A=2
""",
    )
    result = run_cli(tmp_path, "preview-patch")
    assert result.returncode == 0, result.stdout
    data = json.loads((round_path / "patch_preview.json").read_text(encoding="utf-8"))
    assert data["status"] == "blocked"
    assert data["blocked"] is True
    assert ".env" in data["changed_files"]
    assert any(".env" in reason for reason in data["blocked_reasons"])


def test_preview_patch_reports_added_and_deleted_files(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    round_path = write_patch(
        run_path,
        """diff --git a/new.py b/new.py
new file mode 100644
--- /dev/null
+++ b/new.py
@@ -0,0 +1 @@
+x
diff --git a/old.py b/old.py
deleted file mode 100644
--- a/old.py
+++ /dev/null
@@ -1 +0,0 @@
-x
""",
    )
    assert run_cli(tmp_path, "preview-patch").returncode == 0
    data = json.loads((round_path / "patch_preview.json").read_text(encoding="utf-8"))
    assert data["added_files"] == ["new.py"]
    assert data["deleted_files"] == ["old.py"]


def test_preview_patch_missing_patch_is_clear_error(tmp_path: Path) -> None:
    init_and_start(tmp_path)
    result = run_cli(tmp_path, "preview-patch")
    assert result.returncode == 1
    assert "Patch file is missing or empty" in result.stdout
