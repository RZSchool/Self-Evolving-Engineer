# SEE Workbench

SEE Workbench, short for Self-Evolving Engineer, is a file-driven semi-automatic development workbench. It helps a human run a local development loop while the human manually uses ChatGPT, DeepSeek, Gemini, or another web model to produce patches.

SEE does not call model APIs, does not log in to web products, and does not control a browser. It only reads local project files, creates round packages, stores model responses, extracts patches, applies patches when the user asks, runs configured tests, and writes evidence reports.

## Mandatory Agent Context

Before executing any SEE task, Codex, ChatGPT, or any other agent must read `AGENTS.md`, `PROJECT_STATE.md`, and the current task file if present.

`AGENTS.md` remains the highest-priority project constraint file.

Every agent run must complete and output the required context recovery summary before making changes. The agent must confirm the project is SEE Workbench / Self-Evolving Engineer and must not confuse it with any unrelated project, including AI commerce, Douyin / TikTok automation, product selection, video generation, browser automation, model API integration, desktop UI, or database work.

## Install

Python 3.10+ is required.

On Windows, run the installer from this repository:

```powershell
.\install-see.cmd
```

The installer bootstraps the local environment automatically:

- creates `.venv` when missing;
- upgrades pip inside `.venv`;
- installs `requirements.txt` inside `.venv`;
- writes the project-local launcher to `bin\see.cmd`;
- adds this repository `bin` directory to the user PATH.

No administrator PowerShell is required. The installer does not install SEE into the system Python or the user `AppData` Python package directory.

After installation, open a new PowerShell window. Then `see <command>` can be run from any target project directory. SEE still uses the current working directory as the project root.

To reinstall the launcher without bootstrapping `.venv`, run:

```powershell
.\install-see.cmd --no-bootstrap
```

To uninstall the SEE command launcher:

```powershell
.\uninstall-see.cmd
```

To also remove the project virtual environment:

```powershell
.\uninstall-see.cmd --remove-venv
```

`typer`, `rich`, and `pyyaml` are installed into `.venv` by the installer. The CLI also has a standard-library fallback so the core MVP can run in a minimal Python environment.

## Commands

```bash
python see.py init
python see.py start "fix a bug"
python see.py collect
python see.py paste
python see.py import-response model_response.md
python see.py preview-patch
python see.py plan
python see.py apply
python see.py test
python see.py next
python see.py report
python see.py status
python see.py dashboard
```

After running `install-see.cmd`, the same workflow can use the shorter command:

```bash
see init
see start "fix a bug"
see collect
see import-response model_response.md
see preview-patch
see apply
see test
see report
see status
see dashboard
```

The installed `see` command is intentionally directory-based. For example, running `see init` inside another local project creates that project's own `.see/` directory.

## One Round Example

```bash
python see.py init
python see.py start "modify sample.py"
python see.py collect
```

Open `.see/runs/<run_id>/round_001/02_copy_to_model.txt`, paste it into your web model, and ask for a unified diff patch. Then paste the model response back:

```bash
python see.py paste
```

End input with a single line:

```text
EOF
```

Then apply and test:

```bash
python see.py apply
python see.py test
python see.py report
python see.py status
```

## Failure And Next Round

If `python see.py test` fails, SEE records `08_test_after.log`, updates `10_result.json` to `tests_failed`, and allows:

```bash
python see.py next
```

`next` creates `round_002` without overwriting `round_001`. The new ask includes the previous response, patch, after diff, test log, round report, and result JSON. It tells the model to fix only the current failure.

## Round Package

Every round is a complete evidence package under `.see/runs/<run_id>/round_xxx/`.

Key files:

- `01_ask_chatgpt.md`
- `02_copy_to_model.txt`
- `03_model_response_raw.md`
- `04_response_patch.diff`
- `05_git_diff_before.diff`
- `06_git_diff_after.diff`
- `07_test_before.log`
- `08_test_after.log`
- `09_round_report.md`
- `10_result.json`
- `apply_result.log`
- `changed_files.txt`
- `project_tree.txt`
- `selected_files.md`
- `git_status.txt`
- `collect_result.json`

Historical round directories are never overwritten by `next`.

## State Machine

Each round maintains `10_result.json` with these core fields:

