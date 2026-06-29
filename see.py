from __future__ import annotations

import datetime as _dt
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import typer  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - exercised only without dependency
    typer = None

try:
    from rich.console import Console  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - exercised only without dependency
    Console = None

try:
    import yaml  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - exercised in minimal env
    yaml = None


APP = typer.Typer(help="SEE Workbench CLI") if typer else None
console = Console() if Console else None

DEFAULT_CONFIG: dict[str, Any] = {
    "project_name": "Unnamed Project",
    "max_rounds": 5,
    "single_file_max_lines": 300,
    "max_selected_files": 80,
    "include_patterns": [
        "*.py",
        "*.js",
        "*.jsx",
        "*.ts",
        "*.tsx",
        "*.md",
        "*.yaml",
        "*.yml",
        "*.json",
    ],
    "exclude_dirs": [
        ".git",
        ".see",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        "dist",
        "build",
        ".pytest_cache",
    ],
    "sensitive_patterns": [
        ".env",
        "*.pem",
        "*.key",
        "*token*",
        "*secret*",
        "*cookie*",
    ],
    "test_commands": ["python -m pytest -q"],
}

ASK_TAIL = """请只输出 unified diff patch。
不要输出解释。
不要输出完整文件。
不要修改无关文件。
不要跳过测试。
不要删除现有功能。
不要修改 .env、密钥、cookie、token。
不要修改 .see/runs 历史记录。
如果信息不足，请在 patch 中只做最小安全修改。
"""


def _print(message: str) -> None:
    if console:
        console.print(message)
    else:
        print(message)


def now_local() -> _dt.datetime:
    return _dt.datetime.now().replace(microsecond=0)


def iso_now() -> str:
    return now_local().isoformat()


def project_root() -> Path:
    return Path.cwd()


def see_dir(root: Path) -> Path:
    return root / ".see"


def runs_dir(root: Path) -> Path:
    return see_dir(root) / "runs"


def templates_dir(root: Path) -> Path:
    return see_dir(root) / "templates"


def config_path(root: Path) -> Path:
    return see_dir(root) / "config.yaml"


def current_run_path(root: Path) -> Path:
    return see_dir(root) / "current_run.txt"


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def read_text(path: Path, default: str = "") -> str:
    if not path.exists():
        return default
    return path.read_text(encoding="utf-8")


def write_json(path: Path, data: dict[str, Any]) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if not path.exists():
        return dict(default or {})
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return dict(default or {})


def merge_json(path: Path, data: dict[str, Any]) -> dict[str, Any]:
    merged = read_json(path)
    merged.update(data)
    write_json(path, merged)
    return merged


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


def parse_simple_yaml(text: str) -> dict[str, Any]:
    data: dict[str, Any] = {}
    current_key: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  - ") and current_key:
            item = line[4:].strip().strip('"').strip("'")
            data.setdefault(current_key, []).append(item)
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        current_key = key
        if not value:
            data[key] = []
        elif value.startswith('"') and value.endswith('"'):
            data[key] = value[1:-1]
        elif value.startswith("'") and value.endswith("'"):
            data[key] = value[1:-1]
        elif value.isdigit():
            data[key] = int(value)
        else:
            data[key] = value
    return data


def load_config(root: Path) -> dict[str, Any]:
    path = config_path(root)
    if not path.exists():
        return dict(DEFAULT_CONFIG)
    text = path.read_text(encoding="utf-8")
    if yaml:
        loaded = yaml.safe_load(text) or {}
    else:
        loaded = parse_simple_yaml(text)
    config = dict(DEFAULT_CONFIG)
    config.update(loaded)
    return config


