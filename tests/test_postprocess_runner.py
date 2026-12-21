import tempfile
import unittest
from pathlib import Path

from mdflow.commands import CommandResult
from protein_ligand.tools.DealXtc import _make_index, _trjconv


class FakeRunner:
    def __init__(self):
        self.commands = []

    def run(self, command):
        self.commands.append(command)
        return CommandResult(list(command.args), 0)


class LigandPostprocessRunnerTests(unittest.TestCase):
    def test_make_index_and_trjconv_use_shared_runner_with_stdin(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tpr, inp, ndx = root / 'md.tpr', root / 'md.xtc', root / 'index.ndx'
            tpr.touch(); inp.touch()
            runner = FakeRunner()
            self.assertTrue(_make_index('gmx', tpr, ndx, ['Protein'], [], runner=runner))
            self.assertTrue(_trjconv('gmx', tpr, inp, root / 'out.xtc', ndx, [], 'Protein\n0\n', runner=runner))
            self.assertEqual([command.args[1] for command in runner.commands], ['make_ndx', 'trjconv'])
            self.assertEqual(runner.commands[0].stdin, 'Protein\nq\n')
            self.assertEqual(runner.commands[1].stdin, 'Protein\n0\n')


if __name__ == '__main__':
    unittest.main()
