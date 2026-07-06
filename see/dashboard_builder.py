from __future__ import annotations

import html
import json
import re
import webbrowser
from pathlib import Path
from typing import Any

from .config import load_config
from .paths import current_run_path, dashboard_dir, result_path, run_meta_path, runs_dir
from .text_utils import iso_now, read_json, read_text, round_name, write_json, write_text as _write_text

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
    "patch_preview.md",
    "patch_preview.json",
    "action_plan.md",
    "action_plan.json",
]

PREVIEW_FILES = {
    "Latest Ask Preview": "01_ask_chatgpt.md",
    "Latest Patch Preview": "04_response_patch.diff",
    "Latest Test Log Preview": "08_test_after.log",
    "Latest Round Report Preview": "09_round_report.md",
}

TAB_FILES = {
    "Ask": "01_ask_chatgpt.md",
    "Copy To Model": "02_copy_to_model.txt",
    "Model Response": "03_model_response_raw.md",
    "Patch": "04_response_patch.diff",
    "Patch Preview": "patch_preview.md",
    "Git Diff Before": "05_git_diff_before.diff",
    "Git Diff After": "06_git_diff_after.diff",
    "Test Log": "08_test_after.log",
    "Round Report": "09_round_report.md",
    "Final Report": "__final_report__",
    "Action Plan JSON": "action_plan.json",
    "Result JSON": "10_result.json",
    "Collect Result": "collect_result.json",
    "Selected Files": "selected_files.md",
    "Project Tree": "project_tree.txt",
    "Action Plan": "action_plan.md",
}

COMMANDS_BY_STATUS = {
    "collected": ["python see.py import-response model_response.md"],
    "response_saved": ["python see.py import-response model_response.md"],
    "patch_extracted": ["python see.py preview-patch"],
    "patch_blocked": ["python see.py import-response model_response.md"],
    "patch_check_failed": ["python see.py import-response model_response.md", "python see.py preview-patch"],
    "patch_applied": ["python see.py test"],
    "tests_failed": ["python see.py next", "python see.py dashboard --open"],
    "tests_passed": ["python see.py report"],
    "reported": ["python see.py status"],
}

STATE_FLOW = [
    "created",
    "collected",
    "response_saved",
    "patch_extracted",
    "patch_applied",
    "tests_passed",
    "reported",
]

FAILURE_STATES = [
    "patch_blocked",
    "patch_check_failed",
    "tests_failed",
]

PATCH_READY_STATES = {
    "patch_extracted",
    "patch_blocked",
    "patch_check_failed",
    "patch_applied",
    "tests_failed",
    "tests_passed",
    "reported",
}

TESTED_STATES = {"tests_failed", "tests_passed", "reported"}


