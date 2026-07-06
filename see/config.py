from __future__ import annotations

from pathlib import Path
from typing import Any

from .paths import config_path
from .text_utils import parse_simple_yaml, write_text

try:
    import yaml  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - depends on runtime env
    yaml = None

DEFAULT_EXCLUDE_DIRS = [
    ".git",
    ".see",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "tmp",
    ".tmp",
    "temp",
]

DEFAULT_EXCLUDE_FILES = [
    "01_ask_chatgpt.md",
    "02_copy_to_model.txt",
    "03_model_response_raw.md",
    "04_response_patch.diff",
    "05_git_diff_before.diff",
    "06_git_diff_after.diff",
    "07_test_before.log",
    "08_test_after.log",
    "09_round_report.md",
    "10_result.json",
    "apply_result.log",
    "changed_files.txt",
    "collect_result.json",
    "patch_preview.md",
    "patch_preview.json",
    "action_plan.md",
    "action_plan.json",
    "final_report.md",
    "snapshot.md",
    "snapshot.json",
    "dashboard_result.json",
    "model_response.md",
    "model_response*.md",
    "response.md",
    "*.tmp",
    "*.bak",
    "*.log",
]

DEFAULT_CONFIG: dict[str, Any] = {
    "project_name": "Unnamed Project",
    "max_rounds": 5,
    "single_file_max_lines": 300,
    "max_selected_files": 80,
    "copy_to_model_warning_bytes": 300 * 1024,
    "include_patterns": ["*.py", "*.js", "*.jsx", "*.ts", "*.tsx", "*.md", "*.yaml", "*.yml", "*.json"],
    "exclude_dirs": DEFAULT_EXCLUDE_DIRS,
    "exclude_files": DEFAULT_EXCLUDE_FILES,
    "sensitive_patterns": [".env", "*.pem", "*.key", "*token*", "*secret*", "*cookie*"],
    "test_commands": ["python -m pytest -q"],
}


def default_config_yaml() -> str:
    return """project_name: "Unnamed Project"
max_rounds: 5
single_file_max_lines: 300
max_selected_files: 80
copy_to_model_warning_bytes: 307200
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
  - ".mypy_cache"
  - ".ruff_cache"
  - "tmp"
  - ".tmp"
  - "temp"
exclude_files:
  - "01_ask_chatgpt.md"
  - "02_copy_to_model.txt"
  - "03_model_response_raw.md"
  - "04_response_patch.diff"
  - "05_git_diff_before.diff"
  - "06_git_diff_after.diff"
  - "07_test_before.log"
  - "08_test_after.log"
  - "09_round_report.md"
  - "10_result.json"
  - "apply_result.log"
  - "changed_files.txt"
  - "collect_result.json"
  - "patch_preview.md"
  - "patch_preview.json"
  - "action_plan.md"
  - "action_plan.json"
  - "final_report.md"
  - "snapshot.md"
  - "snapshot.json"
  - "dashboard_result.json"
  - "model_response.md"
  - "model_response*.md"
  - "response.md"
  - "*.tmp"
  - "*.bak"
  - "*.log"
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


def _copy_default(value: Any) -> Any:
    if isinstance(value, list):
        return list(value)
    if isinstance(value, dict):
        return dict(value)
    return value


def _merge_unique(values: list[str], required: list[str]) -> list[str]:
    merged: list[str] = []
    for item in [*values, *required]:
        if item not in merged:
            merged.append(item)
    return merged


def ensure_default_config(root: Path) -> None:
    path = config_path(root)
    if not path.exists():
        write_text(path, default_config_yaml())


def load_config(root: Path) -> dict[str, Any]:
    path = config_path(root)
    if not path.exists():
        return {key: _copy_default(value) for key, value in DEFAULT_CONFIG.items()}
    text = path.read_text(encoding="utf-8")
    loaded = yaml.safe_load(text) if yaml else parse_simple_yaml(text)
    config = {key: _copy_default(value) for key, value in DEFAULT_CONFIG.items()}
    if loaded:
        config.update(loaded)
    config["exclude_dirs"] = _merge_unique(list(config.get("exclude_dirs", [])), DEFAULT_EXCLUDE_DIRS)
    config["exclude_files"] = _merge_unique(list(config.get("exclude_files", [])), DEFAULT_EXCLUDE_FILES)
    return config
