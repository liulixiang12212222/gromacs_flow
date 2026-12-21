"""Runtime checks for optional NVIDIA GPU offload."""
from __future__ import annotations

import functools
import re
import shutil
import subprocess


@functools.lru_cache(maxsize=8)
def gpu_available(gmx_cmd: str) -> bool:
    """Return whether GROMACS and this process can both see an NVIDIA GPU."""
    if shutil.which("nvidia-smi") is None:
        return False
    try:
        device = subprocess.run(
            ["nvidia-smi", "-L"], capture_output=True, text=True, timeout=10
        )
        if device.returncode != 0 or not re.search(r"^GPU \d+:", device.stdout, re.MULTILINE):
            return False
        version = subprocess.run(
            [gmx_cmd, "--version"], capture_output=True, text=True, timeout=15
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return version.returncode == 0 and re.search(
        r"^GPU support:\s*CUDA\b",
        version.stdout + version.stderr,
        re.IGNORECASE | re.MULTILINE,
    ) is not None


def should_use_gpu(config_value: bool | str | None, gmx_cmd: str) -> bool:
    """Resolve an explicit GPU setting or the safe ``auto`` mode."""
    if config_value == "auto":
        return gpu_available(gmx_cmd)
    return bool(config_value)
