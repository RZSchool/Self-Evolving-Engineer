from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest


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


def write_config(workdir: Path, test_command: str = "python -V") -> None:
    config = workdir / ".see" / "config.yaml"
    text = config.read_text(encoding="utf-8")
    text = text.replace('  - "python -m pytest -q"', f"  - {test_command}")
    config.write_text(text, encoding="utf-8")


def current_run(workdir: Path) -> Path:
    run_id = (workdir / ".see" / "current_run.txt").read_text(encoding="utf-8").strip()
    return workdir / ".see" / "runs" / run_id


def init_and_start(workdir: Path, task: str = "fix report duplicate", test_command: str = "python -V") -> Path:
    result = run_cli(workdir, "init")
    assert result.returncode == 0, result.stdout
    write_config(workdir, test_command)
    result = run_cli(workdir, "start", task)
    assert result.returncode == 0, result.stdout
    return current_run(workdir)


@pytest.fixture
def git_available() -> bool:
    return shutil.which("git") is not None
