"""Serializable, fail-fast workflow plans."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

from .commands import Command, CommandResult, CommandRunner


@dataclass(frozen=True)
class PlanStep:
    name: str
    command: Sequence[str] | None
    description: str = ""
    enabled: bool = True
    inputs: Sequence[str | Path] = ()
    marker: str | Path | None = None
    action: Callable[[], Any] | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "command": list(self.command) if self.command is not None else None,
            "description": self.description,
            "enabled": self.enabled,
            "inputs": [str(value) for value in self.inputs],
            "marker": str(self.marker) if self.marker is not None else None,
            "executable": self.command is not None or self.action is not None,
        }


class Plan:
    def __init__(self, steps: Sequence[PlanStep] = ()):
        self.steps = tuple(steps)

    def to_dict(self) -> dict[str, object]:
        return {"steps": [step.to_dict() for step in self.steps]}

    def run(
        self,
        runner: CommandRunner,
        *,
        cwd: str | Path | None = None,
        force_rerun: bool = False,
    ) -> list[Any]:
        results: list[Any] = []
        base = Path(cwd) if cwd is not None else Path.cwd()
        for step in self.steps:
            if not step.enabled or (step.command is None and step.action is None):
                continue
            marker = self._resolve(base, step.marker) if step.marker is not None else None
            if marker is not None and marker.exists() and not force_rerun:
                continue
            missing = [self._resolve(base, item) for item in step.inputs if not self._resolve(base, item).exists()]
            if missing:
                raise FileNotFoundError("required input(s) missing for step " + step.name + ": " + ", ".join(map(str, missing)))
            if step.action is not None:
                if runner.dry_run:
                    continue
                result = step.action()
                if result is False:
                    raise RuntimeError(f"workflow step {step.name} failed")
            else:
                result = runner.run(Command(step.command, cwd=base))
            results.append(result)
            if marker is not None and not runner.dry_run:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.touch()
        return results

    @staticmethod
    def _resolve(base: Path, value: str | Path) -> Path:
        path = Path(value)
        return path if path.is_absolute() else base / path
