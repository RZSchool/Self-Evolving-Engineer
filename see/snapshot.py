from __future__ import annotations

from pathlib import Path
from typing import Any

from .git_manager import git_status
from .paths import current_run_path, result_path, run_meta_path, runs_dir, see_dir
from .text_utils import iso_now, read_json, round_name, write_json, write_text


SYNC_RULES = [
    "我们现在使用 SEE 自迭代。",
    "后续项目推进不再默认生成 Codex 提示词。",
    "同步文件必须同时包含当前状态、SEE 自迭代工作流程、常用命令、边界规则和下一步操作建议。",
    "新对话恢复后，不要要求用户重复解释 SEE 的命令与工作流程。",
    (
        "无论 SEE 迭代自身还是迭代其它本地工程，只要通过 SEE 管理，"
        "都必须在同步文件中保留 SEE 工作流程、常用命令、当前目标工程信息、"
        "目标工程测试命令、边界规则和下一步建议。"
    ),
    (
        "生成补丁前必须以用户当前本地文件内容为准；如果未读取当前文件，"
        "不得手写基于旧上下文的补丁。"
    ),
    (
        "preview-patch 只代表安全扫描通过，不代表补丁格式可应用；"
        "apply 前必须执行 git apply --check 当前轮次的 04_response_patch.diff。"
    ),
    (
        "模型回复文件必须是可被 git apply --check 校验通过的 unified diff，"
        "不允许只凭人工拼接的 diff 进入 apply。"
    ),
]


STANDARD_WORKFLOW = [
    "用户提出下一轮 SEE 任务。",
    "SEE 创建运行记录。",
    "SEE 收集项目上下文并生成 Round Package。",
    "用户把 02_copy_to_model.txt 交给网页模型生成 unified diff。",
    "用户将模型回复保存为 model_response.md。",
    "SEE 导入回复并提取补丁。",
    "SEE 预览补丁并执行安全检查。",
    "用户执行 git apply --check 校验当前轮次补丁。",
    "用户检查后由 SEE 应用补丁。",
    "SEE 运行测试。",
    "SEE 生成 round report 与 final_report.md。",
    "SEE 生成 snapshot.json 与 snapshot.md。",
    "用户人工验收并手动 git commit。",
]


COMMON_COMMANDS = [
    ("进入项目目录", "cd E:\\workspace\\SEE"),
    ("查看 Git 状态", "git status"),
    ("初始化 SEE", "python see.py init"),
    ("开始新任务", 'python see.py start "your task"'),
    ("收集上下文", "python see.py collect"),
    ("导入模型回复", "python see.py import-response model_response.md"),
    ("预览补丁", "python see.py preview-patch"),
    (
        "检查补丁是否可应用",
        (
            "$run = Get-Content .see\\current_run.txt\n"
            "$patch = \".see\\runs\\$run\\round_001\\04_response_patch.diff\"\n"
            "git apply --check $patch"
        ),
    ),
    ("应用补丁", "python see.py apply"),
    ("运行测试", "python see.py test"),
    ("生成下一步建议", "python see.py plan"),
    ("生成最终报告", "python see.py report"),
    ("生成快照", "python see.py snapshot"),
    ("查看状态", "python see.py status"),
    ("生成 Dashboard", "python see.py dashboard"),
    ("打开 Dashboard", "python see.py dashboard --open"),
    ("创建下一轮修复", "python see.py next"),
    ("手动提交", 'git add . && git commit -m "message"'),
]


def _numbered(items: list[str]) -> str:
    return "\n".join(f"{index}. {item}" for index, item in enumerate(items, start=1))


def _command_list(items: list[tuple[str, str]]) -> str:
    lines: list[str] = []
    for label, command in items:
        lines.extend([f"### {label}", "", "```powershell", command, "```", ""])
    return "\n".join(lines).rstrip()


