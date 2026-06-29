from __future__ import annotations

import html
import json
import webbrowser
from pathlib import Path
from typing import Any

from .config import load_config
from .paths import current_run_path, dashboard_dir, result_path, run_meta_path, runs_dir
from .text_utils import iso_now, read_json, read_text, round_name, write_json, write_text

ROUND_PACKAGE_FILES = [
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
    "project_tree.txt",
    "selected_files.md",
    "git_status.txt",
    "collect_result.json",
    "apply_result.log",
    "changed_files.txt",
]

PREVIEW_FILES = {
    "Latest Ask Preview": "01_ask_chatgpt.md",
    "Latest Patch Preview": "04_response_patch.diff",
    "Latest Test Log Preview": "08_test_after.log",
    "Latest Round Report Preview": "09_round_report.md",
}


def _escape(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _preview(path: Path, max_lines: int = 300, max_chars: int = 20000) -> str:
    if not path.exists():
        return f"[missing] {path.name}"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"[read failed] {exc}"
    lines = text.splitlines()
    truncated = False
    if len(lines) > max_lines:
        text = "\n".join(lines[:max_lines])
        truncated = True
    if len(text) > max_chars:
        text = text[:max_chars]
        truncated = True
    if truncated:
        text += "\n\n[preview truncated]"
    return text


def _round_number(round_path: Path) -> int:
    try:
        return int(round_path.name.split("_")[-1])
    except ValueError:
        return 0


def _current_run_id(root: Path, run_id: str | None) -> str:
    if run_id:
        return run_id
    current = read_text(current_run_path(root)).strip()
    if not current:
        raise RuntimeError('No current run. Run: python see.py start "task description"')
    return current


def _render_copy_button(target_id: str) -> str:
    return f'<button class="copy" type="button" onclick="copyPre(\'{target_id}\')">Copy</button>'


def _render_preview(section_id: str, title: str, content: str) -> str:
    escaped = _escape(content)
    return f"""
    <section class="panel" id="{section_id}">
      <div class="panel-title"><h2>{_escape(title)}</h2>{_render_copy_button(section_id + '-pre')}</div>
      <pre id="{section_id}-pre">{escaped}</pre>
    </section>
    """


def _render_html(
    root: Path,
    run_id: str,
    run_path: Path,
    meta: dict[str, Any],
    rounds: list[dict[str, Any]],
    previews: dict[str, str],
    final_report: str,
) -> str:
    config = load_config(root)
    nav_items = "\n".join(
        f'<a href="#round-{item["round_number"]:03d}">Round {item["round_number"]:03d}</a>' for item in rounds
    )
    timeline_rows = "\n".join(
        f"""
        <tr>
          <td>Round {item["round_number"]:03d}</td>
          <td><span class="badge">{_escape(item["result"].get("status"))}</span></td>
          <td>{_escape(item["result"].get("patch_saved"))}</td>
          <td>{_escape(item["result"].get("patch_applied"))}</td>
          <td>{_escape(item["result"].get("tests_passed"))}</td>
          <td>{_escape(item["result"].get("next_action"))}</td>
        </tr>
        """
        for item in rounds
    )
    package_sections = []
    for item in rounds:
        rows = "\n".join(
            f'<tr><td>{_escape(name)}</td><td class="{ "exists" if exists else "missing" }">'
            f'{"exists" if exists else "missing"}</td></tr>'
            for name, exists in item["files"].items()
        )
        package_sections.append(
            f"""
            <section class="panel" id="round-{item["round_number"]:03d}">
              <h2>Round {item["round_number"]:03d} Package Files</h2>
              <table><thead><tr><th>File</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table>
            </section>
            """
        )
    preview_sections = []
    for index, (title, content) in enumerate(previews.items(), start=1):
        preview_sections.append(_render_preview(f"preview-{index}", title, content))
    if final_report:
        preview_sections.append(_render_preview("final-report", "Final Report", final_report))
    else:
        preview_sections.append(_render_preview("final-report", "Final Report", "[missing] final_report.md"))
    generated_payload = {
        "run_id": run_id,
        "project_root": str(root),
        "generated_at": iso_now(),
    }
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SEE Dashboard - {_escape(run_id)}</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #101214;
      --side: #161a1f;
      --panel: #1d232b;
      --line: #303945;
      --text: #e7edf3;
      --muted: #9ca8b5;
      --accent: #5cc8ff;
      --ok: #76d391;
      --bad: #ff7a7a;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: var(--bg); color: var(--text); font-family: Segoe UI, Arial, sans-serif; }}
    .layout {{ display: grid; grid-template-columns: 280px 1fr; min-height: 100vh; }}
    aside {{ background: var(--side); border-right: 1px solid var(--line); padding: 20px; position: sticky; top: 0; height: 100vh; overflow: auto; }}
    main {{ padding: 24px; overflow: auto; }}
    h1, h2 {{ margin: 0 0 14px; }}
    h1 {{ font-size: 24px; }}
    h2 {{ font-size: 18px; }}
    a {{ color: var(--accent); display: block; margin: 8px 0; text-decoration: none; }}
    .panel {{ background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; margin-bottom: 18px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }}
    .kv {{ border: 1px solid var(--line); border-radius: 6px; padding: 10px; }}
    .label {{ color: var(--muted); font-size: 12px; margin-bottom: 6px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px; text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 600; }}
    pre {{ margin: 0; padding: 12px; background: #0b0d10; border: 1px solid var(--line); border-radius: 6px; overflow: auto; max-height: 520px; white-space: pre-wrap; }}
    .badge {{ border: 1px solid var(--line); border-radius: 999px; padding: 2px 8px; }}
    .exists {{ color: var(--ok); }}
    .missing {{ color: var(--bad); }}
    .panel-title {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; }}
    button.copy {{ background: #243241; color: var(--text); border: 1px solid var(--line); border-radius: 6px; padding: 6px 10px; cursor: pointer; }}
    .muted {{ color: var(--muted); font-size: 13px; }}
  </style>
</head>
<body>
  <div class="layout">
    <aside>
      <h1>SEE Dashboard</h1>
      <p class="muted">{_escape(run_id)}</p>
      <a href="#summary">Project Summary</a>
      <a href="#timeline">Run Timeline</a>
      <a href="#packages">Round Package Files</a>
      <a href="#preview-1">Latest Ask</a>
      <a href="#preview-2">Latest Patch</a>
      <a href="#preview-3">Latest Test Log</a>
      <a href="#preview-4">Latest Round Report</a>
      <a href="#final-report">Final Report</a>
      <h2>Rounds</h2>
      {nav_items}
    </aside>
    <main>
      <section class="panel" id="summary">
        <h2>Project Summary</h2>
        <div class="grid">
          <div class="kv"><div class="label">Project Name</div>{_escape(config.get("project_name", "Unnamed Project"))}</div>
          <div class="kv"><div class="label">Project Root</div>{_escape(root)}</div>
          <div class="kv"><div class="label">Current Run ID</div>{_escape(run_id)}</div>
          <div class="kv"><div class="label">Current Task</div>{_escape(meta.get("task"))}</div>
          <div class="kv"><div class="label">Run Status</div>{_escape(meta.get("status"))}</div>
          <div class="kv"><div class="label">Current Round</div>{_escape(meta.get("current_round"))}</div>
          <div class="kv"><div class="label">Max Rounds</div>{_escape(meta.get("max_rounds"))}</div>
        </div>
      </section>
      <section class="panel" id="timeline">
        <h2>Run Timeline</h2>
        <table>
          <thead><tr><th>Round</th><th>Status</th><th>Patch Saved</th><th>Patch Applied</th><th>Tests</th><th>Next Action</th></tr></thead>
          <tbody>{timeline_rows}</tbody>
        </table>
      </section>
      <div id="packages">
        {''.join(package_sections)}
      </div>
      {''.join(preview_sections)}
    </main>
  </div>
  <script>
    window.SEE_DASHBOARD = {json.dumps(generated_payload, ensure_ascii=False)};
    async function copyPre(id) {{
      const el = document.getElementById(id);
      if (!el) return;
      try {{
        await navigator.clipboard.writeText(el.innerText);
      }} catch (err) {{
        alert('Copy failed. Please select and copy manually.');
      }}
    }}
  </script>
</body>
</html>
"""


def build_dashboard(root: Path, run_id: str | None = None, open_browser: bool = False) -> Path:
    selected_run_id = _current_run_id(root, run_id)
    run_path = runs_dir(root) / selected_run_id
    if not run_path.exists():
        raise RuntimeError(f"Run not found: {selected_run_id}")
    meta = read_json(run_meta_path(run_path))
    current_round = int(meta.get("current_round", 1))
    round_paths = sorted((path for path in run_path.glob("round_*") if path.is_dir()), key=_round_number)
    rounds: list[dict[str, Any]] = []
    for round_path in round_paths:
        result = read_json(result_path(round_path))
        if not result:
            result = {"status": "missing", "next_action": "inspect round package"}
        rounds.append(
            {
                "round_number": _round_number(round_path),
                "result": result,
                "files": {name: (round_path / name).exists() for name in ROUND_PACKAGE_FILES},
            }
        )
    current_round_path = run_path / round_name(current_round)
    previews = {
        title: _preview(current_round_path / filename)
        for title, filename in PREVIEW_FILES.items()
    }
    final_report = _preview(run_path / "final_report.md") if (run_path / "final_report.md").exists() else ""
    out_dir = dashboard_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "index.html"
    write_text(html_path, _render_html(root, selected_run_id, run_path, meta, rounds, previews, final_report))
    result = {
        "status": "generated",
        "dashboard_path": ".see/dashboard/index.html",
        "run_id": selected_run_id,
        "rounds_count": len(rounds),
        "current_round": current_round,
        "generated_at": iso_now(),
    }
    write_json(out_dir / "dashboard_result.json", result)
    if open_browser:
        webbrowser.open(html_path.resolve().as_uri())
    return html_path
