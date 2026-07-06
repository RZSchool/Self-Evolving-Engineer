from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

from .action_plan import generate_action_plan
from .command_runner import run_configured_tests
from .config import ensure_default_config, load_config
from .dashboard_builder import build_dashboard
from .git_manager import git_diff, git_status
from .patch_applier import apply_patch
from .patch_preview import preview_current_patch
from .patch_store import save_model_response
from .paths import config_path, current_run_path, runs_dir, see_dir, templates_dir
from .project_reader import build_project_tree, build_selected_files
from .prompt_builder import build_ask
from .report_builder import build_final_report, write_round_report
from .response_importer import import_response_file
from .run_state import (
    create_next_round,
    create_run,
    current_round_dir,
    current_run_dir,
    initial_round_result,
    load_result,
    load_run_meta,
    save_run_meta,
    update_result,
)
from .text_utils import iso_now, read_json, read_text, round_name, write_json, write_text

try:
    import typer  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - depends on runtime env
    typer = None

try:
    from rich.console import Console  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - depends on runtime env
    Console = None

console = Console() if Console else None
app = typer.Typer(help="SEE Workbench CLI") if typer else None


def _project_root() -> Path:
    return Path.cwd()


def _print(message: str) -> None:
    if console:
        console.print(message)
    else:
        print(message)


def snapshot_command() -> None:
    from .snapshot import write_snapshot

    root = _project_root()
    snapshot_json, snapshot_md = write_snapshot(root)
    _print(f"Snapshot generated: {snapshot_md}")
    _print(f"Snapshot JSON: {snapshot_json}")


def _configured_test_log(root: Path, config: dict) -> tuple[int, str]:
    passed, results = run_configured_tests(root, list(config.get("test_commands", [])))
    if not results:
        return 0, "No test commands configured.\n"
    exit_code = 0 if passed else next((result.exit_code for result in results if result.exit_code != 0), 1)
    return exit_code, "\n\n".join(result.as_log() for result in results) + "\n"


def init_project() -> None:
    root = _project_root()
    see_dir(root).mkdir(exist_ok=True)
    runs_dir(root).mkdir(exist_ok=True)
    templates_dir(root).mkdir(exist_ok=True)
    ensure_default_config(root)
    _print("SEE initialized.")
    _print('Next: python see.py start "task description"')


def start_run(task: str) -> None:
    root = _project_root()
    if not see_dir(root).exists():
        raise RuntimeError("SEE is not initialized. Run: python see.py init")
    config = load_config(root)
    run_path = create_run(root, task, int(config.get("max_rounds", 5)))
    write_round_report(run_path, run_path / "round_001")
    _print(f"Started run: {run_path.name}")
    _print("Next: python see.py collect")


def collect_context() -> None:
    root = _project_root()
    config = load_config(root)
    run_path = current_run_dir(root)
    meta = load_run_meta(run_path)
    round_path = current_round_dir(run_path)
    round_number = int(meta.get("current_round", 1))
    status = git_status(root)
    diff = git_diff(root)
    project_tree, tree_truncated = build_project_tree(root, config)
    selected_files, selected_paths, skipped_count = build_selected_files(root, config)
    test_exit, test_log = _configured_test_log(root, config)
    write_text(round_path / "git_status.txt", status.output)
    write_text(round_path / "05_git_diff_before.diff", diff.output)
    write_text(round_path / "project_tree.txt", project_tree)
    write_text(round_path / "selected_files.md", selected_files)
    write_text(round_path / "07_test_before.log", test_log)
    ask = build_ask(
        run_path=run_path,
        round_number=round_number,
        task=str(meta.get("task", "")),
        git_status=status.output,
        git_diff=diff.output,
        project_tree=project_tree,
        selected_files=selected_files,
        is_next_round=round_number > 1,
    )
    write_text(round_path / "01_ask_chatgpt.md", ask)
    write_text(round_path / "02_copy_to_model.txt", ask)
    copy_to_model_bytes = len(ask.encode("utf-8"))
    copy_to_model_lines = len(ask.splitlines())
    warning_threshold = int(config.get("copy_to_model_warning_bytes", 300 * 1024))
    copy_to_model_warning = copy_to_model_bytes > warning_threshold
    generated_files = [
        "01_ask_chatgpt.md",
        "02_copy_to_model.txt",
        "05_git_diff_before.diff",
        "07_test_before.log",
        "project_tree.txt",
        "selected_files.md",
        "git_status.txt",
        "collect_result.json",
    ]
    write_json(
        round_path / "collect_result.json",
        {
            "collected_files_count": len(selected_paths),
            "skipped_files_count": skipped_count,
            "degraded_git_mode": status.degraded or diff.degraded,
            "current_round": round_number,
            "generated_files": generated_files,
            "project_tree_truncated": tree_truncated,
            "test_before_exit_code": test_exit,
            "copy_to_model_bytes": copy_to_model_bytes,
            "copy_to_model_lines": copy_to_model_lines,
            "copy_to_model_warning_bytes": warning_threshold,
            "copy_to_model_size_warning": copy_to_model_warning,
        },
    )
    update_result(round_path, status="collected", next_action="paste model response")
    write_round_report(run_path, round_path)
    if copy_to_model_warning:
        _print(f"Warning: 02_copy_to_model.txt is {copy_to_model_bytes} bytes; threshold is {warning_threshold} bytes.")
    _print(f"Collected round package: {round_path}")


