from __future__ import annotations

from pathlib import Path
from typing import Any

from .paths import config_path
from .text_utils import parse_simple_yaml, write_text

try:
    import yaml  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - depends on runtime env
    yaml = None


DEFAULT_CONFIG: dict[str, Any] = {
    "project_name": "Unnamed Project",
    "max_rounds": 5,
    "single_file_max_lines": 300,
    "max_selected_files": 80,
    "include_patterns": ["*.py", "*.js", "*.jsx", "*.ts", "*.tsx", "*.md", "*.yaml", "*.yml", "*.json"],
    "exclude_dirs": [".git", ".see", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".pytest_cache"],
    "sensitive_patterns": [".env", "*.pem", "*.key", "*token*", "*secret*", "*cookie*"],
    "test_commands": ["python -m pytest -q"],
}


def default_config_yaml() -> str:
    return """project_name: "Unnamed Project"
max_rounds: 5
single_file_max_lines: 300
max_selected_files: 80
include_patterns:
  - "*.py"
  - "*.js"
  - "*.jsx"
  - "*.ts"
  - "*.tsx"
  - "*.md"
  - "*.yaml"
  - "*.yml"
  - "*.json"
exclude_dirs:
  - ".git"
  - ".see"
  - "node_modules"
  - ".venv"
  - "venv"
  - "__pycache__"
  - "dist"
  - "build"
  - ".pytest_cache"
sensitive_patterns:
  - ".env"
  - "*.pem"
  - "*.key"
  - "*token*"
  - "*secret*"
  - "*cookie*"
test_commands:
  - "python -m pytest -q"
"""


def ensure_default_config(root: Path) -> None:
    path = config_path(root)
    if not path.exists():
        write_text(path, default_config_yaml())


def load_config(root: Path) -> dict[str, Any]:
    path = config_path(root)
    if not path.exists():
        return dict(DEFAULT_CONFIG)
    text = path.read_text(encoding="utf-8")
    loaded = yaml.safe_load(text) if yaml else parse_simple_yaml(text)
    config = dict(DEFAULT_CONFIG)
    if loaded:
        config.update(loaded)
    return config
