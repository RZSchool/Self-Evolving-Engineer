from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SEE = ROOT / "see.py"


def run_cli(workdir: Path, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SEE), *args],
        cwd=workdir,
        input=input_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    )


def write_fast_config(workdir: Path) -> None:
    config = workdir / ".see" / "config.yaml"
    text = config.read_text(encoding="utf-8")
    text = text.replace('  - "python -m pytest -q"', '  - "python -c \\"print(123)\\""')
    config.write_text(text, encoding="utf-8")


def current_run(workdir: Path) -> Path:
    run_id = (workdir / ".see" / "current_run.txt").read_text(encoding="utf-8").strip()
    return workdir / ".see" / "runs" / run_id


def init_and_start(workdir: Path) -> Path:
    assert run_cli(workdir, "init").returncode == 0
    write_fast_config(workdir)
    assert run_cli(workdir, "start", "fix report duplicate").returncode == 0
    return current_run(workdir)


def test_init_creates_config(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "init")
    assert result.returncode == 0, result.stdout
    assert (tmp_path / ".see" / "config.yaml").exists()
    assert (tmp_path / ".see" / "runs").is_dir()
    assert (tmp_path / ".see" / "templates").is_dir()
    assert "test_commands:" in (tmp_path / ".see" / "config.yaml").read_text(encoding="utf-8")


def test_start_creates_run_and_round(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    assert run_path.exists()
    assert (run_path / "round_001").is_dir()
    meta = json.loads((run_path / "run_meta.json").read_text(encoding="utf-8"))
    assert meta["task"] == "fix report duplicate"
    assert meta["current_round"] == 1
    assert meta["status"] == "running"


def test_collect_generates_round_package_files(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('hello')\n", encoding="utf-8")
    run_path = init_and_start(tmp_path)
    result = run_cli(tmp_path, "collect")
    assert result.returncode == 0, result.stdout
    round_path = run_path / "round_001"
    for name in [
        "01_ask_chatgpt.md",
        "02_copy_to_model.txt",
        "05_git_diff_before.diff",
        "07_test_before.log",
        "project_tree.txt",
        "selected_files.md",
        "git_status.txt",
        "collect_result.json",
    ]:
        assert (round_path / name).exists(), name
    ask = (round_path / "01_ask_chatgpt.md").read_text(encoding="utf-8")
    assert "请只输出 unified diff patch" in ask
    assert "app.py" in ask


def test_paste_saves_raw_response_and_extracts_patch(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    patch = """Here is the patch:
diff --git a/app.py b/app.py
new file mode 100644
index 0000000..ce01362
--- /dev/null
+++ b/app.py
@@ -0,0 +1 @@
+print("hello")
EOF
"""
    result = run_cli(tmp_path, "paste", input_text=patch)
    assert result.returncode == 0, result.stdout
    round_path = run_path / "round_001"
    assert (round_path / "03_model_response_raw.md").read_text(encoding="utf-8").startswith("Here is")
    extracted = (round_path / "04_response_patch.diff").read_text(encoding="utf-8")
    assert extracted.startswith("diff --git")
    result_json = json.loads((round_path / "10_result.json").read_text(encoding="utf-8"))
    assert result_json["patch_extracted"] is True


def test_round_report_generated(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    assert run_cli(tmp_path, "collect").returncode == 0
    report = run_path / "round_001" / "09_round_report.md"
    assert report.exists()
    text = report.read_text(encoding="utf-8")
    assert "# Round 001 Report" in text
    assert "## Evidence Files" in text