def paste_response() -> None:
    root = _project_root()
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    _print("Paste model response. End with a single line: EOF")
    lines: list[str] = []
    for line in sys.stdin:
        if line.rstrip("\n") == "EOF":
            break
        lines.append(line)
    raw = "".join(lines)
    extracted, _patch = save_model_response(round_path, raw)
    update_result(
        round_path,
        status="patch_extracted" if extracted else "response_saved",
        patch_saved=True,
        patch_extracted=extracted,
        next_action="run python see.py apply" if extracted else "paste a valid unified diff patch",
    )
    write_round_report(run_path, round_path)
    _print("Patch extracted." if extracted else "No diff patch found; raw response was saved.")


def import_response_command(file_path: str) -> None:
    root = _project_root()
    round_path = import_response_file(root, Path(file_path))
    write_round_report(current_run_dir(root), round_path)
    _print(f"Imported model response: {file_path}")


def preview_patch_command() -> None:
    root = _project_root()
    round_path, preview = preview_current_patch(root)
    write_round_report(current_run_dir(root), round_path)
    _print(f"Patch preview generated: {round_path / 'patch_preview.md'}")
    _print(f"Status: {preview.get('status')}")


def plan_command(run_id: str | None = None, round_number: int | None = None) -> None:
    root = _project_root()
    target_path, plan = generate_action_plan(root, run_id=run_id, round_number=round_number)
    _print(f"Action plan generated: {target_path / 'action_plan.md'}")
    _print(f"Recommended action: {plan.get('recommended_action')}")


def apply_patch_command() -> None:
    root = _project_root()
    config = load_config(root)
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    success = apply_patch(root, round_path, config)
    write_round_report(run_path, round_path)
    _print("Patch applied." if success else "Patch was not applied.")


def test_command() -> None:
    root = _project_root()
    config = load_config(root)
    run_path = current_run_dir(root)
    round_path = current_round_dir(run_path)
    result = load_result(round_path)
    if result.get("patch_applied") is not True:
        write_text(round_path / "08_test_after.log", "Testing blocked: patch_applied=true is required.\n")
        update_result(round_path, status="tests_failed", tests_passed=False, next_action="apply patch before testing")
        write_round_report(run_path, round_path)
        _print("Testing blocked: patch_applied=true is required.")
        return
    passed, results = run_configured_tests(root, list(config.get("test_commands", [])))
    log = "\n\n".join(item.as_log() for item in results) + ("\n" if results else "No test commands configured.\n")
    write_text(round_path / "08_test_after.log", log)
    failed = next((item for item in results if item.exit_code != 0), None)
    update_result(
        round_path,
        status="tests_passed" if passed else "tests_failed",
        tests_passed=passed,
        failed_command=None if not failed else failed.command,
        exit_code=0 if passed else (failed.exit_code if failed else 1),
        next_action="run python see.py report" if passed else "run python see.py next",
    )
    write_round_report(run_path, round_path)
    _print("Tests passed." if passed else "Tests failed.")


