from __future__ import annotations

from pathlib import Path

from see.command_runner import run_command, run_configured_tests


def test_command_runner_captures_success(tmp_path: Path) -> None:
    result = run_command("python -V", tmp_path)
    assert result.exit_code == 0
    assert "Python" in result.output


def test_command_runner_reports_failure(tmp_path: Path) -> None:
    passed, results = run_configured_tests(tmp_path, ["python -c \"raise SystemExit(3)\""])
    assert passed is False
    assert results[0].exit_code == 3
