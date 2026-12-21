"""Safe subprocess execution primitives used by workflow plans."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
from typing import Callable, Sequence


@dataclass(frozen=True)
class Command:
    args: Sequence[str]
    cwd: Path | str | None = None
    env: dict[str, str] | None = None
    stdin: str | None = None
    timeout: float | None = None

    def __post_init__(self) -> None:
        if not self.args:
            raise ValueError("command args cannot be empty")
        object.__setattr__(self, "args", tuple(str(arg) for arg in self.args))


@dataclass(frozen=True)
class CommandResult:
    command: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""
    dry_run: bool = False


class CommandRunner:
    def __init__(self, *, dry_run: bool = False):
        self.dry_run = dry_run

    def run(self, command: Command) -> CommandResult:
        args = list(command.args)
        if self.dry_run:
            return CommandResult(args, 0, dry_run=True)
        completed = subprocess.run(
            args,
            cwd=Path(command.cwd) if command.cwd is not None else None,
            env=command.env,
            input=command.stdin,
            capture_output=True,
            text=True,
            check=False,
            timeout=command.timeout,
        )
        result = CommandResult(args, completed.returncode, completed.stdout, completed.stderr)
        if result.returncode != 0:
            raise subprocess.CalledProcessError(
                result.returncode, args, output=result.stdout, stderr=result.stderr
            )
        return result

    def run_stream(
        self, command: Command, *, on_line: Callable[[str], None] | None = None
    ) -> CommandResult:
        args = list(command.args)
        if self.dry_run:
            return CommandResult(args, 0, dry_run=True)
        process = subprocess.Popen(
            args,
            cwd=Path(command.cwd) if command.cwd is not None else None,
            env=command.env,
            stdin=subprocess.PIPE if command.stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        output: list[str] = []
        try:
            if command.stdin is not None:
                assert process.stdin is not None
                try:
                    process.stdin.write(command.stdin)
                finally:
                    process.stdin.close()
            assert process.stdout is not None
            with process.stdout:
                for line in process.stdout:
                    output.append(line)
                    if on_line is not None:
                        on_line(line)
            returncode = process.wait()
        except BaseException:
            # A consumer callback or pipe write can fail while the child is still
            # running. Reap it here so errors do not leak subprocesses or pipes.
            if process.stdin is not None and not process.stdin.closed:
                process.stdin.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            raise
        captured = "".join(output)
        result = CommandResult(args, returncode, stdout=captured)
        if returncode:
            raise subprocess.CalledProcessError(returncode, args, output=captured)
        return result
