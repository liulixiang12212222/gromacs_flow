from types import SimpleNamespace
from unittest.mock import patch

from mdflow.gpu import gpu_available, should_use_gpu


def test_auto_uses_gpu_only_when_device_and_gromacs_cuda_are_available():
    with (
        patch("mdflow.gpu.shutil.which", return_value="/usr/bin/nvidia-smi"),
        patch(
            "mdflow.gpu.subprocess.run",
            side_effect=[
                SimpleNamespace(returncode=0, stdout="GPU 0: H100\n", stderr=""),
                SimpleNamespace(returncode=0, stdout="GPU support: CUDA\n", stderr=""),
            ],
        ),
    ):
        gpu_available.cache_clear()
        assert should_use_gpu("auto", "gmx_mpi") is True


def test_auto_falls_back_to_cpu_without_a_visible_gpu():
    with patch("mdflow.gpu.shutil.which", return_value=None):
        gpu_available.cache_clear()
        assert should_use_gpu("auto", "gmx_mpi") is False


def test_auto_uses_cpu_when_gromacs_was_built_without_cuda():
    with (
        patch("mdflow.gpu.shutil.which", return_value="/usr/bin/nvidia-smi"),
        patch(
            "mdflow.gpu.subprocess.run",
            side_effect=[
                SimpleNamespace(returncode=0, stdout="GPU 0: H100\n", stderr=""),
                SimpleNamespace(returncode=0, stdout="GPU support: disabled\n", stderr=""),
            ],
        ),
    ):
        gpu_available.cache_clear()
        assert should_use_gpu("auto", "gmx_mpi") is False


def test_explicit_gpu_choice_is_respected_without_detection():
    with patch("mdflow.gpu.gpu_available", side_effect=AssertionError):
        assert should_use_gpu(True, "gmx_mpi") is True
        assert should_use_gpu(False, "gmx_mpi") is False
