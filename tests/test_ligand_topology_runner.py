import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mdflow.commands import CommandResult
from protein_ligand.tools.GenLigandTop import GenLigTop


class FakeRunner:
    def __init__(self):
        self.commands = []

    def run(self, command):
        self.commands.append(command)
        if command.args[0] == 'acpype':
            ac_dir = Path(command.cwd) / 'ligand.acpype'
            ac_dir.mkdir()
            for name in ('ligand_GMX.top', 'ligand_GMX.gro', 'ligand_GMX.itp'):
                (ac_dir / name).touch()
        return CommandResult(list(command.args), 0)


class LigandTopologyRunnerTests(unittest.TestCase):
    def test_obabel_and_acpype_use_injected_runner(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ligand_dir = root / 'ligand'
            work_dir = root / 'work'
            out_dir = root / 'out'
            for path in (ligand_dir, work_dir, out_dir):
                path.mkdir()
            (ligand_dir / 'ligand.pdb').touch()
            runner = FakeRunner()
            with patch('protein_ligand.tools.GenLigandTop.shutil.which', return_value='/usr/bin/fake'):
                generator = GenLigTop({}, str(out_dir), runner=runner)
            self.assertTrue(generator.gen_ligand_topology(ligand_dir, out_dir, out_dir, cwd=work_dir))
            self.assertEqual([command.args[0] for command in runner.commands], ['obabel', 'acpype'])
            self.assertIsNone(runner.commands[0].cwd)
            self.assertEqual(Path(runner.commands[1].cwd), work_dir)
            self.assertTrue((out_dir / 'ligand.top').exists())
            self.assertTrue((out_dir / 'ligand.gro').exists())
            self.assertTrue((out_dir / 'ligand.itp').exists())


if __name__ == '__main__':
    unittest.main()