def slugify_task(task: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", task.lower())
    slug = "_".join(words[:5])
    return slug or "task"


def round_name(number: int) -> str:
    return f"round_{number:03d}"


def run_command(command: str, root: Path) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            command,
            cwd=root,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        return completed.returncode, completed.stdout
    except Exception as exc:  # noqa: BLE001 - CLI must preserve failures as logs
        return 1, f"Command failed to start: {exc}\n"


def run_git(args: list[str], root: Path) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        return completed.returncode, completed.stdout
    except Exception as exc:  # noqa: BLE001
        return 1, f"git command failed to start: {exc}\n"


def git_output_or_degraded(args: list[str], root: Path, label: str) -> str:
    code, output = run_git(args, root)
    if code == 0:
        return output
    return f"[degraded mode] Unable to collect {label}.\nCommand: git {' '.join(args)}\nExit code: {code}\n{output}"


def ensure_initialized(root: Path) -> None:
    if not see_dir(root).exists():
        raise RuntimeError("SEE is not initialized. Run: python see.py init")


def current_run_dir(root: Path) -> Path:
    ensure_initialized(root)
    path = current_run_path(root)
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        raise RuntimeError("No current run. Run: python see.py start \"任务描述\"")
    run_id = path.read_text(encoding="utf-8").strip()
    run_path = runs_dir(root) / run_id
    if not run_path.exists():
        raise RuntimeError(f"Current run directory is missing: {run_path}")
    return run_path


def run_meta_path(run_path: Path) -> Path:
    return run_path / "run_meta.json"


def load_run_meta(run_path: Path) -> dict[str, Any]:
    return read_json(run_meta_path(run_path))


def save_run_meta(run_path: Path, meta: dict[str, Any]) -> None:
    write_json(run_meta_path(run_path), meta)


def current_round_dir(run_path: Path) -> Path:
    meta = load_run_meta(run_path)
    number = int(meta.get("current_round", 1))
    path = run_path / round_name(number)
    path.mkdir(parents=True, exist_ok=True)
    return path


def result_path(round_path: Path) -> Path:
    return round_path / "10_result.json"


def is_excluded(path: Path, root: Path, exclude_dirs: list[str]) -> bool:
    rel_parts = path.relative_to(root).parts
    return any(part in exclude_dirs for part in rel_parts)


def matches_any(name: str, patterns: list[str]) -> bool:
    lower_name = name.lower()
    return any(fnmatch.fnmatch(lower_name, pattern.lower()) for pattern in patterns)


def is_sensitive(path: Path, root: Path, patterns: list[str]) -> bool:
    rel = path.relative_to(root).as_posix() if path.is_absolute() else path.as_posix()
    base = path.name
    return matches_any(base, patterns) or matches_any(rel, patterns)


def iter_project_files(root: Path, config: dict[str, Any]) -> list[Path]:
    include_patterns = list(config.get("include_patterns", []))
    exclude_dirs = list(config.get("exclude_dirs", []))
    sensitive_patterns = list(config.get("sensitive_patterns", []))
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if is_excluded(path, root, exclude_dirs):
            continue
        if is_sensitive(path, root, sensitive_patterns):
            continue
        rel = path.relative_to(root).as_posix()
        if matches_any(path.name, include_patterns) or matches_any(rel, include_patterns):
            files.append(path)
    return files


def build_project_tree(root: Path, config: dict[str, Any]) -> str:
    exclude_dirs = list(config.get("exclude_dirs", []))
    sensitive_patterns = list(config.get("sensitive_patterns", []))
    lines = [root.name or str(root)]
    entries = sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix().lower())
    for path in entries:
        if is_excluded(path, root, exclude_dirs):
            continue
        if path.is_file() and is_sensitive(path, root, sensitive_patterns):
            continue
        rel = path.relative_to(root)
        depth = len(rel.parts) - 1
        prefix = "  " * depth + "- "
        suffix = "/" if path.is_dir() else ""
        lines.append(f"{prefix}{path.name}{suffix}")
    return "\n".join(lines) + "\n"


def build_selected_files(root: Path, config: dict[str, Any]) -> tuple[str, list[str]]:
    max_files = int(config.get("max_selected_files", 80))
    max_lines = int(config.get("single_file_max_lines", 300))
    selected = iter_project_files(root, config)[:max_files]
    sections: list[str] = []
    rel_paths: list[str] = []
    for path in selected:
        rel = path.relative_to(root).as_posix()
        rel_paths.append(rel)
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception as exc:  # noqa: BLE001
            sections.append(f"## {rel}\n\nUnable to read file: {exc}\n")
            continue
        truncated = len(lines) > max_lines
        shown = lines[:max_lines]
        body = "\n".join(shown)
        note = f"\n\n[truncated: showing first {max_lines} of {len(lines)} lines]\n" if truncated else ""
        sections.append(f"## {rel}\n\n```text\n{body}\n```\n{note}")
    return "\n".join(sections) if sections else "No files selected.\n", rel_paths


