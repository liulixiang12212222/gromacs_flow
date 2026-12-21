from pathlib import Path

import pytest
import yaml

from mdflow.config import ConfigLoader
from mdflow.mdp import generate_stage_mdp


def test_load_config_supports_legacy_sections_and_yaml_anchors(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "global:\n  output_dir: result\ncommon: &common\n  nsteps: 20\n"
        "simulation_stages:\n  md:\n    mdp_params:\n      <<: *common\n",
        encoding="utf-8",
    )
    config = ConfigLoader(config_path)
    assert config.get_global()["output_dir"] == "result"
    assert config.get_simulation_stage("md")["mdp_params"]["nsteps"] == 20
    assert config.get_post_processing() == {}


def test_rejects_non_mapping_config(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("- not a mapping\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        ConfigLoader(path)


def test_mdp_writer_preserves_defaults_and_unknown_values(tmp_path):
    path = generate_stage_mdp("test", {"nsteps": 42, "custom-key": "hello"}, tmp_path)
    text = path.read_text(encoding="utf-8")
    assert "nsteps                         = 42" in text
    assert "custom-key                     = hello" in text
    assert "integrator" in text
    assert text.endswith("\n")


def test_mdp_writer_rejects_unsafe_stage_names(tmp_path):
    with pytest.raises(ValueError):
        generate_stage_mdp("../escape", {}, tmp_path)


def test_cpu_and_gpu_environment_manifests_select_matching_gromacs_builds():
    root = Path(__file__).resolve().parents[1]
    cpu = yaml.safe_load((root / "environment-cpu.yml").read_text(encoding="utf-8"))
    gpu = yaml.safe_load((root / "environment-gpu.yml").read_text(encoding="utf-8"))
    assert cpu["name"] == "mdflow-cpu"
    assert gpu["name"] == "mdflow-gpu"
    assert "gromacs=2024.2=mpi_openmpi_h*" in cpu["dependencies"]
    assert "gromacs=2024.2=mpi_openmpi_cuda_*" in gpu["dependencies"]