def _bullet_list(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _read_current_run_id(root: Path) -> str | None:
    path = current_run_path(root)
    if not path.exists():
        return None
    run_id = path.read_text(encoding="utf-8").strip()
    return run_id or None


def _current_round_path(run_path: Path, meta: dict[str, Any]) -> Path:
    round_number = int(meta.get("current_round", 1) or 1)
    return run_path / round_name(round_number)


def build_snapshot(root: Path) -> dict[str, Any]:
    status = git_status(root)
    run_id = _read_current_run_id(root)
    run_path = runs_dir(root) / run_id if run_id else None
    meta = read_json(run_meta_path(run_path)) if run_path and run_path.exists() else {}
    round_path = _current_round_path(run_path, meta) if run_path else None
    result = read_json(result_path(round_path)) if round_path and round_path.exists() else {}

    current_round = meta.get("current_round")
    if current_round is None and result.get("round") is not None:
        current_round = result.get("round")

    return {
        "project": "SEE Workbench / Self-Evolving Engineer",
        "snapshot_version": 1,
        "generated_at": iso_now(),
        "project_root": str(root),
        "current_run": run_id,
        "current_round": current_round,
        "task": meta.get("task"),
        "run_status": meta.get("status", "no_current_run" if not run_id else "unknown"),
        "round_status": result.get("status", "no_current_round" if not result else "unknown"),
        "next_action": result.get("next_action"),
        "patch_extracted": result.get("patch_extracted"),
        "patch_applied": result.get("patch_applied"),
        "tests_passed": result.get("tests_passed"),
        "git": {
            "clean": status.exit_code == 0 and status.output.strip() == "",
            "degraded": status.degraded,
            "exit_code": status.exit_code,
            "status_short": status.output,
        },
        "files": {
            "snapshot_json": ".see/snapshot.json",
            "snapshot_md": ".see/snapshot.md",
            "current_run_file": ".see/current_run.txt",
        },
        "sync": {
            "mode": "SEE 自迭代",
            "rules": SYNC_RULES,
            "workflow": STANDARD_WORKFLOW,
            "commands": [
                {"label": label, "command": command}
                for label, command in COMMON_COMMANDS
            ],
            "do_not_default_to_codex_prompt": True,
            "requires_git_apply_check": True,
            "requires_current_file_context": True,
        },
    }


def render_snapshot_markdown(snapshot: dict[str, Any]) -> str:
    git = snapshot.get("git", {})
    clean = "是" if git.get("clean") else "否"
    degraded = "是" if git.get("degraded") else "否"
    git_status_text = str(git.get("status_short") or "").strip() or "无"

    return f"""# SEE Project Snapshot

## 当前状态

- 项目：{snapshot.get("project")}
- 当前运行 ID：{snapshot.get("current_run") or "无"}
- 当前轮次：{snapshot.get("current_round") or "无"}
- 当前任务：{snapshot.get("task") or "无"}
- Run 状态：{snapshot.get("run_status")}
- Round 状态：{snapshot.get("round_status")}
- 下一步：{snapshot.get("next_action") or "无"}

## 结果状态

- 是否已提取补丁：{snapshot.get("patch_extracted")}
- 是否已应用补丁：{snapshot.get("patch_applied")}
- 测试是否通过：{snapshot.get("tests_passed")}

## Git 状态

- 工作区是否干净：{clean}
- 是否降级模式：{degraded}
- git status --short：

```text
{git_status_text}
```

## SEE 自迭代同步规则

{_bullet_list(SYNC_RULES)}

## 标准工作流程

{_numbered(STANDARD_WORKFLOW)}

## 常用命令

{_command_list(COMMON_COMMANDS)}

## 迭代其它工程时的同步要求

SEE 是工作台，其它本地工程是 SEE 管理的目标项目。

当 SEE 迭代其它本地工程时，同步文件必须同时恢复：

- SEE 工作流程。
- SEE 常用命令。
- 当前目标工程名称。
- 当前目标工程路径。
- 当前目标工程测试命令。
- 当前目标工程 Git 状态。
- 当前目标工程边界规则。
- 下一步建议。

## 补丁生成与校验规则

生成补丁前必须以用户当前本地文件内容为准；如果未读取当前文件，不得手写基于旧上下文的补丁。

`preview-patch` 只代表安全扫描通过，不代表补丁格式可应用。`apply` 前必须执行 `git apply --check` 当前轮次的 `04_response_patch.diff`。

## 新对话恢复要求

新开对话后，把本文件内容发给模型，用于恢复 SEE 项目状态。

模型应直接恢复当前项目状态、SEE 自迭代流程、常用命令、固定边界和下一步建议。不要重新要求用户解释 SEE 的命令与工作流程。

## 新对话同步提示

同步时不要只同步状态，也要同步命令与工作流程，避免用户每次重复说明。

请继续遵守以下边界：

- 不调用模型 API。
- 不读取网页。
- 不控制网页。
- 不修改 .see/runs 历史。
- 不自动 git commit。
- Dashboard 不执行本地命令。
"""


def write_snapshot(root: Path) -> tuple[Path, Path]:
    out_dir = see_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshot = build_snapshot(root)
    snapshot_json = out_dir / "snapshot.json"
    snapshot_md = out_dir / "snapshot.md"
    write_json(snapshot_json, snapshot)
    write_text(snapshot_md, render_snapshot_markdown(snapshot))
    return snapshot_json, snapshot_md
