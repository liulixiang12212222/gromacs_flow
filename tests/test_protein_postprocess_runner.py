import tempfile
import unittest
from pathlib import Path

from mdflow.commands import CommandResult
from protein_protein.tools.DealXtc import _ndx, _gmx_trj, _xtc_frame_dt_ps

class FakeRunner:
    def __init__(self): self.commands = []
    def run(self, command):
        self.commands.append(command)
        return CommandResult(list(command.args), 0, stdout='Step 0 2.0\n')

class ProteinPostprocessTests(unittest.TestCase):
    def test_helpers_use_runner_and_preserve_stdin_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tpr, xtc, ndx = root/'md.tpr', root/'md.xtc', root/'index.ndx'
            for path in (tpr, xtc, ndx): path.touch()
            runner = FakeRunner()
            self.assertTrue(_ndx('gmx', tpr, ndx, ['Protein'], [], runner=runner))
            self.assertTrue(_gmx_trj('gmx', tpr, xtc, root/'out.xtc', ndx, [], 'Protein\n0\n', runner=runner))
            self.assertEqual(runner.commands[0].stdin, 'Protein\nq\n')
            self.assertEqual(runner.commands[1].stdin, 'Protein\n0\n')
            self.assertEqual(_xtc_frame_dt_ps('gmx', xtc, runner=runner), 2.0)
            self.assertEqual(runner.commands[2].timeout, 30)

if __name__ == '__main__': unittest.main()
