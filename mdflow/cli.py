from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path

from .commands import CommandRunner
from .config import ConfigLoader
from .plan import Plan, PlanStep
from .workflows import protein_ligand_plan, protein_protein_plan


def build_plan(workflow: str, config: str | Path) -> Plan:
    config_path = Path(config).expanduser().resolve()
    loader = ConfigLoader(config_path)
    adapters = {"protein-ligand": protein_ligand_plan, "protein-protein": protein_protein_plan}
    try:
        adapter = adapters[workflow]
    except KeyError as exc:
        raise ValueError(f"Unknown workflow: {workflow}") from exc
    return adapter(config_path, loader.config)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GROMACS protein complex workflows")
    parser.add_argument("workflow", choices=("protein-ligand", "protein-protein"))
    parser.add_argument("-c", "--config", required=True, help="Path to workflow YAML configuration")
    parser.add_argument("--dry-run", action="store_true", help="Print the workflow phase plan without executing commands")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print the workflow phase plan as JSON")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        config = Path(args.config).expanduser()
        if not config.is_absolute():
            config = (Path.cwd() / config).resolve()
        if not config.is_file():
            raise FileNotFoundError(f"Configuration file not found: {config}")
        plan = build_plan(args.workflow, config)
        if args.as_json or args.dry_run:
            print(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2))
        if args.dry_run:
            return 0
        plan.run(CommandRunner(), cwd=config.parent)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        logging.getLogger("MD_Simulation").error("模拟流程失败: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
