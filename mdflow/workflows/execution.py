"""Bind packaged workflow operations to one executable, side-effect-free plan."""
from __future__ import annotations

from functools import partial
from importlib import import_module
from pathlib import Path

from ..commands import CommandRunner
from ..plan import Plan, PlanStep


class WorkflowExecution:
    """Delay imports, directory creation and input processing until execution."""

    def __init__(self, workflow: str, config_path: str | Path):
        self.workflow = workflow
        self.config_path = Path(config_path).resolve()
        self.simulation = None
        self.module = None

    def initialize(self):
        self.module = import_module(f'{self.workflow}.main')
        self.simulation = self.module.MDSimulation(str(self.config_path))

    def method(self, name):
        return getattr(self.simulation, name)()

    def protein_stage(self, name):
        sim, module = self.simulation, self.module
        if name == 'setup-system':
            return module.build_system(sim.dirs, sim.gmx_cmd, sim.setup_config,
                                       input_prefix='complex', system_type='protein_complex')
        function, config_name = {
            'ions': ('add_ions', 'ions_config'),
            'em': ('minimize_energy', 'minimize_config'),
            'nvt': ('run_nvt_equilibration', 'nvt_config'),
            'npt': ('run_npt_equilibration', 'npt_config'),
            'md': ('run_production_md', 'md_config'),
        }[name]
        cfg = getattr(sim, config_name)
        directory = {'em': 'em', 'nvt': 'nvt', 'npt': 'npt', 'md': 'production'}.get(name)
        if directory and cfg.get('output_gro') and not cfg.get('force_rerun', False):
            if (sim.dirs[directory] / cfg['output_gro']).is_file():
                return True
        return getattr(module, function)(sim.dirs, sim.gmx_cmd, cfg)


def executable_plan(workflow, config_path, config):
    execution = WorkflowExecution(workflow, config_path)
    steps = [PlanStep('load-config', None, 'initialize workflow directories', action=execution.initialize)]

    def method(name, method_name, section=None):
        enabled = config.get(section, {}).get('enabled', True) if section else True
        steps.append(PlanStep(name, None, name, enabled=enabled,
                              action=partial(execution.method, method_name)))

    if workflow == 'protein_ligand':
        method('disassemble', '_step_disassemble', 'disassemble')
        method('receptor-topology', '_step_receptor_topology', 'receptor_topology')
        method('ligand-topology', '_step_ligand_topology', 'ligand_topology')
        method('combine-topology', '_step_combine_topology', 'combine_topology')
    else:
        def prepare_and_topology():
            execution.method('_step_prepare_complex')
            return execution.method('_step_generate_topology')
        steps.append(PlanStep('protein-complex-topology', None, 'generate complex topology',
                              enabled=config.get('protein_complex_topology', {}).get('enabled', True),
                              action=prepare_and_topology))
    method('generate-mdp', '_step_generate_mdp')
    if workflow == 'protein_ligand':
        method('setup-system', '_step_build_system', 'setup_system')
    else:
        steps.append(PlanStep('setup-system', None, 'construct solvated system',
                             enabled=config.get('setup_system', {}).get('enabled', True),
                             action=partial(execution.protein_stage, 'setup-system')))
    methods = {'ions': '_step_add_ions', 'em': '_step_minimize',
               'nvt': '_step_nvt', 'npt': '_step_npt', 'md': '_step_production_md'}
    stages = config.get('simulation_stages', {})
    for name, method_name in methods.items():
        action = (partial(execution.method, method_name) if workflow == 'protein_ligand'
                  else partial(execution.protein_stage, name))
        steps.append(PlanStep(name, None, name, enabled=stages.get(name, {}).get('enabled', True), action=action))
    method('post-processing', '_step_post_processing', 'post_processing')
    return Plan(steps)
