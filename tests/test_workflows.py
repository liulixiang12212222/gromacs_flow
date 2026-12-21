import unittest
from pathlib import Path

from mdflow.workflows.protein_ligand import build_plan as ligand_plan
from mdflow.workflows.protein_protein import build_plan as protein_plan

ROOT = Path(__file__).resolve().parents[1]


class WorkflowPlanTests(unittest.TestCase):
    def test_ligand_plan_includes_topology_system_simulation_and_analysis(self):
        names = [step.name for step in ligand_plan(ROOT / "protein_ligand/config.yaml").steps]
        self.assertEqual(names[:4], ["load-config", "disassemble", "receptor-topology", "ligand-topology"])
        self.assertIn("setup-system", names)
        self.assertIn("ions", names)
        self.assertIn("post-processing", names)

    def test_protein_plan_preserves_legacy_preparation_and_mdp_order(self):
        names = [step.name for step in protein_plan(ROOT / "protein_protein/config.yaml").steps]
        self.assertEqual(names[:4], ["load-config", "protein-complex-topology", "generate-mdp", "setup-system"])
        self.assertIn("ions", names)
        self.assertIn("post-processing", names)


if __name__ == "__main__":
    unittest.main()