def collect_test_before(root: Path, config: dict[str, Any]) -> tuple[int, str]:
    logs: list[str] = []
    worst = 0
    for command in list(config.get("test_commands", [])):
        code, output = run_command(command, root)
        if code != 0:
            worst = code
        logs.append(f"$ {command}\nExit code: {code}\n{output}")
    return worst, "\n\n".join(logs) + ("\n" if logs else "No test commands configured.\n")


def previous_round_summary(run_path: Path, current_round: int) -> str:
    if current_round <= 1:
        return "No previous round.\n"
    prev = run_path / round_name(current_round - 1)
    parts = []
    for filename in [
        "03_model_response_raw.md",
        "04_response_patch.diff",
        "06_git_diff_after.diff",
        "08_test_after.log",
        "09_round_report.md",
        "10_result.json",
    ]:
        path = prev / filename
        parts.append(f"### {filename}\n\n{read_text(path, '[missing]\\n')}\n")
    return "\n".join(parts)


def build_ask(
    root: Path,
    run_path: Path,
    round_number: int,
    task: str,
    git_status: str,
    git_diff: str,
    project_tree: str,
    selected_files: str,
    is_next_round: bool = False,
) -> str:
    if is_next_round:
        previous = previous_round_summary(run_path, round_number)
        previous_block = f"""## 上一轮失败摘要

上一轮 patch 已应用。
当前失败日志如下。
请只修复当前失败。
不要大规模重构。
不要回滚无关修改。
继续只输出 unified diff patch。

{previous}
"""
    else:
        previous_block = (
            "## 上一轮失败摘要\n\n"
            + (previous_round_summary(run_path, round_number) if round_number > 1 else "本轮是第 1 轮。\n")
        )
    return f"""# SEE Workbench Round Package Ask

## 任务目标

{task}

## 当前轮次

Round {round_number:03d}

## 项目规则

- 不接入任何模型 API。
- 不自动控制网页。
- 不修改 .see/runs 历史记录。
- 只输出 unified diff patch。
- 保持 Windows 兼容，路径处理使用 pathlib。
- 所有文件写入使用 utf-8。

## Git 状态

```text
{git_status}
```

## 当前 diff

```diff
{git_diff}
```

## 项目结构

```text
{project_tree}
```

## 相关文件内容

{selected_files}

{previous_block}

## 输出要求

{ASK_TAIL}
"""


def extract_patch(raw: str) -> str:
    lines = raw.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.startswith("diff --git "):
            start = index
            break
    if start is None:
        return ""
    patch_lines: list[str] = []
    for line in lines[start:]:
        if line.strip() == "```":
            break
        patch_lines.append(line)
    patch = "\n".join(patch_lines).strip()
    return patch + ("\n" if patch else "")


def patch_paths(patch: str) -> list[str]:
    paths: list[str] = []
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            for item in parts[2:4]:
                if item.startswith(("a/", "b/")):
                    paths.append(item[2:])
        elif line.startswith(("--- ", "+++ ")):
            item = line[4:].strip()
            if item != "/dev/null" and item.startswith(("a/", "b/")):
                paths.append(item[2:])
    return sorted(set(paths))


def scan_patch_safety(patch: str, config: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if "GIT binary patch" in patch or "Binary files " in patch:
        reasons.append("binary patch is blocked")
    paths = patch_paths(patch)
    sensitive_patterns = list(config.get("sensitive_patterns", []))
    for rel in paths:
        normalized = rel.replace("\\", "/")
        rel_path = Path(normalized)
        if normalized.startswith(".see/runs/") or normalized == ".see/runs":
            reasons.append(f"modifies .see/runs history: {normalized}")
        if matches_any(rel_path.name, sensitive_patterns) or matches_any(normalized, sensitive_patterns):
            reasons.append(f"modifies sensitive file: {normalized}")
        if normalized == ".env" or normalized.endswith("/.env"):
            reasons.append(f"modifies .env file: {normalized}")
    deleted = sum(1 for line in patch.splitlines() if line.startswith("-") and not line.startswith("---"))
    added = sum(1 for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))
    if deleted > 1000 or (deleted > 200 and deleted > added * 5):
        reasons.append(f"large deletion is blocked: {deleted} deleted lines, {added} added lines")
    return not reasons, reasons


