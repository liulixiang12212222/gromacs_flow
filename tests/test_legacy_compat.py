import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_workflow_mdp_defaults_remain_distinct(tmp_path):
    ligand = load_module("ligand_mdp", ROOT / "protein_ligand/tools/CreateMdpFile.py")
    protein = load_module("protein_mdp", ROOT / "protein_protein/tools/CreateMdpFile.py")
    ligand_path = ligand.generate_stage_mdp("stage", {}, tmp_path / "ligand")
    protein_path = protein.generate_stage_mdp("stage", {}, tmp_path / "protein")
    ligand_text = ligand_path.read_text(encoding="utf-8")
    protein_text = protein_path.read_text(encoding="utf-8")
    assert "nstlist                        = 1" in ligand_text
    assert "nstlist                        = 1" in protein_text
    assert "coulombtype                    = cutoff" in ligand_text
    assert "coulombtype                    = cutoff" in protein_text
    assert "tc-grps" in ligand_text and "tc-grps" in protein_text
