from __future__ import annotations

import json
from pathlib import Path

from conftest import init_and_start, run_cli


def test_apply_non_git_does_not_crash_and_records_check_failure(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    patch = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -0,0 +1 @@
+print("hello")
EOF
"""
    assert run_cli(tmp_path, "paste", input_text=patch).returncode == 0
    result = run_cli(tmp_path, "apply")
    assert result.returncode == 0, result.stdout
    result_json = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["status"] == "patch_check_failed"
    assert result_json["patch_applied"] is False
    assert "degraded mode" in (run_path / "round_001" / "apply_result.log").read_text(encoding="utf-8")


def test_apply_blocks_when_patch_not_extracted(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "apply")
    assert result.returncode == 0
    result_json = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_applied"] is False