def write_round_report(run_path: Path, round_path: Path) -> None:
    meta = load_run_meta(run_path)
    result = read_json(result_path(round_path))
    round_number = int(round_path.name.split("_")[-1])
    files = [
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
        "project_tree.txt",
        "selected_files.md",
        "git_status.txt",
        "collect_result.json",
    ]
    generated = [name for name in files if (round_path / name).exists()]
    changed = read_text(round_path / "changed_files.txt", "").strip() or "No changed files recorded."
    patch = read_text(round_path / "04_response_patch.diff", "").strip()
    raw = read_text(round_path / "03_model_response_raw.md", "").strip()
    tests = result.get("tests_passed", "not run")
    status = result.get("status", "collected" if (round_path / "collect_result.json").exists() else "created")
    next_action = "Run python see.py paste" if not raw else "Run python see.py apply"
    if result.get("patch_applied"):
        next_action = "Run python see.py test"
    if result.get("tests_passed") is True:
        next_action = "Run python see.py report"
    elif result.get("tests_passed") is False:
        next_action = "Run python see.py next or inspect logs"
    content = f"""# Round {round_number:03d} Report

## Task

{meta.get("task", "")}

## Round Status

{status}

## Files Generated

{chr(10).join(f"- {name}" for name in generated)}

## Model Response

{"Saved in 03_model_response_raw.md" if raw else "No model response saved yet."}

## Patch

{"Saved in 04_response_patch.diff" if patch else "No patch extracted yet."}

## Changed Files

```text
{changed}
```

## Test Result

{tests}

## Evidence Files

- 01_ask_chatgpt.md
- 03_model_response_raw.md
- 04_response_patch.diff
- 05_git_diff_before.diff
- 06_git_diff_after.diff
- 07_test_before.log
- 08_test_after.log
- 10_result.json

## Next Action

{next_action}
"""
    write_text(round_path / "09_round_report.md", content)


def init_project() -> None:
    root = project_root()
    see_dir(root).mkdir(exist_ok=True)
    runs_dir(root).mkdir(exist_ok=True)
    templates_dir(root).mkdir(exist_ok=True)
    cfg = config_path(root)
    if not cfg.exists():
        write_text(cfg, default_config_yaml())
    _print("SEE initialized.")
    _print("Next: python see.py start \"任务描述\"")


def start_run(task: str) -> None:
    root = project_root()
    ensure_initialized(root)
    config = load_config(root)
    timestamp = now_local().strftime("%Y%m%d_%H%M%S")
    run_id = f"{timestamp}_{slugify_task(task)}"
    run_path = runs_dir(root) / run_id
    run_path.mkdir(parents=True, exist_ok=False)
    (run_path / "round_001").mkdir()
    meta = {
        "run_id": run_id,
        "task": task,
        "status": "running",
        "started_at": iso_now(),
        "current_round": 1,
        "max_rounds": int(config.get("max_rounds", 5)),
        "project_root": str(root),
    }
    save_run_meta(run_path, meta)
    write_text(current_run_path(root), run_id + "\n")
    write_round_report(run_path, run_path / "round_001")
    _print(f"Started run: {run_id}")
    _print("Next: python see.py collect")


def collect_context() -> None:
    root = project_root()
    run_path = current_run_dir(root)
    meta = load_run_meta(run_path)
    config = load_config(root)
    round_number = int(meta.get("current_round", 1))
    round_path = current_round_dir(run_path)
    git_status = git_output_or_degraded(["status", "--short"], root, "git status")
    git_diff = git_output_or_degraded(["diff"], root, "git diff")
    project_tree = build_project_tree(root, config)
    selected_files, selected_paths = build_selected_files(root, config)
    before_code, before_log = collect_test_before(root, config)
    write_text(round_path / "git_status.txt", git_status)
    write_text(round_path / "05_git_diff_before.diff", git_diff)
    write_text(round_path / "project_tree.txt", project_tree)
    write_text(round_path / "selected_files.md", selected_files)
    write_text(round_path / "07_test_before.log", before_log)
    ask = build_ask(
        root,
        run_path,
        round_number,
        str(meta.get("task", "")),
        git_status,
        git_diff,
        project_tree,
        selected_files,
        is_next_round=round_number > 1,
    )
    write_text(round_path / "01_ask_chatgpt.md", ask)
    write_text(round_path / "02_copy_to_model.txt", ask)
    collect_result = {
        "status": "collected",
        "collected_at": iso_now(),
        "selected_file_count": len(selected_paths),
        "selected_files": selected_paths,
        "test_before_exit_code": before_code,
        "git_degraded": "[degraded mode]" in git_status or "[degraded mode]" in git_diff,
    }
    write_json(round_path / "collect_result.json", collect_result)
    merge_json(result_path(round_path), {"status": "collected", "collected_at": iso_now()})
    write_round_report(run_path, round_path)
    _print(f"Collected round package: {round_path}")
    _print("Next: copy 02_copy_to_model.txt into your web model, then run python see.py paste")