def next_round() -> None:
    root = _project_root()
    config = load_config(root)
    run_path = current_run_dir(root)
    meta = load_run_meta(run_path)
    current = int(meta.get("current_round", 1))
    max_rounds = int(meta.get("max_rounds", 5))
    prev_round = run_path / round_name(current)
    prev_result = load_result(prev_round)
    if prev_result.get("status") != "tests_failed":
        _print("Next round is allowed only when current round status=tests_failed.")
        return
    if current >= max_rounds:
        _print(f"Cannot create next round: max_rounds={max_rounds} reached.")
        return
    new_round = create_next_round(run_path)
    new_number = current + 1
    status = git_status(root)
    diff = git_diff(root)
    project_tree, tree_truncated = build_project_tree(root, config)
    selected_files, selected_paths, skipped_count = build_selected_files(root, config)
    write_text(new_round / "git_status.txt", status.output)
    write_text(new_round / "05_git_diff_before.diff", diff.output)
    write_text(new_round / "project_tree.txt", project_tree)
    write_text(new_round / "selected_files.md", selected_files)
    ask = build_ask(
        run_path=run_path,
        round_number=new_number,
        task=str(meta.get("task", "")),
        git_status=status.output,
        git_diff=diff.output,
        project_tree=project_tree,
        selected_files=selected_files,
        is_next_round=True,
    )
    write_text(new_round / "01_ask_chatgpt.md", ask)
    write_text(new_round / "02_copy_to_model.txt", ask)
    copy_to_model_bytes = len(ask.encode("utf-8"))
    copy_to_model_lines = len(ask.splitlines())
    warning_threshold = int(config.get("copy_to_model_warning_bytes", 300 * 1024))
    copy_to_model_warning = copy_to_model_bytes > warning_threshold
    write_json(
        new_round / "collect_result.json",
        {
            "collected_files_count": len(selected_paths),
            "skipped_files_count": skipped_count,
            "degraded_git_mode": status.degraded or diff.degraded,
            "current_round": new_number,
            "generated_files": [
                "01_ask_chatgpt.md",
                "02_copy_to_model.txt",
                "05_git_diff_before.diff",
                "project_tree.txt",
                "selected_files.md",
                "git_status.txt",
                "collect_result.json",
            ],
            "project_tree_truncated": tree_truncated,
            "copy_to_model_bytes": copy_to_model_bytes,
            "copy_to_model_lines": copy_to_model_lines,
            "copy_to_model_warning_bytes": warning_threshold,
            "copy_to_model_size_warning": copy_to_model_warning,
        },
    )
    update_result(new_round, status="created", next_action="copy 02_copy_to_model.txt to model")
    write_round_report(run_path, new_round)
    if copy_to_model_warning:
        _print(f"Warning: 02_copy_to_model.txt is {copy_to_model_bytes} bytes; threshold is {warning_threshold} bytes.")
    _print(f"Created {new_round.name}.")


def generate_report() -> None:
    root = _project_root()
    run_path = current_run_dir(root)
    report_path = build_final_report(root, run_path)
    write_round_report(run_path, current_round_dir(run_path))
    _print(f"Final report generated: {report_path}")


def show_status() -> None:
    root = _project_root()
    try:
        run_path = current_run_dir(root)
    except RuntimeError as exc:
        _print(str(exc))
        return
    meta = load_run_meta(run_path)
    round_path = current_round_dir(run_path)
    result = load_result(round_path)
    _print(f"Current run: {meta.get('run_id', run_path.name)}")
    _print(f"Task: {meta.get('task', '')}")
    _print(f"Current round: {round_path.name}")
    _print(f"Last result: {result.get('status')}")
    _print(f"Next: {result.get('next_action')}")


def generate_dashboard(run_id: str | None = None, open_browser: bool = False) -> None:
    root = _project_root()
    html_path = build_dashboard(root, run_id=run_id, open_browser=open_browser)
    _print(f"Dashboard generated: {html_path}")


