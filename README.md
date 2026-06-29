# SEE Workbench

SEE Workbench is a file-driven, semi-automatic development workbench. It does not call model APIs and does not control ChatGPT, DeepSeek, Gemini, or any browser. The user manually copies an ask file into a web model, copies the model response back, and SEE preserves every round as local evidence.

## Install

Python 3.10+ is required.

Optional runtime dependencies:

```bash
pip install typer rich pyyaml pytest
```

The CLI includes a standard-library fallback so the MVP can run even when `typer`, `rich`, or `pyyaml` are not installed.

## Workflow

```bash
python see.py init
python see.py start "修复一个问题"
python see.py collect
python see.py paste
python see.py apply
python see.py test
python see.py next
python see.py report
python see.py status
```

`paste` reads from standard input until a single line `EOF`.

## Round Package

Every run is stored under `.see/runs/<run_id>/`. Each `round_xxx` directory keeps the ask, copy-to-model text, raw model response, extracted patch, before and after diffs, test logs, round report, result JSON, changed files, project tree, selected files, git status, and collect result.

Historical round directories are not overwritten by `next`.

## Boundaries

- No OpenAI API.
- No DeepSeek API.
- No Gemini API.
- No Ollama.
- No browser automation.
- No Playwright or Selenium.
- No FastAPI.
- No React, Electron, Tauri, WebView, or desktop UI.
- No database.
- No automatic git commit.
- No automatic business-code generation. SEE only applies a patch when the user runs `python see.py apply`.

## Testing

```bash
python -m pytest -q
```