def paste_response() -> None:
    root = project_root()
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    _print("Paste model response. End with a single line: EOF")
    lines: list[str] = []
    for line in sys.stdin:
        if line.rstrip("\n") == "EOF":
            break
        lines.append(line)
    raw = "".join(lines)
    patch = extract_patch(raw)
    write_text(round_path / "03_model_response_raw.md", raw)
    write_text(round_path / "04_response_patch.diff", patch)
    merge_json(
        result_path(round_path),
        {
            "status": "patch_extracted" if patch else "patch_extract_failed",
            "pasted_at": iso_now(),
            "patch_extracted": bool(patch),
        },
    )
    write_round_report(run_path, round_path)
    _print("Saved model response.")
    _print("Patch extracted." if patch else "No diff --git patch found; raw response was still saved.")


def apply_patch_command() -> None:
    root = project_root()
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    config = load_config(root)
    patch_file = round_path / "04_response_patch.diff"
    patch = read_text(patch_file)
    if not patch.strip():
        write_text(round_path / "apply_result.log", "Patch file is missing or empty.\n")
        merge_json(result_path(round_path), {"status": "apply_failed", "patch_applied": False, "error": "empty patch"})
        write_round_report(run_path, round_path)
        _print("Patch file is missing or empty.")
        return
    safe, reasons = scan_patch_safety(patch, config)
    write_text(round_path / "05_git_diff_before.diff", git_output_or_degraded(["diff"], root, "git diff before apply"))
    if not safe:
        log = "Patch blocked by safety scan:\n" + "\n".join(f"- {reason}" for reason in reasons) + "\n"
        write_text(round_path / "apply_result.log", log)
        merge_json(
            result_path(round_path),
            {"status": "apply_blocked", "patch_applied": False, "safety_errors": reasons, "applied_at": iso_now()},
        )
        write_round_report(run_path, round_path)
        _print("Patch blocked by safety scan.")
        return
    check_code, check_output = run_git(["apply", "--check", str(patch_file)], root)
    if check_code != 0:
        log = f"$ git apply --check {patch_file}\nExit code: {check_code}\n{check_output}"
        write_text(round_path / "apply_result.log", log)
        merge_json(
            result_path(round_path),
            {"status": "apply_check_failed", "patch_applied": False, "apply_check_exit_code": check_code},
        )
        write_round_report(run_path, round_path)
        _print("git apply --check failed. Testing was not run.")
        return
    apply_code, apply_output = run_git(["apply", str(patch_file)], root)
    log = (
        f"$ git apply --check {patch_file}\nExit code: {check_code}\n{check_output}\n"
        f"$ git apply {patch_file}\nExit code: {apply_code}\n{apply_output}"
    )
    write_text(round_path / "apply_result.log", log)
    write_text(round_path / "06_git_diff_after.diff", git_output_or_degraded(["diff"], root, "git diff after apply"))
    changed = git_output_or_degraded(["diff", "--name-only"], root, "changed files")
    if "[degraded mode]" in changed:
        changed = "\n".join(patch_paths(patch)) + "\n"
    write_text(round_path / "changed_files.txt", changed)
    merge_json(
        result_path(round_path),
        {
            "status": "patch_applied" if apply_code == 0 else "apply_failed",
            "patch_applied": apply_code == 0,
            "apply_exit_code": apply_code,
            "applied_at": iso_now(),
            "changed_files": [line for line in changed.splitlines() if line.strip()],
        },
    )
    write_round_report(run_path, round_path)
    _print("Patch applied." if apply_code == 0 else "git apply failed.")


