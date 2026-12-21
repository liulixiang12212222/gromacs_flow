import unittest
from pathlib import Path
from unittest.mock import patch
from protein_ligand.main import MDSimulation as LigandSimulation
from protein_protein.main import MDSimulation as ProteinSimulation

class FailurePropagationTests(unittest.TestCase):
    def test_ligand_step_rejects_false(self):
        simulation = object.__new__(LigandSimulation)
        with self.assertRaisesRegex(RuntimeError, 'broken'):
            simulation._run_step('broken', {}, lambda: False)

    def test_protein_topology_returns_failure_to_plan(self):
        simulation = object.__new__(ProteinSimulation)
        simulation.protein_complex_topology = {}
        simulation.dirs = {'topology': Path('/unused'), 'prepare': Path('/unused')}
        simulation.gmx_cmd = 'gmx'
        with patch('protein_protein.main.GenRecTop') as generator:
            generator.return_value.gen_receptor_topology.return_value = False
            self.assertIs(simulation._step_generate_topology(), False)

    def test_postprocess_failure_reaches_plan(self):
        simulation = object.__new__(ProteinSimulation)
        simulation.post_config = {}; simulation.protein_complex_config = {}
        simulation.dirs = {}; simulation.gmx_cmd = 'gmx'; simulation.total_time = 1
        with patch('protein_protein.main.deal_result', return_value=False):
            self.assertIs(simulation._step_post_processing(), False)

if __name__ == '__main__': unittest.main()
