from __future__ import annotations

from pathlib import Path

from conftest import run_cli


def test_init_creates_config(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "init")
    assert result.returncode == 0, result.stdout
    assert (tmp_path / ".see" / "config.yaml").exists()
    assert (tmp_path / ".see" / "runs").is_dir()
    assert (tmp_path / ".see" / "templates").is_dir()
    assert "test_commands:" in (tmp_path / ".see" / "config.yaml").read_text(encoding="utf-8")