def test_command() -> None:
    root = project_root()
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    result = read_json(result_path(round_path))
    if result.get("patch_applied") is not True:
        write_text(round_path / "08_test_after.log", "Testing blocked: patch_applied=true is required.\n")
        merge_json(result_path(round_path), {"status": "test_blocked", "tests_passed": False})
        write_round_report(run_path, round_path)
        _print("Testing blocked: patch_applied=true is required.")
        return
    config = load_config(root)
    logs: list[str] = []
    tests_passed = True
    exit_codes: list[int] = []
    for command in list(config.get("test_commands", [])):
        code, output = run_command(command, root)
        exit_codes.append(code)
        if code != 0:
            tests_passed = False
        logs.append(f"$ {command}\nExit code: {code}\n{output}")
    if not logs:
        logs.append("No test commands configured.")
    write_text(round_path / "08_test_after.log", "\n\n".join(logs) + "\n")
    merge_json(
        result_path(round_path),
        {
            "status": "tests_passed" if tests_passed else "tests_failed",
            "tests_passed": tests_passed,
            "test_exit_codes": exit_codes,
            "tested_at": iso_now(),
        },
    )
    write_round_report(run_path, round_path)
    _print("Tests passed." if tests_passed else "Tests failed. Run python see.py next for another round.")


def next_round() -> None:
    root = project_root()
    run_path = current_run_dir(root)
    meta = load_run_meta(run_path)
    current = int(meta.get("current_round", 1))
    max_rounds = int(meta.get("max_rounds", 5))
    prev_round = run_path / round_name(current)
    prev_result = read_json(result_path(prev_round))
    if prev_result.get("tests_passed") is True:
        _print("Current round passed tests. Generate report instead: python see.py report")
        return
    if current >= max_rounds:
        _print(f"Cannot create next round: max_rounds={max_rounds} reached.")
        return
    new_number = current + 1
    new_round = run_path / round_name(new_number)
    if new_round.exists():
        raise RuntimeError(f"Refusing to overwrite existing round: {new_round}")
    new_round.mkdir()
    meta["current_round"] = new_number
    meta["status"] = "running"
    save_run_meta(run_path, meta)
    config = load_config(root)
    git_status = git_output_or_degraded(["status", "--short"], root, "git status")
    git_diff = git_output_or_degraded(["diff"], root, "git diff")
    project_tree = build_project_tree(root, config)
    selected_files, selected_paths = build_selected_files(root, config)
    write_text(new_round / "git_status.txt", git_status)
    write_text(new_round / "05_git_diff_before.diff", git_diff)
    write_text(new_round / "project_tree.txt", project_tree)
    write_text(new_round / "selected_files.md", selected_files)
    ask = build_ask(
        root,
        run_path,
        new_number,
        str(meta.get("task", "")),
        git_status,
        git_diff,
        project_tree,
        selected_files,
        is_next_round=True,
    )
    write_text(new_round / "01_ask_chatgpt.md", ask)
    write_text(new_round / "02_copy_to_model.txt", ask)
    write_json(
        new_round / "collect_result.json",
        {
            "status": "collected",
            "collected_at": iso_now(),
            "selected_file_count": len(selected_paths),
            "selected_files": selected_paths,
            "git_degraded": "[degraded mode]" in git_status or "[degraded mode]" in git_diff,
        },
    )
    merge_json(result_path(new_round), {"status": "collected", "created_from_failed_round": current})
    write_round_report(run_path, new_round)
    _print(f"Created {round_name(new_number)}.")
    _print("Next: copy 02_copy_to_model.txt into your web model, then run python see.py paste")


