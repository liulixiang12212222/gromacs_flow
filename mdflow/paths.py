"""Deterministic path resolution for workflow configurations."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Any


@dataclass(frozen=True)
class WorkflowPaths:
    config_path: Path
    config_dir: Path
    workflow_dir: Path
    output_dir: Path

    @classmethod
    def from_config(
        cls,
        config_path: str | Path,
        global_config: Mapping[str, Any] | None = None,
        *,
        restrict_output: bool = False,
    ) -> "WorkflowPaths":
        path = Path(config_path).expanduser().resolve()
        config_dir = path.parent
        values = dict(global_config or {})
        workflow_dir = Path(values.get("workflow_dir", config_dir)).expanduser()
        if not workflow_dir.is_absolute():
            workflow_dir = config_dir / workflow_dir
        workflow_dir = workflow_dir.resolve()
        raw_output = values.get("output_dir", "gromacs_simulation")
        output_dir = Path(raw_output).expanduser()
        if not output_dir.is_absolute():
            output_dir = workflow_dir / output_dir
        output_dir = output_dir.resolve()
        if restrict_output and not output_dir.is_relative_to(workflow_dir):
            raise ValueError(f"output directory is outside workflow directory: {output_dir}")
        return cls(path, config_dir, workflow_dir, output_dir)

    def resolve_input(self, value: str | Path) -> Path:
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = self.config_dir / path
        return path.resolve()
