import tempfile
import unittest
from pathlib import Path

from mdflow.commands import CommandResult
from protein_ligand.tools.MD import run_production_md as ligand_md
from protein_ligand.tools.Minimize import minimize_energy as ligand_minimize
from protein_ligand.tools.NPT import run_npt_equilibration as ligand_npt
from protein_ligand.tools.NVT import run_nvt_equilibration as ligand_nvt
from protein_protein.tools.MD import run_production_md as protein_md
from protein_protein.tools.Minimize import minimize_energy as protein_minimize
from protein_protein.tools.NPT import run_npt_equilibration as protein_npt
from protein_protein.tools.NVT import run_nvt_equilibration as protein_nvt


class FakeRunner:
    def __init__(self):
        self.commands = []

    def run(self, command):
        self.commands.append(command)
        if '-o' in command.args:
            Path(command.args[command.args.index('-o') + 1]).touch()
        return CommandResult(list(command.args), 0)

    def run_stream(self, command, *, on_line=None):
        self.commands.append(command)
        prefix = Path(command.args[command.args.index('-deffnm') + 1])
        prefix.with_suffix('.gro').touch()
        if on_line:
            on_line('progress\n')
        return CommandResult(list(command.args), 0)


def dirs_for(root):
    dirs = {key: root / key for key in ('em', 'nvt', 'npt', 'production', 'mdp', 'topology')}
    for path in dirs.values():
        path.mkdir(exist_ok=True)
    (dirs['topology'] / 'complex.top').touch()
    for name in ('nvt', 'npt', 'md', 'em'):
        (dirs['mdp'] / f'{name}.mdp').touch()
    for path in (dirs['em'] / 'em.gro', dirs['nvt'] / 'nvt.gro', dirs['npt'] / 'npt.gro',
                 dirs['em'] / 'solvated_ions.gro'):
        path.touch()
    return dirs


class SimulationRunnerTests(unittest.TestCase):
    def check_stage(self, func, config, expected_subcommands):
        with tempfile.TemporaryDirectory() as temp:
            dirs = dirs_for(Path(temp))
            runner = FakeRunner()
            self.assertTrue(func(dirs, 'gmx', config, runner=runner))
            self.assertEqual([command.args[1] for command in runner.commands], expected_subcommands)

    def test_nvt_uses_injected_runner_in_both_workflows(self):
        for func in (ligand_nvt, protein_nvt):
            with self.subTest(func=func.__module__):
                self.check_stage(func, {}, ['grompp', 'mdrun'])

    def test_npt_uses_injected_runner_in_both_workflows(self):
        for func in (ligand_npt, protein_npt):
            with self.subTest(func=func.__module__):
                self.check_stage(func, {}, ['grompp', 'mdrun'])

    def test_production_uses_injected_runner_in_both_workflows(self):
        for func in (ligand_md, protein_md):
            with self.subTest(func=func.__module__):
                self.check_stage(func, {}, ['grompp', 'mdrun'])

    def test_minimize_uses_injected_runner_in_both_workflows(self):
        for func in (ligand_minimize, protein_minimize):
            with self.subTest(func=func.__module__):
                self.check_stage(func, {'mdp_params': {}}, ['grompp', 'mdrun'])


if __name__ == '__main__':
    unittest.main()
