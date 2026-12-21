"""Configuration loading and validation shared by both workflows."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger("MD_Simulation")


class ConfigLoader:
    """Load legacy YAML configuration while providing safe, predictable defaults."""

    def __init__(self, config_path: str | Path):
        self.config_path = Path(config_path).expanduser().resolve()
        self.config = self._load_config()
        self._validate_config()

    def _load_config(self) -> dict[str, Any]:
        if not self.config_path.is_file():
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
        with self.config_path.open(encoding="utf-8") as stream:
            config = yaml.safe_load(stream)
        if config is None:
            config = {}
        if not isinstance(config, dict):
            raise ValueError(f"配置文件顶层必须是 YAML mapping: {self.config_path}")
        logger.info("配置文件加载成功: %s", self.config_path)
        return config

    def _validate_config(self) -> None:
        sections = ("global", "simulation_stages", "setup_system", "post_processing")
        for section in sections:
            value = self.config.setdefault(section, {})
            if not isinstance(value, dict):
                raise ValueError(f"配置段 {section!r} 必须是 mapping")

    def get(self, key: str, default: Any = None) -> Any:
        value: Any = self.config
        for part in key.split("."):
            if not isinstance(value, dict) or part not in value:
                return default
            value = value[part]
        return default if value is None else value

    def _section(self, key: str) -> dict[str, Any]:
        value = self.config.get(key, {})
        return value if isinstance(value, dict) else {}

    def get_global(self): return self._section("global")
    def get_disassemble(self): return self._section("disassemble")
    def get_receptor_topology(self): return self._section("receptor_topology")
    def get_ligand_topology(self): return self._section("ligand_topology")
    def get_combine_topology(self): return self._section("combine_topology")
    def get_protein_complex_topology(self): return self._section("protein_complex_topology")
    def get_setup_system(self): return self._section("setup_system")
    def get_post_processing(self): return self._section("post_processing")
    def get_simulation_stages(self): return self._section("simulation_stages")

    def get_simulation_stage(self, stage_name: str):
        return self.get_simulation_stages().get(stage_name, {})

    def get_protein_complex_config(self):
        return self.get_global().get("protein_complex", {})


_config_instance: ConfigLoader | None = None


def init_config(config_path: str | Path) -> ConfigLoader:
    global _config_instance
    _config_instance = ConfigLoader(config_path)
    return _config_instance


def get_config() -> ConfigLoader:
    if _config_instance is None:
        raise RuntimeError("配置未初始化，请先调用 init_config()")
    return _config_instance