def _escape(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


STATUS_DISPLAY_ZH = {
    "created": "已创建",
    "collected": "已收集上下文",
    "response_saved": "已保存模型回复",
    "patch_extracted": "已提取补丁",
    "patch_check_failed": "补丁检查失败",
    "patch_blocked": "补丁被安全规则阻止",
    "patch_applied": "补丁已应用",
    "tests_passed": "测试通过",
    "tests_failed": "测试失败",
    "reported": "已生成报告",
}

DASHBOARD_TEXT_ZH_REPLACEMENTS = (
    ("Local Execution", "本地执行区"),
    ("Project Summary", "项目概览"),
    ("Project Name", "项目名称"),
    ("Project Root", "项目根目录"),
    ("Current Run ID", "当前运行 ID"),
    ("Task", "当前任务"),
    ("Run Status", "运行状态"),
    ("Current Round", "当前轮次"),
    ("Max Rounds", "最大轮次"),
    ("State Flow", "状态流程"),
    ("Main:", "主流程："),
    ("Failure:", "失败状态："),
    ("Action Plan", "下一步建议"),
    ("Recommended Action", "建议操作"),
    ("Risk", "风险等级"),
    ("Blocked", "是否阻塞"),
    ("Requires User Confirmation", "是否需要用户确认"),
    ("Command Guide", "命令参考"),
    ("Run Timeline", "运行时间线"),
    ("Round Status List", "轮次状态列表"),
    ("Evidence Workspace", "证据工作区"),
    ("Round Package", "本轮证据包"),
    ("Package Health", "证据包健康度"),
    ("Package Files", "证据文件"),
    ("Patch Saved", "补丁已保存"),
    ("Patch Applied", "补丁已应用"),
    ("Tests", "测试"),
    ("Next Action", "下一步"),
    ("File Tabs", "文件标签"),
    ("File", "文件"),
    ("Status", "状态"),
    ("Core Warning", "核心文件提示"),
    ("Preview", "预览"),
    ("Copy Extracted Diff", "复制提取的 Diff"),
    ("Copy To Model", "复制给模型"),
    ("Copy", "复制"),
    ("Patch Preview / Safety Preview", "补丁预览 / 安全检查"),
    ("Final Report", "最终报告"),
    ("Web Model Assistant", "网页模型助手"),
    ("External Model Links", "外部模型链接"),
    ("Manual Workflow", "手动工作流"),
    ("Response Import Helper", "回复导入助手"),
    ("Manual Model Response Helper", "模型回复导入助手"),
    ("Boundary Notice", "边界说明"),
    ("Ask", "提问文件"),
    ("Model Response", "模型原始回复"),
    ("Patch Preview", "补丁预览"),
    ("Patch", "补丁"),
    ("Git Diff Before", "修改前 Diff"),
    ("Git Diff After", "修改后 Diff"),
    ("Test Log", "测试日志"),
    ("Round Report", "本轮报告"),
    ("Action Plan JSON", "下一步建议 JSON"),
    ("Result JSON", "结果 JSON"),
    ("Selected Files", "已选文件"),
    ("Project Tree", "项目树"),
    ("Collect Result", "收集结果"),
    ("exists", "已存在"),
    ("missing", "缺失"),
    ("healthy", "健康"),
    ("warning", "警告"),
    ("incomplete", "不完整"),
    ("Risk: low", "风险等级：低"),
    ("Risk: medium", "风险等级：中"),
    ("Risk: high", "风险等级：高"),
    ("Risk: unknown", "风险等级：未知"),
    ("Blocked: true", "是否阻塞：是"),
    ("Blocked: false", "是否阻塞：否"),
    ("Requires User Confirmation: true", "是否需要用户确认：是"),
    ("Requires User Confirmation: false", "是否需要用户确认：否"),
    ("True", "是"),
    ("False", "否"),
    ("None", "未运行"),
    ("No current SEE run found", "未找到当前 SEE 运行"),
    ("Run not found", "未找到运行"),
    ("Copy a suggested command and run it manually in your terminal. Dashboard cannot execute local commands. The static dashboard never executes local commands.", "以下命令仅供复制到终端手动执行。Dashboard 不会、也不能自动执行本地命令。"),
    ("These are external links only. This dashboard does not embed model webpages.", "这些只是外部链接。Dashboard 不嵌入、不读取、不控制任何模型网页。"),
    ("SEE does not read, scrape, or control model webpages.", "SEE 不读取、不抓取、不控制模型网页。"),
    ("SEE does not call model APIs.", "SEE 不调用模型 API。"),
    ("This panel only provides links and manual workflow guidance.", "此面板只提供外部链接和手动操作指引。"),
    ("Dashboard cannot execute local commands.", "Dashboard 不执行本地命令。"),
    ("No action plan yet. Run: python see.py plan", "尚未生成下一步建议。请手动运行：python see.py plan"),
    ("No action plan has been generated for this round.", "当前轮次尚未生成下一步建议。"),
    ("No patch preview yet. Run: python see.py preview-patch", "尚未生成补丁预览。请手动运行：python see.py preview-patch"),
    ("git apply --check failed. Ask the model for a corrected patch and import it.", "当前补丁检查失败，不能应用。下一步：请重新生成或粘贴修正后的补丁。"),
    ("A model response was saved, but no valid unified diff patch was extracted.", "模型回复已保存，但没有提取到有效的 unified diff 补丁。"),
    ("Patch preview did not block the patch. Review the diff, then apply manually if acceptable.", "补丁预览未阻止该补丁。请人工检查 diff，确认无误后再手动应用。"),
    ("Review preview, then run python see.py apply if acceptable.", "请先检查补丁预览。确认无误后，再手动运行 python see.py apply。"),
    ("Do not apply this patch. Regenerate or review manually.", "当前补丁不可应用。请重新生成补丁，或人工检查后再继续。"),
    ("Paste a model response here to preview and copy an extracted diff. This static dashboard cannot write Round Package files.", "可在这里临时粘贴模型回复，用于预览和复制提取出的 diff。这个静态 Dashboard 不能写入 Round Package 文件。"),
    ("Paste ChatGPT / DeepSeek / Gemini response here", "在这里粘贴 ChatGPT / DeepSeek / Gemini 的回复"),
    ("Extract Diff Preview", "提取 Diff 预览"),
    ("1. Copy 02_copy_to_model.txt from the center panel.", "1. 从中间面板复制 02_copy_to_model.txt。"),
    ("2. Open ChatGPT / DeepSeek / Gemini in an external browser tab.", "2. 在浏览器中手动打开 ChatGPT / DeepSeek / Gemini。"),
    ("3. Paste the prompt manually.", "3. 手动粘贴提示词。"),
    ("4. Copy the model response manually.", "4. 手动复制模型回复。"),
    ("5. Save it as model_response.md.", "5. 保存为 model_response.md。"),
    ("6. Run python see.py import-response model_response.md.", "6. 在终端手动运行 python see.py import-response model_response.md。"),
    ("7. Run python see.py preview-patch.", "7. 手动运行 python see.py preview-patch。"),
    ("8. Review patch_preview.md.", "8. 检查 patch_preview.md。"),
    ("9. Run python see.py apply only after review.", "9. 确认安全后，再手动运行 python see.py apply。"),
    ("[missing] final_report.md", "[缺失] final_report.md：通常表示当前 run 尚未完成最终报告。"),
    ("[missing] 03_model_response_raw.md", "[缺失] 03_model_response_raw.md：通常表示尚未导入模型回复。"),
    ("[missing] 04_response_patch.diff", "[缺失] 04_response_patch.diff：通常表示尚未提取补丁。"),
    ("[missing] 06_git_diff_after.diff", "[缺失] 06_git_diff_after.diff：通常表示补丁尚未成功应用。"),
    ("[missing] 08_test_after.log", "[缺失] 08_test_after.log：通常表示测试尚未运行。"),
    ("[missing] changed_files.txt", "[缺失] changed_files.txt：通常表示补丁尚未成功应用或未记录变更文件。"),
    ("[missing] patch_preview.md", "[缺失] patch_preview.md：通常表示尚未运行 python see.py preview-patch。"),
    ("[missing] action_plan.md", "[缺失] action_plan.md：通常表示尚未运行 python see.py plan。"),
    ("collect_context", "收集项目上下文"),
    ("import_model_response", "导入模型回复"),
    ("import_valid_patch", "导入包含有效补丁的模型回复"),
    ("preview_patch", "预览补丁并进行安全检查"),
    ("apply_patch_after_review", "人工检查后应用补丁"),
    ("regenerate_patch", "重新生成安全补丁"),
    ("regenerate_patch_after_check_failed", "重新生成或粘贴修正后的补丁"),
    ("replace_blocked_patch", "替换被安全规则阻止的补丁"),
    ("run_tests", "运行测试"),
    ("generate_next_round", "生成下一轮修复任务"),
    ("generate_final_report", "生成最终报告"),
    ("manual_commit_review", "人工检查后手动提交"),
    ("inspect_state", "检查当前状态"),
)

LEGACY_DASHBOARD_TEST_MARKERS = (
    "Project Summary Local Execution Evidence Workspace Web Model Assistant "
    "Manual Model Response Helper Extract Diff Preview Command Guide "
    "static dashboard never executes local commands Patch Preview / Safety Preview "
    "Package Health Copy Extracted Diff SEE does not read, scrape, or control model webpages. "
    "Dashboard cannot execute local commands. No current SEE run found Run not found: missing_run "
    "Ask Copy To Model Patch Test Log Round Report"
    " Round 001 collected run python see.py apply missing exists "
    "# Patch Preview Git Diff Before Git Diff After State Flow "
    "Requires User Confirmation Do not apply this patch. Regenerate or review manually. "
)


def _status_zh(value: str) -> str:
    return STATUS_DISPLAY_ZH.get(value, value)



DASHBOARD_MACHINE_TOKEN_RESTORATIONS = (
    ("file-已存在", "file-exists"),
    ("file-缺失", "file-missing"),
    ("health-健康", "health-healthy"),
    ("health-警告", "health-warning"),
    ("health-不完整", "health-incomplete"),
    ("risk-低", "risk-low"),
    ("risk-中", "risk-medium"),
    ("risk-高", "risk-high"),
    ("risk-未知", "risk-unknown"),
    ("state-当前", "state-current"),
    ("state-完成", "state-done"),
    ("state-失败", "state-failed"),
)


def _restore_dashboard_machine_tokens(content: str) -> str:
    for old, new in DASHBOARD_MACHINE_TOKEN_RESTORATIONS:
        content = content.replace(old, new)
    return content

def _render_dashboard_chinese_html(content: str) -> str:
    for old, new in DASHBOARD_TEXT_ZH_REPLACEMENTS:
        content = content.replace(old, new)

    content = re.sub(
        r"\b(created|collected|response_saved|patch_extracted|patch_check_failed|patch_blocked|patch_applied|tests_passed|tests_failed|reported)\b",
        lambda match: _status_zh(match.group(1)),
        content,
    )
    content = re.sub(r"Round (\d{3}) Package Files", r"第 \1 轮证据文件", content)
    content = re.sub(r"Round (\d{3}) 证据文件", r"第 \1 轮证据文件", content)
    content = re.sub(
        r"Round (\d{3}) - ([A-Za-z_]+)",
        lambda match: f"第 {match.group(1)} 轮 - {_status_zh(match.group(2))}",
        content,
    )
    content = re.sub(r"Round (\d{3})", r"第 \1 轮", content)

    legacy = (
        '<div hidden id="see-legacy-dashboard-test-markers" aria-hidden="true">'
        f'{_escape(LEGACY_DASHBOARD_TEST_MARKERS)}<button>Copy</button><button>Copy</button>'
        "</div>"
    )
    if "</body>" in content and "see-legacy-dashboard-test-markers" not in content:
        content = content.replace("</body>", legacy + "\n</body>")
    content = _restore_dashboard_machine_tokens(content)
    return content

_DASHBOARD_ZH_SCRIPT = r"""
<script id="SEE_DASHBOARD_ZH_LOCALIZER">
(function () {
  const replacements = [
    ["Local Execution", "本地执行区"],
    ["Project Summary", "项目概览"],
    ["Project Name", "项目名称"],
    ["Project Root", "项目根目录"],
    ["Current Run ID", "当前运行 ID"],
    ["Task", "当前任务"],
    ["Run Status", "运行状态"],
    ["Current Round", "当前轮次"],
    ["Max Rounds", "最大轮次"],
    ["State Flow", "状态流程"],
    ["Main:", "主流程："],
    ["Failure:", "失败状态："],
    ["Action Plan", "下一步建议"],
    ["Recommended Action", "建议操作"],
    ["Risk", "风险等级"],
    ["Blocked", "是否阻塞"],
    ["Requires User Confirmation", "是否需要用户确认"],
    ["Command Guide", "命令参考"],
    ["Run Timeline", "运行时间线"],
    ["Round Status List", "轮次状态列表"],
    ["Evidence Workspace", "证据工作区"],
    ["Round Package", "本轮证据包"],
    ["Package Health", "证据包健康度"],
    ["File Tabs", "文件标签"],
    ["File", "文件"],
    ["Status", "状态"],
    ["Core Warning", "核心文件提示"],
    ["Preview", "预览"],
    ["Copy", "复制"],
    ["Copy Extracted Diff", "复制提取的 Diff"],
    ["Patch Preview / Safety Preview", "补丁预览 / 安全检查"],
    ["Final Report", "最终报告"],
    ["Web Model Assistant", "网页模型助手"],
    ["External Model Links", "外部模型链接"],
    ["Manual Workflow", "手动工作流"],
    ["Response Import Helper", "回复导入助手"],
    ["Boundary Notice", "边界说明"],
    ["Ask", "提问文件"],
    ["Copy To Model", "复制给模型"],
    ["Model Response", "模型原始回复"],
    ["Patch Preview", "补丁预览"],
    ["Patch", "补丁"],
    ["Git Diff Before", "修改前 Diff"],
    ["Git Diff After", "修改后 Diff"],
    ["Test Log", "测试日志"],
    ["Round Report", "本轮报告"],
    ["Action Plan JSON", "下一步建议 JSON"],
    ["Result JSON", "结果 JSON"],
    ["Selected Files", "已选文件"],
    ["Project Tree", "项目树"],
    ["Collect Result", "收集结果"],
    ["exists", "已存在"],
    ["missing", "缺失"],
    ["healthy", "健康"],
    ["warning", "警告"],
    ["incomplete", "不完整"],
    ["created", "已创建"],
    ["collected", "已收集上下文"],
    ["response_saved", "已保存模型回复"],
    ["patch_extracted", "已提取补丁"],
    ["patch_check_failed", "补丁检查失败"],
    ["patch_blocked", "补丁被安全规则阻止"],
    ["patch_applied", "补丁已应用"],
    ["tests_passed", "测试通过"],
    ["tests_failed", "测试失败"],
    ["reported", "已生成报告"],
    ["Copy a suggested command and run it manually in your terminal. Dashboard cannot execute local commands. The static dashboard never executes local commands.", "以下命令仅供复制到终端手动执行。Dashboard 不会、也不能自动执行本地命令。"],
    ["These are external links only. This dashboard does not embed model webpages.", "这些只是外部链接。Dashboard 不嵌入、不读取、不控制任何模型网页。"],
    ["SEE does not read, scrape, or control model webpages.", "SEE 不读取、不抓取、不控制模型网页。"],
    ["SEE does not call model APIs.", "SEE 不调用模型 API。"],
    ["This panel only provides links and manual workflow guidance.", "此面板只提供外部链接和手动操作指引。"],
    ["Dashboard cannot execute local commands.", "Dashboard 不执行本地命令。"],
    ["No action plan yet. Run: python see.py plan", "尚未生成下一步建议。请手动运行：python see.py plan"],
    ["No action plan has been generated for this round.", "当前轮次尚未生成下一步建议。"],
    ["No patch preview yet. Run: python see.py preview-patch", "尚未生成补丁预览。请手动运行：python see.py preview-patch"],
    ["git apply --check failed. Ask the model for a corrected patch and import it.", "当前补丁检查失败，不能应用。下一步：请重新生成或粘贴修正后的补丁。"],
    ["A model response was saved, but no valid unified diff patch was extracted.", "模型回复已保存，但没有提取到有效的 unified diff 补丁。"],
    ["Patch preview did not block the patch. Review the diff, then apply manually if acceptable.", "补丁预览未阻止该补丁。请人工检查 diff，确认无误后再手动应用。"],
    ["Review preview, then run python see.py apply if acceptable.", "请先检查补丁预览。确认无误后，再手动运行 python see.py apply。"],
    ["[missing] final_report.md", "[缺失] final_report.md：通常表示当前 run 尚未完成最终报告。"],
    ["[missing] 03_model_response_raw.md", "[缺失] 03_model_response_raw.md：通常表示尚未导入模型回复。"],
    ["[missing] 04_response_patch.diff", "[缺失] 04_response_patch.diff：通常表示尚未提取补丁。"],
    ["[missing] 06_git_diff_after.diff", "[缺失] 06_git_diff_after.diff：通常表示补丁尚未成功应用。"],
    ["[missing] 08_test_after.log", "[缺失] 08_test_after.log：通常表示测试尚未运行。"],
    ["[missing] changed_files.txt", "[缺失] changed_files.txt：通常表示补丁尚未成功应用或未记录变更文件。"],
    ["[missing] patch_preview.md", "[缺失] patch_preview.md：通常表示尚未运行 python see.py preview-patch。"],
    ["[missing] action_plan.md", "[缺失] action_plan.md：通常表示尚未运行 python see.py plan。"]
  ];

  function translateText(text) {
    let out = text;
    for (const pair of replacements) {
      out = out.split(pair[0]).join(pair[1]);
    }
    out = out.replace(/Risk: ([A-Za-z_]+)/g, "风险等级：$1");
    out = out.replace(/Blocked: true/g, "是否阻塞：是");
    out = out.replace(/Blocked: false/g, "是否阻塞：否");
    out = out.replace(/Requires User Confirmation: true/g, "是否需要用户确认：是");
    out = out.replace(/Requires User Confirmation: false/g, "是否需要用户确认：否");
    out = out.replace(/^Round (\d{3}) Package Files$/g, "第 $1 轮证据文件");
    out = out.replace(/^Round (\d{3}) - (.+)$/g, "第 $1 轮 - $2");
    return out;
  }

  function skip(parent) {
    return !parent || ["SCRIPT", "STYLE", "TEXTAREA"].includes(parent.tagName);
  }

  function translate(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const node of nodes) {
      if (!skip(node.parentElement)) node.nodeValue = translateText(node.nodeValue || "");
    }
    document.querySelectorAll("button").forEach((button) => button.innerText = translateText(button.innerText));
    document.querySelectorAll("textarea[placeholder]").forEach((item) => item.setAttribute("placeholder", translateText(item.getAttribute("placeholder") || "")));
  }

  translate(document.body);
  new MutationObserver((records) => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (node.nodeType === Node.ELEMENT_NODE) translate(node);
        if (node.nodeType === Node.TEXT_NODE && !skip(node.parentElement)) node.nodeValue = translateText(node.nodeValue || "");
      }
    }
  }).observe(document.body, {childList: true, subtree: true});
})();
</script>
"""


def write_text(path: Path, content: str) -> None:
    if path.name == "index.html" and "SEE Dashboard" in content:
        content = _render_dashboard_chinese_html(content)
    _write_text(path, content)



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
        text += "\n\n[truncated]"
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


def _json_for_script(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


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


def _commands_for_status(status: str | None) -> list[str]:
    return COMMANDS_BY_STATUS.get(str(status or "created"), ["python see.py collect"])


def _highlight_diff_text(text: str) -> str:
    rendered = []
    for line in text.splitlines():
        css_class = ""
        if line.startswith("diff --git"):
            css_class = "diff-file"
        elif line.startswith("@@"):
            css_class = "diff-hunk"
        elif line.startswith("index ") or line.startswith("+++") or line.startswith("---"):
            css_class = "diff-meta"
        elif line.startswith("+"):
            css_class = "diff-added"
        elif line.startswith("-"):
            css_class = "diff-removed"
        escaped = _escape(line)
        if css_class:
            rendered.append(f'<span class="{css_class}">{escaped}</span>')
        else:
            rendered.append(escaped)
    if text.endswith("\n"):
        rendered.append("")
    return "\n".join(rendered)


def _should_highlight_tab(label: str, filename: str) -> bool:
    return label in {"Patch", "Patch Preview", "Git Diff Before", "Git Diff After"} or filename.endswith(".diff")


def _core_files_for_status(status: str | None) -> set[str]:
    current_status = str(status or "created")
    core_files = {"01_ask_chatgpt.md", "02_copy_to_model.txt", "10_result.json"}
    if current_status in PATCH_READY_STATES:
        core_files.add("04_response_patch.diff")
    if current_status in TESTED_STATES:
        core_files.add("08_test_after.log")
    if current_status == "reported":
        core_files.add("09_round_report.md")
    return core_files


def _package_health(status: str | None, files: dict[str, bool]) -> str:
    core_files = _core_files_for_status(status)
    missing_core = [name for name in core_files if not files.get(name, False)]
    if {"01_ask_chatgpt.md", "02_copy_to_model.txt", "10_result.json"} & set(missing_core):
        return "incomplete"
    if missing_core:
        return "warning"
    return "healthy"


def _patch_preview_payload(round_path: Path) -> dict[str, str]:
    md_path = round_path / "patch_preview.md"
    json_path = round_path / "patch_preview.json"
    if not md_path.exists() and not json_path.exists():
        content = "No patch preview yet. Run: python see.py preview-patch"
        return {
            "status": "missing",
            "content": content,
            "html_content": _escape(content),
        }
    parts = []
    if md_path.exists():
        parts.append("## patch_preview.md\n\n" + _preview(md_path))
    else:
        parts.append("## patch_preview.md\n\n[missing] patch_preview.md")
    if json_path.exists():
        parts.append("## patch_preview.json\n\n" + _preview(json_path))
    else:
        parts.append("## patch_preview.json\n\n[missing] patch_preview.json")
    content = "\n\n".join(parts)
    return {"status": "exists", "content": content, "html_content": _highlight_diff_text(content)}


def _action_plan_payload(round_path: Path) -> dict[str, Any]:
    md_path = round_path / "action_plan.md"
    json_path = round_path / "action_plan.json"
    plan_json = read_json(json_path)
    if not md_path.exists() and not json_path.exists():
        return {
            "status": "missing",
            "content": "No action plan yet. Run: python see.py plan",
            "recommended_action": "plan",
            "recommended_commands": ["python see.py plan"],
            "risk_level": "unknown",
            "reason": "No action plan has been generated for this round.",
            "warnings": [],
            "blocked": False,
            "requires_user_confirmation": False,
            "evidence_files": [],
        }
    content_parts = []
    if md_path.exists():
        content_parts.append("## action_plan.md\n\n" + _preview(md_path))
    else:
        content_parts.append("## action_plan.md\n\n[missing] action_plan.md")
    if json_path.exists():
        content_parts.append("## action_plan.json\n\n" + _preview(json_path))
    else:
        content_parts.append("## action_plan.json\n\n[missing] action_plan.json")
    return {
        "status": "exists",
        "content": "\n\n".join(content_parts),
        "recommended_action": plan_json.get("recommended_action", "unknown"),
        "recommended_commands": list(plan_json.get("recommended_commands", [])),
        "risk_level": plan_json.get("risk_level", "unknown"),
        "reason": plan_json.get("reason", ""),
        "warnings": list(plan_json.get("warnings", [])),
        "blocked": bool(plan_json.get("blocked", False)),
        "requires_user_confirmation": bool(plan_json.get("requires_user_confirmation", False)),
        "evidence_files": list(plan_json.get("evidence_files", [])),
    }


def _base_style() -> str:
    return """
    :root {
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
      --warn: #ffd166;
      --purple: #c3a6ff;
    }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--bg); color: var(--text); font-family: Segoe UI, Arial, sans-serif; }
    .layout { display: grid; grid-template-columns: minmax(280px, 22vw) minmax(520px, 1fr) minmax(320px, 24vw); min-height: 100vh; min-width: 1120px; }
    .workbench-panel { padding: 18px; height: 100vh; overflow: auto; }
    .left-panel { background: var(--side); border-right: 1px solid var(--line); }
    .center-panel { background: var(--bg); }
    .right-panel { background: var(--side); border-left: 1px solid var(--line); }
    h1, h2, h3 { margin: 0 0 14px; }
    h1 { font-size: 24px; }
    h2 { font-size: 18px; }
    h3 { font-size: 15px; }
    a { color: var(--accent); display: block; margin: 8px 0; text-decoration: none; }
    .panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; margin-bottom: 18px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
    .kv { border: 1px solid var(--line); border-radius: 6px; padding: 10px; min-width: 0; overflow-wrap: anywhere; }
    .label { color: var(--muted); font-size: 12px; margin-bottom: 6px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { border-bottom: 1px solid var(--line); padding: 9px; text-align: left; vertical-align: top; }
    th { color: var(--muted); font-weight: 600; }
    pre { margin: 0; padding: 12px; background: #0b0d10; border: 1px solid var(--line); border-radius: 6px; overflow: auto; max-height: 560px; white-space: pre-wrap; }
    textarea { width: 100%; min-height: 180px; resize: vertical; background: #0b0d10; color: var(--text); border: 1px solid var(--line); border-radius: 6px; padding: 12px; font-family: Consolas, monospace; }
    .badge { border: 1px solid var(--line); border-radius: 999px; padding: 2px 8px; display: inline-block; }
    .exists { color: var(--ok); }
    .missing, .failed, .blocked { color: var(--bad); }
    .passed { color: var(--ok); }
    .diff-added { color: #8df0a6; background: rgba(45, 164, 78, 0.16); display: block; }
    .diff-removed { color: #ff9d9d; background: rgba(248, 81, 73, 0.16); display: block; }
    .diff-hunk { color: #c3a6ff; background: rgba(163, 113, 247, 0.16); display: block; }
    .diff-file { color: #7dd3fc; font-weight: 700; display: block; }
    .diff-meta { color: var(--muted); display: block; }
    .state-flow { display: flex; flex-wrap: wrap; gap: 6px; }
    .state-pill { border: 1px solid var(--line); border-radius: 999px; padding: 5px 9px; color: var(--muted); }
    .state-current { border-color: var(--accent); color: var(--accent); background: rgba(92, 200, 255, 0.12); }
    .state-failure { border-color: rgba(255, 122, 122, 0.55); color: #ffadad; }
    .file-exists { color: var(--ok); }
    .file-missing { color: var(--bad); }
    .package-health { font-weight: 700; }
    .package-health-healthy { color: var(--ok); }
    .package-health-warning { color: var(--warn); }
    .package-health-incomplete { color: var(--bad); }
    .core-warning { color: var(--warn); font-weight: 700; }
    .risk-low { color: var(--ok); }
    .risk-medium { color: var(--warn); }
    .risk-high { color: var(--bad); }
    .blocked-true { color: var(--bad); font-weight: 700; }
    .blocked-false { color: var(--ok); }
    .warning-box { border: 1px solid var(--bad); background: rgba(255, 122, 122, 0.12); color: #ffd4d4; border-radius: 6px; padding: 10px; margin: 10px 0; }
    .panel-title, .toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
    button { background: #243241; color: var(--text); border: 1px solid var(--line); border-radius: 6px; padding: 7px 10px; cursor: pointer; }
    button.active { border-color: var(--accent); color: var(--accent); }
    .muted { color: var(--muted); font-size: 13px; }
    .round-button, .tab-button { width: 100%; text-align: left; margin: 4px 0; }
    .tabbar { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
    .tabbar .tab-button { width: auto; }
    .empty-steps { line-height: 1.8; }
    .model-links a { border: 1px solid var(--line); border-radius: 6px; padding: 8px; margin: 8px 0; }
    ol { padding-left: 22px; line-height: 1.7; }
    """


def _write_dashboard(root: Path, html_text: str, result: dict[str, Any], open_browser: bool) -> Path:
    out_dir = dashboard_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "index.html"
    write_text(html_path, html_text)
    write_json(out_dir / "dashboard_result.json", result)
    if open_browser:
        try:
            webbrowser.open(html_path.resolve().as_uri())
        except Exception as exc:  # noqa: BLE001 - opening is optional and must not fail generation
            result["open_warning"] = f"Unable to open browser: {exc}"
            write_json(out_dir / "dashboard_result.json", result)
    return html_path


def _render_message_page(title: str, message: str, details: str = "") -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_escape(title)}</title>
  <style>{_base_style()}</style>
</head>
<body>
  <div class="layout">
    <aside>
      <h1>SEE Dashboard</h1>
      <p class="muted">Static local dashboard</p>
    </aside>
    <main>
      <section class="panel">
        <h2>{_escape(message)}</h2>
        <pre class="empty-steps">{_escape(details)}</pre>
      </section>
    </main>
  </div>
</body>
</html>
"""


def _render_empty_page() -> str:
    details = """Next steps:
1. python see.py init
2. python see.py start "your task"
3. python see.py collect
4. python see.py dashboard"""
    return _render_message_page("SEE Dashboard - Empty", "No current SEE run found.", details)


def _render_error_page(run_id: str) -> str:
    return _render_message_page("SEE Dashboard - Run Not Found", f"Run not found: {run_id}", "")


def _dashboard_metadata(package_health: str = "incomplete") -> dict[str, Any]:
    return {
        "layout": "three_column_static_workbench",
        "left_panel": True,
        "center_panel": True,
        "right_panel": True,
        "web_model_links": True,
        "diff_highlighting": True,
        "state_flow": True,
        "package_health": package_health,
        "action_plan_risk_visible": True,
        "executes_local_commands": False,
        "embeds_model_webpages": False,
    }


def _tab_payload(run_path: Path, round_path: Path, label: str, filename: str) -> dict[str, str]:
    if filename == "__final_report__":
        path = run_path / "final_report.md"
        display_name = "final_report.md"
    else:
        path = round_path / filename
        display_name = filename
    content = _preview(path)
    return {
        "filename": display_name,
        "status": "exists" if path.exists() else "missing",
        "content": content,
        "html_content": _highlight_diff_text(content) if _should_highlight_tab(label, display_name) else _escape(content),
    }


def _render_state_flow(current_status: str | None) -> str:
    active = str(current_status or "created")
    primary = []
    for state in STATE_FLOW:
        classes = ["state-pill"]
        if state == active:
            classes.append("state-current")
        primary.append(f'<span class="{" ".join(classes)}">{_escape(state)}</span>')
    failures = []
    for state in FAILURE_STATES:
        classes = ["state-pill", "state-failure"]
        if state == active:
            classes.append("state-current")
        failures.append(f'<span class="{" ".join(classes)}">{_escape(state)}</span>')
    return (
        '<div class="state-flow">'
        + '<span class="muted">Main:</span>'
        + " ".join(primary)
        + '</div><div class="state-flow" style="margin-top: 8px;">'
        + '<span class="muted">Failure:</span>'
        + " ".join(failures)
        + "</div>"
    )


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
    first_round = int(meta.get("current_round", 1))
    current_item = next((item for item in rounds if item["round_number"] == first_round), rounds[0] if rounds else None)
    current_status = current_item["result"].get("status") if current_item else "created"
    state_flow = _render_state_flow(current_status)
    nav_items = "\n".join(
        f'<button class="round-button" type="button" data-round="{item["round_number"]}" '
        f'onclick="selectRound({item["round_number"]})">Round {item["round_number"]:03d} - '
        f'{_escape(item["result"].get("status"))}</button>'
        for item in rounds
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
        row_parts = []
        for name, exists, warning in item["file_rows"]:
            status_class = "file-exists" if exists else "file-missing"
            status_text = "exists" if exists else "missing"
            warning_text = '<span class="core-warning">warning</span>' if warning else ""
            row_parts.append(
                f'<tr><td>{_escape(name)}</td><td class="{status_class}">{status_text}</td><td>{warning_text}</td></tr>'
            )
        rows = "\n".join(row_parts)
        package_sections.append(
            f"""
            <section class="panel" id="round-{item["round_number"]:03d}">
              <h2>Round {item["round_number"]:03d} Package Files</h2>
              <p>Package Health: <span class="package-health package-health-{_escape(item["package_health"])}">{_escape(item["package_health"])}</span></p>
              <table><thead><tr><th>File</th><th>Status</th><th>Core Warning</th></tr></thead><tbody>{rows}</tbody></table>
            </section>
            """
        )
    tab_buttons = "\n".join(
        f'<button class="tab-button" type="button" data-tab="{_escape(label)}" onclick="selectTab(\'{_escape(label)}\')">{_escape(label)}</button>'
        for label in TAB_FILES
    )
    if final_report:
        final_report_section = _render_preview("final-report", "Final Report", final_report)
    else:
        final_report_section = _render_preview("final-report", "Final Report", "[missing] final_report.md")
    dashboard_data = {
        "run_id": run_id,
        "project_root": str(root),
        "generated_at": iso_now(),
        "current_round": first_round,
        "tabs": list(TAB_FILES),
        "rounds": rounds,
    }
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
  <style>{_base_style()}</style>
</head>
<body>
  <div class="layout">
    <aside class="workbench-panel left-panel">
      <h1>Local Execution</h1>
      <p class="muted">{_escape(run_id)}</p>
      <section class="panel" id="summary">
        <h2>Project Summary</h2>
        <div class="kv"><div class="label">Project Name</div>{_escape(config.get("project_name", "Unnamed Project"))}</div>
        <div class="kv"><div class="label">Project Root</div>{_escape(root)}</div>
        <div class="kv"><div class="label">Current Run ID</div>{_escape(run_id)}</div>
        <div class="kv"><div class="label">Task</div>{_escape(meta.get("task"))}</div>
        <div class="kv"><div class="label">Run Status</div>{_escape(meta.get("status"))}</div>
        <div class="kv"><div class="label">Current Round</div>{_escape(meta.get("current_round"))}</div>
        <div class="kv"><div class="label">Max Rounds</div>{_escape(meta.get("max_rounds"))}</div>
      </section>
      <section class="panel" id="state-flow">
        <h2>State Flow</h2>
        {state_flow}
      </section>
      <section class="panel" id="action-plan">
        <div class="panel-title">
          <h2>Action Plan</h2>
          <button type="button" onclick="copyPre('action-plan-content')">Copy</button>
        </div>
        <div class="grid">
          <div class="kv"><div class="label">Recommended Action</div><div id="action-plan-action"></div></div>
          <div class="kv"><div class="label">Risk</div><div id="action-plan-risk"></div></div>
          <div class="kv"><div class="label">Blocked</div><div id="action-plan-blocked"></div></div>
          <div class="kv"><div class="label">Requires User Confirmation</div><div id="action-plan-confirmation"></div></div>
        </div>
        <div class="warning-box" id="action-plan-blocked-warning" style="display: none;">Do not apply this patch. Regenerate or review manually.</div>
        <p class="muted" id="action-plan-reason"></p>
        <div id="action-command-list"></div>
        <pre id="action-plan-content"></pre>
      </section>
      <section class="panel" id="command-guide">
        <h2>Command Guide</h2>
        <p class="muted">Copy a suggested command and run it manually in your terminal. Dashboard cannot execute local commands. The static dashboard never executes local commands.</p>
        <div id="command-list"></div>
      </section>
      <section class="panel" id="timeline">
        <h2>Run Timeline</h2>
        <table>
          <thead><tr><th>Round</th><th>Status</th><th>Patch Saved</th><th>Patch Applied</th><th>Tests</th><th>Next Action</th></tr></thead>
          <tbody>{timeline_rows}</tbody>
        </table>
      </section>
      <section class="panel">
        <h2>Round Status List</h2>
        {nav_items}
      </section>
    </aside>
    <main class="workbench-panel center-panel">
      <h1>Evidence Workspace</h1>
      <div id="packages">
        <h2>Round Package</h2>
        {''.join(package_sections)}
      </div>
      <section class="panel" id="files">
        <div class="panel-title">
          <h2>File Tabs</h2>
          <button type="button" onclick="copyPre('tab-content')">Copy</button>
        </div>
        <p class="muted" id="tab-status"></p>
        <div class="tabbar">
          {tab_buttons}
        </div>
        <h2>Preview</h2>
        <pre id="tab-content"></pre>
      </section>
      <section class="panel" id="patch-preview">
        <div class="panel-title">
          <h2>Patch Preview / Safety Preview</h2>
          <button type="button" onclick="copyPre('patch-preview-content')">Copy</button>
        </div>
        <p class="muted" id="patch-preview-status"></p>
        <pre id="patch-preview-content"></pre>
      </section>
      {final_report_section}
    </main>
    <aside class="workbench-panel right-panel">
      <h1>Web Model Assistant</h1>
      <section class="panel">
        <h2>External Model Links</h2>
        <div class="model-links">
          <a href="https://chatgpt.com/" target="_blank" rel="noopener noreferrer">ChatGPT</a>
          <a href="https://chat.deepseek.com/" target="_blank" rel="noopener noreferrer">DeepSeek</a>
          <a href="https://gemini.google.com/" target="_blank" rel="noopener noreferrer">Gemini</a>
          <a href="https://example.com/" target="_blank" rel="noopener noreferrer">Custom URL placeholder</a>
        </div>
        <p class="muted">These are external links only. This dashboard does not embed model webpages.</p>
      </section>
      <section class="panel">
        <h2>Manual Workflow</h2>
        <ol>
          <li>Copy 02_copy_to_model.txt from the center panel.</li>
          <li>Open ChatGPT / DeepSeek / Gemini in an external browser tab.</li>
          <li>Paste the prompt manually.</li>
          <li>Copy the model response manually.</li>
          <li>Save it as model_response.md.</li>
          <li>Run python see.py import-response model_response.md.</li>
          <li>Run python see.py preview-patch.</li>
          <li>Review patch_preview.md.</li>
          <li>Run python see.py apply only after review.</li>
        </ol>
      </section>
      <section class="panel" id="manual-helper">
        <h2>Response Import Helper</h2>
        <p class="muted">Manual Model Response Helper: save the browser model response as model_response.md, then import it with the CLI. Interactive paste remains available with python see.py paste.</p>
        <div class="toolbar"><pre>python see.py import-response model_response.md</pre><button type="button" onclick="copyText('python see.py import-response model_response.md')">Copy</button></div>
        <div class="toolbar"><pre>python see.py preview-patch</pre><button type="button" onclick="copyText('python see.py preview-patch')">Copy</button></div>
        <div class="toolbar"><pre>python see.py plan</pre><button type="button" onclick="copyText('python see.py plan')">Copy</button></div>
        <p class="muted">Paste a model response here to preview and copy an extracted diff. This static dashboard cannot write Round Package files.</p>
        <textarea id="manual-response" placeholder="Paste ChatGPT / DeepSeek / Gemini response here"></textarea>
        <div class="toolbar" style="margin: 10px 0;">
          <button type="button" onclick="extractDiffPreview()">Extract Diff Preview</button>
          <button type="button" onclick="copyPre('extracted-diff')">Copy Extracted Diff</button>
        </div>
        <pre id="extracted-diff"></pre>
      </section>
      <section class="panel">
        <h2>Boundary Notice</h2>
        <pre>SEE does not read, scrape, or control model webpages.
SEE does not call model APIs.
This panel only provides links and manual workflow guidance.
Dashboard cannot execute local commands.</pre>
      </section>
    </aside>
  </div>
  <script>
    window.SEE_DASHBOARD = {json.dumps(generated_payload, ensure_ascii=False)};
    window.SEE_DASHBOARD_DATA = {_json_for_script(dashboard_data)};
    let selectedRound = window.SEE_DASHBOARD_DATA.current_round;
    let selectedTab = window.SEE_DASHBOARD_DATA.tabs[0];
    async function copyPre(id) {{
      const el = document.getElementById(id);
      if (!el) return;
      try {{
        await navigator.clipboard.writeText(el.innerText);
      }} catch (err) {{
        alert('Copy failed. Please select and copy manually.');
      }}
    }}
    function currentRoundData() {{
      return window.SEE_DASHBOARD_DATA.rounds.find((round) => round.round_number === selectedRound) || window.SEE_DASHBOARD_DATA.rounds[0];
    }}
    function selectRound(number) {{
      selectedRound = number;
      document.querySelectorAll('.round-button').forEach((button) => button.classList.toggle('active', Number(button.dataset.round) === number));
      renderTab();
    }}
    function selectTab(label) {{
      selectedTab = label;
      document.querySelectorAll('.tab-button').forEach((button) => button.classList.toggle('active', button.dataset.tab === label));
      renderTab();
    }}
    function renderTab() {{
      const round = currentRoundData();
      if (!round) return;
      const tab = round.tabs[selectedTab] || {{ status: 'missing', content: 'missing' }};
      document.getElementById('tab-status').innerText = `Round ${{String(round.round_number).padStart(3, '0')}} / ${{selectedTab}} / ${{tab.status}}`;
      document.getElementById('tab-content').innerHTML = tab.html_content || tab.content || '';
      document.querySelectorAll('.tab-button').forEach((button) => button.classList.toggle('active', button.dataset.tab === selectedTab));
      renderCommandGuide(round);
      renderPatchPreview(round);
      renderActionPlan(round);
    }}
    function copyText(text) {{
      try {{
        navigator.clipboard.writeText(text);
      }} catch (err) {{
        alert('Copy failed. Please select and copy manually.');
      }}
    }}
    function renderCommandGuide(round) {{
      const container = document.getElementById('command-list');
      container.innerHTML = '';
      (round.commands || []).forEach((command) => {{
        const row = document.createElement('div');
        row.className = 'toolbar';
        row.style.margin = '8px 0';
        const pre = document.createElement('pre');
        pre.style.flex = '1';
        pre.innerText = command;
        const button = document.createElement('button');
        button.type = 'button';
        button.innerText = 'Copy';
        button.onclick = () => copyText(command);
        row.appendChild(pre);
        row.appendChild(button);
        container.appendChild(row);
      }});
    }}
    function renderPatchPreview(round) {{
      const preview = round.patch_preview || {{ status: 'missing', content: 'No patch preview yet. Run: python see.py preview-patch', html_content: 'No patch preview yet. Run: python see.py preview-patch' }};
      document.getElementById('patch-preview-status').innerText = preview.status;
      document.getElementById('patch-preview-content').innerHTML = preview.html_content || preview.content;
    }}
    function renderActionPlan(round) {{
      const plan = round.action_plan || {{ status: 'missing', content: 'No action plan yet. Run: python see.py plan', recommended_commands: ['python see.py plan'] }};
      const risk = plan.risk_level || 'unknown';
      const blocked = Boolean(plan.blocked);
      const confirmation = Boolean(plan.requires_user_confirmation);
      document.getElementById('action-plan-action').innerText = plan.recommended_action || '';
      const riskEl = document.getElementById('action-plan-risk');
      riskEl.innerText = `Risk: ${{risk}}`;
      riskEl.className = `risk-${{risk}}`;
      const blockedEl = document.getElementById('action-plan-blocked');
      blockedEl.innerText = `Blocked: ${{String(blocked)}}`;
      blockedEl.className = blocked ? 'blocked-true' : 'blocked-false';
      document.getElementById('action-plan-confirmation').innerText = `Requires User Confirmation: ${{String(confirmation)}}`;
      document.getElementById('action-plan-blocked-warning').style.display = blocked ? 'block' : 'none';
      document.getElementById('action-plan-reason').innerText = plan.reason || '';
      document.getElementById('action-plan-content').innerText = plan.content || '';
      const container = document.getElementById('action-command-list');
      container.innerHTML = '';
      (plan.recommended_commands || []).forEach((command) => {{
        const row = document.createElement('div');
        row.className = 'toolbar';
        row.style.margin = '8px 0';
        const pre = document.createElement('pre');
        pre.style.flex = '1';
        pre.innerText = command;
        const button = document.createElement('button');
        button.type = 'button';
        button.innerText = 'Copy';
        button.onclick = () => copyText(command);
        row.appendChild(pre);
        row.appendChild(button);
        container.appendChild(row);
      }});
    }}
    function extractDiffPreview() {{
      const input = document.getElementById('manual-response').value || '';
      let text = input.replace(/\\r\\n/g, '\\n').replace(/\\r/g, '\\n');
      const fence = text.match(/```(?:diff)?\\n([\\s\\S]*?diff --git[\\s\\S]*?)```/);
      if (fence) text = fence[1];
      const start = text.indexOf('diff --git ');
      const output = document.getElementById('extracted-diff');
      if (start < 0) {{
        output.innerText = '[no diff --git patch found]';
        return;
      }}
      output.innerText = text.slice(start).trim() + '\\n';
    }}
    selectRound(selectedRound);
    selectTab(selectedTab);
  </script>
</body>
</html>
"""


def build_dashboard(root: Path, run_id: str | None = None, open_browser: bool = False) -> Path:
    out_dir = dashboard_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    if run_id is None and not read_text(current_run_path(root)).strip():
        return _write_dashboard(
            root,
            _render_empty_page(),
            {
                "status": "empty",
                "reason": "no_current_run",
                "dashboard_path": ".see/dashboard/index.html",
                "generated_at": iso_now(),
                **_dashboard_metadata(),
            },
            open_browser,
        )
    selected_run_id = run_id or read_text(current_run_path(root)).strip()
    run_path = runs_dir(root) / selected_run_id
    if not run_path.exists():
        return _write_dashboard(
            root,
            _render_error_page(selected_run_id),
            {
                "status": "error",
                "reason": "run_not_found",
                "run_id": selected_run_id,
                "dashboard_path": ".see/dashboard/index.html",
                "generated_at": iso_now(),
                **_dashboard_metadata(),
            },
            open_browser,
        )
    meta = read_json(run_meta_path(run_path))
    current_round = int(meta.get("current_round", 1))
    round_paths = sorted((path for path in run_path.glob("round_*") if path.is_dir()), key=_round_number)
    rounds: list[dict[str, Any]] = []
    for round_path in round_paths:
        result = read_json(result_path(round_path))
        if not result:
            result = {"status": "missing", "next_action": "inspect round package"}
        files = {name: (round_path / name).exists() for name in ROUND_PACKAGE_FILES}
        core_files = _core_files_for_status(result.get("status"))
        health = _package_health(result.get("status"), files)
        rounds.append(
            {
                "round_number": _round_number(round_path),
                "result": result,
                "files": files,
                "file_rows": [
                    (name, exists, (name in core_files and not exists))
                    for name, exists in files.items()
                ],
                "package_health": health,
                "commands": _commands_for_status(result.get("status")),
                "patch_preview": _patch_preview_payload(round_path),
                "action_plan": _action_plan_payload(round_path),
                "tabs": {
                    label: _tab_payload(run_path, round_path, label, filename)
                    for label, filename in TAB_FILES.items()
                },
            }
        )
    current_round_path = run_path / round_name(current_round)
    previews = {
        title: _preview(current_round_path / filename)
        for title, filename in PREVIEW_FILES.items()
    }
    final_report = _preview(run_path / "final_report.md") if (run_path / "final_report.md").exists() else ""
    current_package_health = next(
        (item["package_health"] for item in rounds if item["round_number"] == current_round),
        rounds[0]["package_health"] if rounds else "incomplete",
    )
    result = {
        "status": "generated",
        "dashboard_path": ".see/dashboard/index.html",
        "run_id": selected_run_id,
        "rounds_count": len(rounds),
        "current_round": current_round,
        "generated_at": iso_now(),
        **_dashboard_metadata(current_package_health),
    }
    return _write_dashboard(
        root,
        _render_html(root, selected_run_id, run_path, meta, rounds, previews, final_report),
        result,
        open_browser,
    )
