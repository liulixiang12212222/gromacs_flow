import unittest
from pathlib import Path

from mdflow.cli import build_plan

ROOT = Path(__file__).resolve().parents[1]


class CliPlanTests(unittest.TestCase):
    def test_build_plan_uses_workflow_adapter_not_legacy_launcher(self):
        plan = build_plan("protein-protein", ROOT / "protein_protein/config.yaml")
        names = [step.name for step in plan.steps]
        self.assertIn("protein-complex-topology", names)
        self.assertIn("setup-system", names)
        self.assertNotIn("legacy-workflow", names)
        self.assertTrue(all(step.command is None for step in plan.steps))


if __name__ == "__main__":
    unittest.main()
