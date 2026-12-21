import tempfile
import unittest
from pathlib import Path
import yaml
from mdflow.cli import build_plan, main
from mdflow.commands import CommandRunner

class ExecutableWorkflowTests(unittest.TestCase):
    def config(self, root):
        source = root/'input.pdb'
        source.write_text('END\n')
        cfg = {'global': {'complex_structure': 'input.pdb', 'output_dir': 'result'},
               'disassemble': {'enabled': False},
               'receptor_topology': {'enabled': False},
               'ligand_topology': {'enabled': False},
               'combine_topology': {'enabled': False},
               'protein_complex_topology': {'enabled': False},
               'setup_system': {'enabled': False},
               'simulation_stages': {name: {'enabled': False} for name in ('ions','em','nvt','npt','md')},
               'post_processing': {'enabled': False}}
        path = root/'config.yaml'
        path.write_text(yaml.safe_dump(cfg))
        return path

    def test_preview_is_executable_and_has_no_output_side_effects(self):
        for workflow in ('protein-ligand','protein-protein'):
            with self.subTest(workflow=workflow), tempfile.TemporaryDirectory() as temp:
                root = Path(temp); config = self.config(root)
                plan = build_plan(workflow, config)
                self.assertTrue(all(step.action is not None for step in plan.steps))
                self.assertFalse((root/'result').exists())
                plan.run(CommandRunner(dry_run=True))
                self.assertFalse((root/'result').exists())

    def test_cli_runs_disabled_workflow_without_legacy_subprocess(self):
        for workflow in ('protein-ligand','protein-protein'):
            with self.subTest(workflow=workflow), tempfile.TemporaryDirectory() as temp:
                root = Path(temp); config = self.config(root)
                self.assertEqual(main([workflow, '-c', str(config)]), 0)
                self.assertTrue((root/'result'/'mdp').is_dir())

if __name__ == '__main__': unittest.main()