def generate_final_report() -> None:
    root = project_root()
    run_path = current_run_dir(root)
    meta = load_run_meta(run_path)
    rounds = sorted(path for path in run_path.glob("round_*") if path.is_dir())
    lines = [
        "# SEE Final Report",
        "",
        "## Task",
        "",
        str(meta.get("task", "")),
        "",
        "## Run",
        "",
        f"- run_id: {meta.get('run_id', run_path.name)}",
        f"- started_at: {meta.get('started_at', '')}",
        f"- status: {meta.get('status', '')}",
        f"- total_rounds: {len(rounds)}",
        "",
        "## Rounds",
        "",
    ]
    for round_path in rounds:
        result = read_json(result_path(round_path))
        lines.extend(
            [
                f"### {round_path.name}",
                "",
                f"- status: {result.get('status', 'unknown')}",
                f"- ask: {round_path / '01_ask_chatgpt.md'}",
                f"- model_response: {round_path / '03_model_response_raw.md'}",
                f"- patch: {round_path / '04_response_patch.diff'}",
                f"- tests_passed: {result.get('tests_passed', 'not run')}",
                f"- report: {round_path / '09_round_report.md'}",
                "",
            ]
        )
    final_diff = git_output_or_degraded(["diff", "--stat"], root, "git diff stat")
    final_diff_full = git_output_or_degraded(["diff"], root, "git diff")
    any_failed = any(read_json(result_path(path)).get("tests_passed") is False for path in rounds)
    lines.extend(
        [
            "## Final Git Diff Summary",
            "",
            "```text",
            final_diff,
            "```",
            "",
            "## Unpassed Tests",
            "",
            "Some tests failed or were not run." if any_failed else "No failed tests recorded.",
            "",
            "## Risks",
            "",
            "- No automatic commit was created.",
            "- Review generated patches and test logs before committing.",
            "- Degraded mode is used when git metadata is unavailable." if "[degraded mode]" in final_diff_full else "- Git metadata was available for final diff collection.",
            "",
            "## Suggested Next Steps",
            "",
            "- Review each round report.",
            "- Run project-specific tests manually if needed.",
            "- Commit only after reviewing the diff.",
            "",
            "## Suggested Commit Message",
            "",
            "```text",
            f"SEE: {str(meta.get('task', 'update')).strip()[:72]}",
            "```",
        ]
    )
    write_text(run_path / "final_report.md", "\n".join(lines) + "\n")
    _print(f"Final report generated: {run_path / 'final_report.md'}")


def show_status() -> None:
    root = project_root()
    try:
        run_path = current_run_dir(root)
    except RuntimeError as exc:
        _print(str(exc))
        return
    meta = load_run_meta(run_path)
    round_path = current_round_dir(run_path)
    result = read_json(result_path(round_path))
    next_action = "python see.py collect"
    if (round_path / "01_ask_chatgpt.md").exists():
        next_action = "python see.py paste"
    if result.get("patch_extracted"):
        next_action = "python see.py apply"
    if result.get("patch_applied"):
        next_action = "python see.py test"
    if result.get("tests_passed") is True:
        next_action = "python see.py report"
    elif result.get("tests_passed") is False:
        next_action = "python see.py next"
    _print(f"Current run: {meta.get('run_id', run_path.name)}")
    _print(f"Task: {meta.get('task', '')}")
    _print(f"Current round: {round_path.name}")
    _print(f"Last result: {result.get('status', 'not started')}")
    _print(f"Next: {next_action}")


if APP:

    @APP.command("init")
    def init_cmd() -> None:
        init_project()

    @APP.command("start")
    def start_cmd(task: str) -> None:
        start_run(task)

    @APP.command("collect")
    def collect_cmd() -> None:
        collect_context()

    @APP.command("paste")
    def paste_cmd() -> None:
        paste_response()

    @APP.command("apply")
    def apply_cmd() -> None:
        apply_patch_command()

    @APP.command("test")
    def test_cmd() -> None:
        test_command()

    @APP.command("next")
    def next_cmd() -> None:
        next_round()

    @APP.command("report")
    def report_cmd() -> None:
        generate_final_report()

    @APP.command("status")
    def status_cmd() -> None:
        show_status()


def fallback_main(argv: list[str]) -> int:
    commands = {
        "init": lambda args: init_project(),
        "start": lambda args: start_run(" ".join(args).strip()),
        "collect": lambda args: collect_context(),
        "paste": lambda args: paste_response(),
        "apply": lambda args: apply_patch_command(),
        "test": lambda args: test_command(),
        "next": lambda args: next_round(),
        "report": lambda args: generate_final_report(),
        "status": lambda args: show_status(),
    }
    if len(argv) < 2 or argv[1] not in commands:
        _print("Usage: python see.py [init|start|collect|paste|apply|test|next|report|status]")
        return 2
    if argv[1] == "start" and len(argv) < 3:
        _print('Usage: python see.py start "任务描述"')
        return 2
    try:
        commands[argv[1]](argv[2:])
        return 0
    except Exception as exc:  # noqa: BLE001 - fallback CLI should show clean errors
        _print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    if APP:
        APP()
    else:
        raise SystemExit(fallback_main(sys.argv))
