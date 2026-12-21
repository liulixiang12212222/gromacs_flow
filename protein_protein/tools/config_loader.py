"""Backward-compatible wrapper for the shared configuration loader."""
try:
    from mdflow.config import ConfigLoader, get_config, init_config
except ModuleNotFoundError:
    # Allow legacy `python main.py` use directly from a source checkout.
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from mdflow.config import ConfigLoader, get_config, init_config

__all__ = ["ConfigLoader", "get_config", "init_config"]