if app:

    @app.command("init")
    def init_cmd() -> None:
        init_project()

    @app.command("start")
    def start_cmd(task: str) -> None:
        start_run(task)

    @app.command("collect")
    def collect_cmd() -> None:
        collect_context()

    @app.command("paste")
    def paste_cmd() -> None:
        paste_response()

    @app.command("import-response")
    def import_response_cmd(file_path: str) -> None:
        import_response_command(file_path)

    @app.command("preview-patch")
    def preview_patch_cmd() -> None:
        preview_patch_command()

    @app.command("plan")
    def plan_cmd(
        run_id: str | None = typer.Option(None, "--run-id", help="Plan for a specific run id"),
        round_number: int | None = typer.Option(None, "--round", help="Plan for a specific round number"),
    ) -> None:
        plan_command(run_id=run_id, round_number=round_number)

    @app.command("apply")
    def apply_cmd() -> None:
        apply_patch_command()

    @app.command("test")
    def test_cmd() -> None:
        test_command()

    @app.command("next")
    def next_cmd() -> None:
        next_round()

    @app.command("report")
    def report_cmd() -> None:
        generate_report()

    @app.command("status")
    def status_cmd() -> None:
        show_status()

    @app.command("snapshot")
    def snapshot_cmd() -> None:
        snapshot_command()

    @app.command("dashboard")
    def dashboard_cmd(
        run_id: str | None = typer.Option(None, "--run-id", help="Render a specific run id"),
        open_browser: bool = typer.Option(False, "--open", help="Open generated HTML in the default browser"),
    ) -> None:
        generate_dashboard(run_id=run_id, open_browser=open_browser)


def _parse_dashboard_args(args: list[str]) -> tuple[str | None, bool]:
    run_id: str | None = None
    open_browser = False
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--open":
            open_browser = True
            index += 1
            continue
        if arg == "--run-id":
            if index + 1 >= len(args):
                raise RuntimeError("--run-id requires a value")
            run_id = args[index + 1]
            index += 2
            continue
        raise RuntimeError(f"Unknown dashboard option: {arg}")
    return run_id, open_browser


def _parse_plan_args(args: list[str]) -> tuple[str | None, int | None]:
    run_id: str | None = None
    round_number: int | None = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--run-id":
            if index + 1 >= len(args):
                raise RuntimeError("--run-id requires a value")
            run_id = args[index + 1]
            index += 2
            continue
        if arg == "--round":
            if index + 1 >= len(args):
                raise RuntimeError("--round requires a value")
            round_number = int(args[index + 1])
            index += 2
            continue
        raise RuntimeError(f"Unknown plan option: {arg}")
    return run_id, round_number


def fallback_main(argv: list[str]) -> int:
    commands: dict[str, Callable[[list[str]], None]] = {
        "init": lambda args: init_project(),
        "start": lambda args: start_run(" ".join(args).strip()),
        "collect": lambda args: collect_context(),
        "paste": lambda args: paste_response(),
        "import-response": lambda args: import_response_command(args[0] if args else ""),
        "preview-patch": lambda args: preview_patch_command(),
        "plan": lambda args: plan_command(*_parse_plan_args(args)),
        "apply": lambda args: apply_patch_command(),
        "test": lambda args: test_command(),
        "next": lambda args: next_round(),
        "report": lambda args: generate_report(),
        "status": lambda args: show_status(),
        "snapshot": lambda args: snapshot_command(),
        "dashboard": lambda args: generate_dashboard(*_parse_dashboard_args(args)),
    }
    if len(argv) < 2 or argv[1] not in commands:
        _print("Usage: python see.py [init|start|collect|paste|import-response|preview-patch|plan|apply|test|next|report|status|snapshot|dashboard]")
        return 2
    if argv[1] == "start" and len(argv) < 3:
        _print('Usage: python see.py start "task description"')
        return 2
    if argv[1] == "import-response" and len(argv) < 3:
        _print("Usage: python see.py import-response <file_path>")
        return 2
    try:
        commands[argv[1]](argv[2:])
        return 0
    except Exception as exc:  # noqa: BLE001
        _print(f"Error: {exc}")
        return 1


def main(argv: list[str] | None = None) -> int:
    if app:
        app()
        return 0
    return fallback_main(sys.argv if argv is None else argv)
