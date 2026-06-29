from __future__ import annotations

from pathlib import Path

from conftest import init_and_start, run_cli


def test_report_generates_final_report(tmp_path: Path) -> None:
    run_path = init_and_start(tmp_path)
    assert run_cli(tmp_path, "collect").returncode == 0
    result = run_cli(tmp_path, "report")
    assert result.returncode == 0, result.stdout
    report = run_path / "final_report.md"
    assert report.exists()
    text = report.read_text(encoding="utf-8")
    assert "# SEE Final Report" in text
    assert "## Round Summary" in text
    assert "| Round | Status | Patch | Applied | Tests | Report |" in text
