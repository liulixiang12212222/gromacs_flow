from pathlib import Path
from ..config import ConfigLoader
from .execution import executable_plan

def build_plan(config_path: str | Path, config=None):
    loaded = config if config is not None else ConfigLoader(config_path).config
    return executable_plan("protein_protein", config_path, loaded)
