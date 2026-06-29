from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CommandResult:
    command: str
    exit_code: int
    output: str
    degraded: bool = False

    def as_log(self) -> str:
        label = " [degraded]" if self.degraded else ""
        return f"$ {self.command}{label}\nExit code: {self.exit_code}\n{self.output}"


def run_command(command: str, cwd: Path) -> CommandResult:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        return CommandResult(command=command, exit_code=completed.returncode, output=completed.stdout)
    except Exception as exc:  # noqa: BLE001 - failures are preserved as evidence
        return CommandResult(command=command, exit_code=1, output=f"Command failed to start: {exc}\n")


def run_configured_tests(root: Path, commands: list[str]) -> tuple[bool, list[CommandResult]]:
    results = [run_command(command, root) for command in commands]
    if not results:
        return True, []
    return all(result.exit_code == 0 for result in results), results
