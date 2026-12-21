import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from mdflow.commands import Command, CommandRunner, CommandResult
from protein_protein.tools.GenReceptorTop import GenRecTop

class Runner:
    def __init__(self, error=None):
        self.commands = []
        self.error = error
    def run(self, command):
        self.commands.append(command)
        if len(self.commands) > 1 and self.error:
            raise self.error
        return CommandResult(list(command.args), 0)

class ProteinTopologyTests(unittest.TestCase):
    def test_command_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            CommandRunner().run(Command([sys.executable, '-c', 'import time; time.sleep(10)'], timeout=0.05))
    def test_topology_interaction_and_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'complex_clean.pdb').touch()
            runner = Runner()
            tool = GenRecTop({'pdb2gmx': {'his': '1', 'his_residues': ['12HSE']}}, str(root), runner=runner)
            self.assertTrue(tool.gen_receptor_topology(root, root, root))
            self.assertEqual(runner.commands[0].args, ('gmx_mpi', '-version'))
            self.assertEqual(runner.commands[1].stdin, '1\n')
            self.assertEqual(runner.commands[1].timeout, 600)
    def test_topology_timeout_returns_false(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'complex_clean.pdb').touch()
            runner = Runner(subprocess.TimeoutExpired(['gmx'], 600))
            tool = GenRecTop({}, str(root), runner=runner)
            self.assertFalse(tool.gen_receptor_topology(root, root, root))

if __name__ == '__main__':
    unittest.main()
