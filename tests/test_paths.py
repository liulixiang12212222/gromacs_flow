from pathlib import Path

import pytest

from mdflow.paths import WorkflowPaths


def test_paths_resolve_relative_to_config_directory(tmp_path):
    config = tmp_path / "configs" / "workflow.yaml"
    config.parent.mkdir()
    config.write_text("global: {}\n", encoding="utf-8")
    paths = WorkflowPaths.from_config(config, {"output_dir": "results"})
    assert paths.config_dir == config.parent
    assert paths.resolve_input("input/complex.pdb") == config.parent / "input/complex.pdb"
    assert paths.output_dir == config.parent / "results"


def test_paths_allow_explicit_absolute_output(tmp_path):
    config = tmp_path / "workflow.yaml"
    config.write_text("global: {}\n", encoding="utf-8")
    output = tmp_path / "external-results"
    paths = WorkflowPaths.from_config(config, {"output_dir": str(output)})
    assert paths.output_dir == output


def test_paths_reject_output_escape(tmp_path):
    config = tmp_path / "workflow.yaml"
    config.write_text("global: {}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="outside"):
        WorkflowPaths.from_config(config, {"output_dir": "../outside"}, restrict_output=True)