```json
{
  "round": 1,
  "status": "collected",
  "patch_saved": false,
  "patch_extracted": false,
  "patch_applied": false,
  "tests_passed": null,
  "failed_command": null,
  "exit_code": null,
  "next_action": "paste model response"
}
```

Allowed statuses:

- `created`
- `collected`
- `response_saved`
- `patch_extracted`
- `patch_check_failed`
- `patch_blocked`
- `patch_applied`
- `tests_passed`
- `tests_failed`
- `reported`

## Patch Extraction

`paste` stores the full raw response in `03_model_response_raw.md` and extracts only the unified diff into `04_response_patch.diff`.

Supported formats:

- Plain `diff --git ...`
- Markdown ` ```diff ` blocks
- Plain Markdown code blocks
- Responses with text before or after the diff
- Multi-file unified diffs
- CRLF and LF input

If no diff is found, no fake patch is written and `patch_extracted=false`.

## Import Model Response From File

Instead of interactive paste:

```bash
python see.py import-response model_response.md
```

This saves the raw response to `03_model_response_raw.md` and extracts `04_response_patch.diff`.

The command does not apply the patch and does not run tests. It rejects binary files and oversized response files.

## Preview Patch Before Apply

```bash
python see.py preview-patch
```

This generates:

```text
patch_preview.md
patch_preview.json
```

It does not apply the patch, does not modify business files, and does not run tests.

## Safety Scan

Before apply, SEE blocks patches that modify:

- `.env`
- `*.pem`
- `*.key`
- paths containing `token`, `secret`, or `cookie`
- `.see/runs`
- `.git`
- absolute or system paths
- binary patches
- deletion of 5 or more files

SEE also blocks dangerous command patterns inside patches:

- `rm -rf`
- `del /s`
- `format`
- `shutdown`
- `curl ... | sh`
- `wget ... | sh`

Blocked patches are recorded in `apply_result.log` and `10_result.json` with `status=patch_blocked`.

## Degraded Mode

When the current directory is not a git repository, SEE does not crash. Git status, diff, diff stat, and apply checks return degraded-mode evidence text. Patch application is not continued after a failed check.

Inside a real git repository, SEE runs real `git status`, `git diff`, `git apply --check`, `git apply`, and `git diff --stat` commands with `cwd=project_root`.

## Static Dashboard

Generate a local static dashboard:

```bash
python see.py dashboard
```

Output:

```text
.see/dashboard/index.html
```

Open this file in a browser to review:

- current run
- rounds
- Round Package files
- ask file
- patch
- test log
- round report
- final report

Optional arguments:

```bash
python see.py dashboard --run-id <run_id>
python see.py dashboard --open
```

`--open` opens the generated local HTML file with the system default browser. It does not read or control browser content.

The dashboard does not call model APIs, read webpages, control webpages, or embed ChatGPT, DeepSeek, or Gemini. It only reads local `.see/runs` evidence files and generates a static HTML file.

### Dashboard Empty State

If no current run exists:

```bash
python see.py dashboard
```

SEE still generates:

```text
.see/dashboard/index.html
```

The page shows next-step instructions:

```text
python see.py init
python see.py start "your task"
python see.py collect
python see.py dashboard
```

### Dashboard Options

```bash
python see.py dashboard
python see.py dashboard --run-id <run_id>
python see.py dashboard --open
```

`--run-id` renders a specific run under `.see/runs/<run_id>/`. If the run is missing, SEE generates an error dashboard instead of crashing.

`--open` opens only the generated local `.see/dashboard/index.html` file with the system default browser.

### Dashboard Interaction

The dashboard includes current-round file tabs, round switching, copy buttons, and a manual model response helper. The helper can preview and copy an extracted diff from text pasted by the user.

The dashboard does not read model webpages, does not control browsers, does not call model APIs, and does not write model responses directly to Round Package files. Users still save model responses through `python see.py paste` or `python see.py import-response model_response.md`.

### Dashboard Command Guide

The static dashboard can show suggested commands and copy buttons.

It cannot execute local commands directly.

This is intentional for safety.

Suggested commands include:

```bash
python see.py import-response model_response.md
python see.py preview-patch
python see.py apply
python see.py test
python see.py next
python see.py report
```

The dashboard also displays `patch_preview.md` and `patch_preview.json` when they exist.

## Three-Column Static Workbench

The dashboard uses a three-column layout:

- Left: Local Execution, Action Plan, Command Guide, Run Timeline
- Center: Round Package, file tabs, previews, reports
- Right: Web Model Assistant with external links and manual workflow guidance

The right panel does not embed ChatGPT, DeepSeek, or Gemini.

SEE does not read, scrape, or control model webpages.

The dashboard cannot execute local commands directly.

## Dashboard Readability Features

The static dashboard includes:

- diff highlighting
- round state flow
- package health
- action plan risk display
- file existence indicators

These features are display-only.

The dashboard still cannot execute local commands, read model webpages, control model webpages, or call model APIs.

## Action Plan

Generate a safe next-step plan:

```bash
python see.py plan
```

This creates:

```text
action_plan.md
action_plan.json
```

The action plan explains:

- current round state
- recommended next action
- suggested commands
- risk level
- whether user confirmation is required
- evidence files
- warnings and boundaries

Optional arguments:

```bash
python see.py plan --run-id <run_id>
python see.py plan --round 2
```

The dashboard can display the action plan and copy commands, but it cannot execute commands directly.

`see plan` does not call models, does not read webpages, does not execute apply/test, and does not commit changes.

## Current Boundaries

- No OpenAI API.
- No DeepSeek API.
- No Gemini API.
- No Ollama.
- No browser automation.
- No Playwright, Selenium, or browser-use.
- No FastAPI.
- No React, Electron, Tauri, WebView, or desktop UI.
- No database.
- No automatic git commit.
- No guarantee that a model-generated patch is correct.
- Safety scanning is static and heuristic, not absolute security.

## Roadmap

- SEE-003: static local dashboard for run status, Round Package files, previews, and reports.
- SEE-004: dashboard interaction enhancements: empty state, tabs, copy buttons, manual response helper.
- SEE-005: command assistance, response import, patch preview, and dashboard command guide.
- SEE-006: action plan layer for safe next-step recommendations.
- SEE-007: static three-column workbench prototype.
- SEE-008: dashboard readability, diff highlighting, state flow, and package health.
- SEE-009: command confirmation design document and local command execution safety plan.

## Tests

```bash
python -m pytest -q
```


### Dashboard 中文优先可读性

Dashboard 是中文优先的静态本地工作台。

- Dashboard 只展示本地 `.see/runs` 证据文件，不执行命令。
- Dashboard 不读取、不抓取、不控制 ChatGPT、DeepSeek、Gemini 或其他网页模型。
- 用户仍需手动复制提示词、手动粘贴模型回复。
- Dashboard 会显示当前状态、证据包、补丁、安全预览、测试日志、报告和下一步建议。
- 内部状态值仍保留英文，例如 `patch_extracted`、`tests_passed`。
- 界面展示会把内部状态映射成中文，例如“已提取补丁”“测试通过”。
- 如果补丁检查失败，Dashboard 会提示“不能应用”，并建议重新导入修正后的模型回复。
- 缺失文件会显示中文说明，例如“尚未导入模型回复”“测试尚未运行”。

Dashboard 仍然不会自动应用补丁、不会自动运行测试、不会自动 git commit。

### Dashboard 真中文渲染

Dashboard 的中文界面由 `see/dashboard_builder.py` 在生成 HTML 时直接写出。

- 不依赖浏览器端 JavaScript 翻译。
- 不在 script 或 comment 中塞中文字符串来通过测试。
- Dashboard 仍然只展示本地证据文件，不执行本地命令。
- Dashboard 仍然不读取、不抓取、不控制任何网页模型。
- 用户仍需手动复制提示词、手动保存模型回复并运行 import-response。
- 内部状态值可以保留英文，用户可见界面展示为中文。
- import-response 支持包含 Markdown 代码围栏的文档 diff，不应截断 patch。

### Action Plan 中文完成态

`python see.py plan` 会生成中文优先的 `action_plan.md` 和结构化的 `action_plan.json`。

- `action_plan.md` 的用户可见标题、状态、建议操作、风险等级、原因、警告和边界说明均为中文。
- 空警告显示为“无”，不会显示为 `None` 或“未运行”。
- 当当前轮次状态为 `reported` 且 `git status --short` 为空时，Action Plan 会提示本轮已完成，可以开始下一轮任务。
- 当当前轮次状态为 `reported` 但工作区仍有未提交修改时，Action Plan 仍会提示人工检查后手动提交。
