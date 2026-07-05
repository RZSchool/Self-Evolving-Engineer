# PROJECT_STATE.md

# SEE Workbench Project State

## Current Stage

SEE-008 dashboard readability and state visualization.

SEE-001 through SEE-008 are complete.

## Product Definition

SEE Workbench / Self-Evolving Engineer is a file-driven, no-model, semi-automatic development loop workbench.

The user manually works with web-based models such as ChatGPT, DeepSeek, Gemini, or other model websites.

SEE handles local engineering execution:

- project reading
- ask file generation
- model response preservation
- patch extraction
- patch safety scanning
- patch application
- test execution
- git diff recording
- Round Package preservation
- round report generation
- final report generation
- next round preparation

## Current Boundaries

SEE currently does not:

- call OpenAI API
- call DeepSeek API
- call Gemini API
- call Ollama
- call Claude API
- implement model provider abstraction
- read model webpages
- control model webpages
- automate ChatGPT / DeepSeek / Gemini
- use Playwright
- use Selenium
- use browser-use
- provide FastAPI backend
- provide React / Electron / Tauri UI
- use database storage
- automatically git commit

## Completed Milestones

### SEE-001

Initial CLI MVP.

Completed:

- `see init`
- `see start`
- `see collect`
- `see paste`
- `see apply`
- `see test`
- `see next`
- `see report`
- `see status`
- basic Round Package
- pytest: 5 passed

### SEE-002

Real project hardening.

Completed:

- modularized from single-file `see.py` into `see/` package
- state machine for round lifecycle
- Git manager with degraded mode
- patch parser for raw model responses
- patch safety scanner
- enhanced collect
- enhanced next
- enhanced report
- real git integration tests
- pytest: 20 passed

### SEE-002A Review

Governance audit completed.

Result:

- `AGENTS.md`: passed with minor suggestions
- `README.md`: passed
- Git working tree: clean
- no untracked files
- no model API integration detected
- no webpage automation detected
- no desktop UI detected
- no database detected

### SEE-002B

Governance cleanup.

Completed:

- add `PROJECT_STATE.md`
- refine `AGENTS.md`
- keep tests passing

### SEE-003

Static dashboard MVP.

Completed:

- `see dashboard`
- static HTML output at `.see/dashboard/index.html`
- run summary
- round timeline
- Round Package file browser
- ask preview
- patch preview
- test log preview
- round report preview
- final report preview
- dashboard_result.json

### SEE-004

Dashboard interaction enhancements.

Completed:

- empty state dashboard
- `see dashboard --run-id`
- `see dashboard --open`
- round tabs
- copy buttons
- manual model response helper
- diff extraction preview in static HTML
- improved dashboard tests

Still forbidden:

- model API integration
- webpage reading
- webpage control
- browser automation
- database storage
- automatic git commit

### SEE-005

Command assistance, response import, and patch preview.

Completed:

- `see import-response <file_path>`
- `see preview-patch`
- `patch_preview.md`
- `patch_preview.json`
- Dashboard Command Guide
- Dashboard Patch Preview
- README update
- tests

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no backend service
- no database
- no automatic git commit

### SEE-006

Action Plan Layer.

Completed:

- `see plan`
- `action_plan.md`
- `action_plan.json`
- status-to-action recommendation mapping
- Dashboard Action Plan panel
- README update
- tests

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no backend service
- no database
- no automatic git commit
- Dashboard does not execute commands

### SEE-007

Static three-column workbench prototype.

Completed:

- left Local Execution panel
- center Evidence Workspace panel
- right Web Model Assistant panel
- external model links
- manual workflow guidance
- dashboard_result layout metadata
- README update
- tests

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no embedded model webpages
- no backend service
- no database
- no automatic git commit
- Dashboard does not execute commands

### SEE-008

Dashboard readability and state visualization.

Completed:

- diff highlighting
- state flow
- package health
- action plan risk display
- file existence indicators
- dashboard_result metadata update
- README update
- tests

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no embedded model webpages
- no backend service
- no database
- no automatic git commit
- Dashboard does not execute commands


### SEE-008-ZH

Dashboard 中文化与状态一致性修复。

Completed:

- Chinese-first dashboard labels
- Chinese status display mapping
- Chinese manual workflow guidance
- Chinese boundary notice
- Action Plan display aligned with current round result status
- Package Health explanation improved for failed patch-check states
- Missing file impact explanations
- README update
- tests

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no embedded model webpages
- no backend service
- no database
- no automatic git commit
- Dashboard does not execute commands

### SEE-008-ZH-B

Dashboard 真中文渲染修复。

Completed:

- removed browser-side JS text replacement approach
- dashboard generation now directly renders Chinese visible UI labels
- Chinese status display mapping in generated HTML
- Chinese Action Plan display in generated HTML
- Chinese manual workflow and boundary notice
- file status and missing-file explanations display in Chinese
- patch extraction no longer truncates on Markdown fences inside README / Markdown diffs
- tests updated to reject JS-only localization
- README update

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no embedded model webpages
- no backend service
- no database
- no automatic git commit
- Dashboard does not execute commands

### SEE-008-ZH-C

Action Plan 中文化与提交后完成态修复。

Completed:

- action_plan.md now renders Chinese visible headings
- status, recommended action, risk, boolean, reason, warning, and boundary text render in Chinese
- empty warnings render as 无 instead of None or 未运行
- reported rounds detect a clean git worktree before recommending next task start
- reported rounds with dirty git worktree still recommend manual commit review
- README update
- tests

Boundaries preserved:

- no model API
- no webpage reading
- no webpage control
- no embedded model webpages
- no backend service
- no database
- no automatic git commit
- Dashboard does not execute commands

## Required Context Recovery Files

Before any future task, the agent must read:

1. `AGENTS.md`
2. `PROJECT_STATE.md`
3. `README.md`
4. current task file, if present
5. `.see/config.yaml`, if present
6. `.see/current_run.txt`, if present
7. current run `run_meta.json`, if present
8. current round `10_result.json`, if present
9. `git status`
10. `git diff --stat`
11. `git diff`

If a file is missing, record it as missing. Do not invent its contents.

## Round Package

Every round must preserve its own evidence package.

Core files:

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

Historical rounds must never be overwritten.

## Next Recommended Stage

SEE-009 can define command confirmation and local execution safety design.

Recommended scope:

- better diff highlighting
- command confirmation design document
- local command execution safety plan
- dry-run-first command UX
- local static UI interaction refinements

Still forbidden in SEE-009 unless explicitly approved:

- model API integration
- webpage reading
- webpage control
- Playwright / Selenium / browser-use
- database storage
- automatic git commit

## Current Validation

Latest known validation:

```bash
python -m pytest -q
67 passed
```
