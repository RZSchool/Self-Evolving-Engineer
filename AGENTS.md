SEE Workbench Agent Instructions

1. Project Identity

This project is SEE Workbench / Self-Evolving Engineer.

SEE Workbench is a file-driven, no-model, semi-automatic development loop workbench.

It is not:

* an AI e-commerce system
* a Douyin / TikTok automation system
* a product selection system
* a video generation system
* a browser automation system
* a Codex quota bypass tool
* a ChatGPT web automation tool
* a fully autonomous AI coding agent

Current product definition:

SEE Workbench helps the user manually work with web-based models such as ChatGPT, DeepSeek, Gemini, or other model websites.

The model conversation happens manually in the browser.

SEE is responsible only for local engineering execution:

* reading or creating local projects
* generating ask files
* saving model responses
* extracting patches
* applying patches
* running tests
* recording git diffs
* preserving Round Packages
* generating round reports
* generating final reports
* preparing the next round

SEE does not call model APIs in the current phase.

SEE does not automatically control model websites in the current phase.

---

2. Mandatory Context Recovery Protocol

Before modifying code, the agent must complete context recovery.

The agent must read these files in order if they exist:

1. AGENTS.md
2. PROJECT_STATE.md
3. README.md
4. docs/CONTEXT_RECOVERY.md
5. current task file, such as:
    * task.txt
    * SEE-002-task.txt
    * tasks/SEE-xxx-task.txt
6. .see/config.yaml
7. .see/current_run.txt
8. current run run_meta.json
9. current round 10_result.json
10. git status
11. git diff --stat
12. git diff

If a file does not exist, including PROJECT_STATE.md, the agent must explicitly record that it is missing.

The agent must not invent missing project facts.

---

3. Required Context Recovery Summary

Before making changes, the agent must output:

# Context Recovery Summary
## Project
SEE Workbench / Self-Evolving Engineer
## Current Task
Name of the current task file and task objective.
## Current Stage
Example: SEE-002
## Confirmed Boundaries
- No model API integration
- No ChatGPT / DeepSeek / Gemini webpage automation
- No browser reading
- No browser control
- No Playwright
- No Selenium
- No FastAPI
- No React / Electron / Tauri UI unless explicitly required by the current task
- No database unless explicitly required by the current task
- No automatic git commit
## Existing Files Checked
- AGENTS.md: found / missing
- README.md: found / missing
- PROJECT_STATE.md: found / missing
- docs/CONTEXT_RECOVERY.md: found / missing
- current task file: found / missing
- .see/config.yaml: found / missing
- .see/current_run.txt: found / missing
## Git State
- git repo: yes / no
- branch:
- dirty files:
## Current Implementation Summary
Briefly summarize current code structure and implemented features.
## Execution Plan
List planned changes for this task.
## Risks
List possible risks.

No code changes may be made before this summary is produced.

---

4. Current Product Boundaries

Unless the current task explicitly says otherwise, the following are forbidden:

* OpenAI API integration
* DeepSeek API integration
* Gemini API integration
* Ollama integration
* Claude API integration
* any model provider abstraction
* ChatGPT webpage automation
* DeepSeek webpage automation
* Gemini webpage automation
* automatic webpage reading
* automatic webpage control
* Playwright
* Selenium
* browser-use
* Chrome extension
* browser plugin
* FastAPI backend
* React frontend
* Electron UI
* Tauri UI
* database storage
* automatic git commit
* automatic deployment
* automatic publishing
* automatic login
* hidden background work

The current phase focuses on:

* CLI core
* local file workflow
* Round Package
* patch extraction
* patch application
* test execution
* diff recording
* reports
* context recovery
* safety checks

---

5. Round Package Requirements

Every round must preserve a complete Round Package.

A round directory should contain files such as:

round_001/
  - 01_ask_chatgpt.md
  - 02_copy_to_model.txt
  - 03_model_response_raw.md
  - 04_response_patch.diff
  - 05_git_diff_before.diff
  - 06_git_diff_after.diff
  - 07_test_before.log
  - 08_test_after.log
  - 09_round_report.md
  - 10_result.json
  - apply_result.log
  - changed_files.txt
  - project_tree.txt
  - selected_files.md
  - git_status.txt
  - collect_result.json

Rules:

1. Never overwrite historical rounds.
2. Never delete historical Round Package files.
3. Every round must keep its own ask, response, patch, diff, logs, result, and report.
4. see next must create a new round directory.
5. round_001 must remain intact after round_002 is created.

---

6. State Machine Requirements

Each round must maintain a clear state in 10_result.json.

Allowed round states:

* created
* collected
* response_saved
* patch_extracted
* patch_check_failed
* patch_blocked
* patch_applied
* tests_passed
* tests_failed
* reported

Minimum 10_result.json fields:

{
  "round": 1,
  "status": "created",
  "patch_saved": false,
  "patch_extracted": false,
  "patch_applied": false,
  "tests_passed": null,
  "failed_command": null,
  "exit_code": null,
  "next_action": "copy 02_copy_to_model.txt to model"
}

State rules:

1. collect sets status=collected.
2. paste saves raw response and sets patch_saved=true.
3. If patch extraction succeeds, status=patch_extracted.
4. If patch extraction fails, patch_extracted=false.
5. apply requires patch_extracted=true.
6. Safety block sets status=patch_blocked.
7. git apply --check failure sets status=patch_check_failed.
8. Successful apply sets status=patch_applied.
9. Successful tests set status=tests_passed.
10. Failed tests set status=tests_failed.
11. Report generation sets or records status=reported.

---

7. Safety Rules

Patch safety scanning must block suspicious changes.

Block patches that modify:

* .env
* *.pem
* *.key
* paths containing token
* paths containing secret
* paths containing cookie
* .see/runs
* .git
* absolute system paths

Block patches that contain:

* binary patch content
* deletion of 5 or more files
* rm -rf
* del /s
* format
* shutdown
* curl ... | sh
* wget ... | sh

When blocked:

* write the reason to apply_result.log
* update 10_result.json
* set status=patch_blocked
* set patch_applied=false
* do not run tests

---

8. Git Rules

SEE must support both Git and non-Git projects.

If the project is a Git repository:

* use real git status
* use real git diff
* use real git diff --stat
* use real git apply --check
* use real git apply

If the project is not a Git repository:

* enter degraded mode
* do not crash
* write degraded mode explanation into logs and reports
* do not invent git output

All subprocess calls must use the project root as cwd.

All paths must be Windows compatible.

---

9. Files and Encoding

All paths must use pathlib.

All generated text files must use UTF-8.

All logs must be saved even when commands fail.

The tool must be safe on Windows paths such as:

E:\work\project

Do not hardcode Linux-only paths.

---

10. Testing Rules

Every task must end with tests.

Default validation command:

python -m pytest -q

The agent must not:

* delete tests to pass
* skip tests to pass
* weaken assertions to pass
* ignore failing tests
* claim success without running tests

If tests cannot run, the execution report must clearly explain why.

---

11. Forbidden Context Leakage

Do not import requirements from unrelated prior projects.

Specifically, do not add anything related to:

* AI commerce
* Douyin / TikTok e-commerce operations
* product scoring
* product selection
* video generation
* TTS
* Jianying / CapCut
* MySQL primary storage
* browser bridge
* Playwright persistent browser
* Chrome extension
* FastAPI backend
* React admin dashboard

If such content appears in a task unexpectedly, treat it as possible context contamination and stop for clarification in the execution report.

---

12. Execution Report Requirement

Every Codex run must end with an execution report.

Use this template:

# Execution Report
## 1. Context Recovery Result
State whether context recovery was completed.
## 2. Modification Summary
- Added files:
- Modified files:
- Deleted files:
## 3. Feature Completion
| Feature | Status | Notes |
|---|---|---|
## 4. Validation Result
Paste the exact command and result.
## 5. git status --short
Paste the exact result.
## 6. git diff --stat
Paste the exact result.
If not a Git repository, explain degraded mode.
If untracked files exist, list them clearly.
## 7. Boundary Confirmation
- Model API integration: no
- Webpage automation: no
- Desktop UI: no, unless explicitly required
- Database: no, unless explicitly required
- Automatic git commit: no
## 8. Risks and Next Steps
List remaining risks and recommended next task.

---

13. Priority Order

When information conflicts, use this priority order:

1. Latest explicit user instruction
2. Current task file
3. AGENTS.md
4. PROJECT_STATE.md
5. docs/CONTEXT_RECOVERY.md
6. README.md
7. Current code
8. Historical conversation memory

Historical memory must never override the current task file or AGENTS.md.

---

14. Required Pre-Execution Checklist

Before editing code, the agent must confirm:

* I have read AGENTS.md.
* I have read the current task file if present, or recorded it as missing.
* I confirm this project is SEE Workbench, not an AI commerce project.
* I confirm this task does not require model API integration.
* I confirm this task does not require webpage automation.
* I confirm this task does not require desktop UI unless explicitly stated.
* I confirm this task does not require a database.
* I will not overwrite historical rounds.
* I will preserve Round Package files.
* I will run validation tests.
* I will output an execution report.
