from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from conftest import init_and_start, run_cli


def git(workdir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=workdir, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def test_real_git_round_apply_test_and_report(tmp_path: Path, git_available: bool) -> None:
    if not git_available:
        pytest.skip("git command is not available")
    assert git(tmp_path, "init").returncode == 0
    (tmp_path / "sample.py").write_text('print("old")\n', encoding="utf-8")
    run_path = init_and_start(tmp_path, task="modify sample", test_command="python -V")
    assert run_cli(tmp_path, "collect").returncode == 0
    patch = """```diff
diff --git a/sample.py b/sample.py
--- a/sample.py
+++ b/sample.py
@@ -1 +1 @@
-print("old")
+print("new")
```
EOF
"""
    assert run_cli(tmp_path, "paste", input_text=patch).returncode == 0
    apply = run_cli(tmp_path, "apply")
    assert apply.returncode == 0, apply.stdout
    assert (tmp_path / "sample.py").read_text(encoding="utf-8") == 'print("new")\n'
    test = run_cli(tmp_path, "test")
    assert test.returncode == 0, test.stdout
    report = run_cli(tmp_path, "report")
    assert report.returncode == 0, report.stdout
    result_json = json.loads((run_path / "round_001" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_applied"] is True
    assert result_json["tests_passed"] is True
    assert (run_path / "round_001" / "09_round_report.md").exists()
    assert (run_path / "final_report.md").exists()


def test_next_creates_round_002_only_after_tests_failed(tmp_path: Path, git_available: bool) -> None:
    if not git_available:
        pytest.skip("git command is not available")
    assert git(tmp_path, "init").returncode == 0
    (tmp_path / "sample.py").write_text('print("old")\n', encoding="utf-8")
    run_path = init_and_start(tmp_path, task="make failing round", test_command="python -c \"raise SystemExit(1)\"")
    assert run_cli(tmp_path, "collect").returncode == 0
    patch = """diff --git a/sample.py b/sample.py
--- a/sample.py
+++ b/sample.py
@@ -1 +1 @@
-print("old")
+print("new")
EOF
"""
    assert run_cli(tmp_path, "paste", input_text=patch).returncode == 0
    assert run_cli(tmp_path, "apply").returncode == 0
    assert run_cli(tmp_path, "test").returncode == 0
    next_result = run_cli(tmp_path, "next")
    assert next_result.returncode == 0, next_result.stdout
    assert (run_path / "round_001").exists()
    assert (run_path / "round_002").exists()
    result_json = json.loads((run_path / "round_002" / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["round"] == 2
    assert result_json["status"] == "created"
    ask = (run_path / "round_002" / "01_ask_chatgpt.md").read_text(encoding="utf-8")
    assert "Previous patch has already been applied" in ask
