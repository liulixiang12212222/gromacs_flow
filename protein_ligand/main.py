import sys
from pathlib import Path
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sys
import logging
from pathlib import Path
from mdflow.paths import WorkflowPaths
import argparse
from Bio.PDB.Polypeptide import is_aa

from protein_ligand.tools.config_loader import init_config
from protein_ligand.tools.GenReceptorTop import GenRecTop
from protein_ligand.tools.GenLigandTop import GenLigTop
from protein_ligand.tools.GenCombineTop import GenTop as CombineTop
from protein_ligand.tools.CreateMdpFile import generate_stage_mdp
from protein_ligand.tools.SetupSystem import build_system
from protein_ligand.tools.Addions import add_ions
from protein_ligand.tools.Minimize import minimize_energy
from protein_ligand.tools.NVT import run_nvt_equilibration
from protein_ligand.tools.NPT import run_npt_equilibration
from protein_ligand.tools.MD import run_production_md
from protein_ligand.tools.DealXtc import deal_result

logger = logging.getLogger('MD_Simulation')
logging.basicConfig(level=logging.INFO, format='%(message)s')


class MDSimulation:
    def __init__(self, config_path: str):
        self.config = init_config(config_path)

        global_config = self.config.get_global()
        paths = WorkflowPaths.from_config(config_path, global_config)
        structure = global_config.get('complex_structure')
        self.complex_structure = paths.resolve_input(structure) if structure else None
        self.output_dir = paths.output_dir
        self.gmx_cmd = global_config.get('gmx_cmd', 'gmx_mpi')
        self.clean_intermediate = global_config.get('clean_intermediate', False)

        self.dirs = self._create_directories()

        # 配置
        self.disassemble_config = self.config.get_disassemble()
        self.receptor_config = self.config.get_receptor_topology()
        self.ligand_config = self.config.get_ligand_topology()
        self.combine_config = self.config.get_combine_topology()
        self.setup_config = self.config.get_setup_system()
        self.post_config = self.config.get_post_processing()

        sim_stages = self.config.config.get('simulation_stages', {})
        self.ions_config = sim_stages.get('ions', {})
        self.minimize_config = sim_stages.get('em', {})
        self.nvt_config = sim_stages.get('nvt', {})
        self.npt_config = sim_stages.get('npt', {})
        self.md_config = sim_stages.get('md', {})

        self.total_steps = (
            self.md_config.get('mdp_params', {}).get('nsteps', 50000) *
            self.md_config.get('mdp_params', {}).get('dt', 0.002)
        )

    def _create_directories(self):
        dirs = {
            'root': self.output_dir,
            'prepare': self.output_dir / "1_prepare",
            'topology': self.output_dir / "2_topology",
            'em': self.output_dir / "3_em",
            'nvt': self.output_dir / "4_nvt",
            'npt': self.output_dir / "5_npt",
            'production': self.output_dir / "6_production",
            'mdp': self.output_dir / "mdp",
        }
        for d in dirs.values():
            d.mkdir(parents=True, exist_ok=True)
        return dirs

    # ================= 通用工具 =================
    def _run_step(self, name, config, func, *args):
        """统一步骤执行器"""
        if not config.get('enabled', True):
            logger.info(f"[STEP] {name} - 跳过")
            return
        logger.info(f"[STEP] {name}")
        result = func(*args)
        if result is False:
            raise RuntimeError(f"步骤 {name} 失败")
        return result

    # ================= 主流程 =================
    def run(self):
        self._step_disassemble()
        self._step_receptor_topology()
        self._step_ligand_topology()
        self._step_combine_topology()
        self._step_generate_mdp()
        self._step_build_system()
        self._step_add_ions()
        self._step_minimize()
        self._step_nvt()
        self._step_npt()
        self._step_production_md()
        self._step_post_processing()

    # ================= 各步骤 =================

    def _step_disassemble(self):
        if not self.complex_structure or not Path(self.complex_structure).is_file():
            raise FileNotFoundError(f"复合物结构文件未找到: {self.complex_structure}")

        logger.info("[STEP] 复合物拆分")

        receptor_path = self.dirs['prepare'] / "receptor.pdb"
        ligand_path = self.dirs['prepare'] / "ligand.pdb"

        rec_cnt = lig_cnt = 0

        with open(self.complex_structure) as f_in, \
             open(receptor_path, 'w') as f_rec, \
             open(ligand_path, 'w') as f_lig:

            for line in f_in:
                if line.startswith(('ATOM', 'HETATM')):
                    resname = line[17:20].strip()
                    if is_aa(resname):
                        f_rec.write(line)
                        rec_cnt += 1
                    else:
                        f_lig.write(line)
                        lig_cnt += 1
                else:
                    f_rec.write(line)

        logger.info(f"受体原子数: {rec_cnt}")
        logger.info(f"配体原子数: {lig_cnt}")

    def _step_receptor_topology(self):
        self._run_step(
            "受体拓扑生成",
            self.receptor_config,
            lambda: GenRecTop(self.receptor_config, str(self.dirs['topology']), self.gmx_cmd)
            .gen_receptor_topology(self.dirs['prepare'], self.dirs['topology'], self.dirs['topology'])
        )

    def _step_ligand_topology(self):
        self._run_step(
            "配体拓扑生成",
            self.ligand_config,
            lambda: GenLigTop(self.ligand_config, str(self.dirs['topology']))
            .gen_ligand_topology(self.dirs['prepare'], self.dirs['topology'], self.dirs['topology'], cwd=self.dirs['prepare'])
        )

    def _step_combine_topology(self):
        self._run_step(
            "拓扑合并",
            self.combine_config,
            lambda: CombineTop(
                str(self.dirs['topology']),
                self.receptor_config.get('forcefield', 'charmm27'),
                self.receptor_config.get('water_model', 'spc'),
                self.combine_config
            ).merge_topologies()
        )

    def _step_generate_mdp(self):
        logger.info("[STEP] 生成MDP文件")

        stages = self.config.config.get('simulation_stages', {})

        for stage_name, stage_cfg in stages.items():
            if not stage_cfg.get('enabled', True):
                continue

            # 优化后的统一逻辑
            sub_stages = []

            if stage_cfg.get('double_minimization', False):
                sub_stages = ['steep', 'cg']
            elif 'steep' in stage_cfg:
                sub_stages = ['steep']
            elif 'cg' in stage_cfg:
                sub_stages = ['cg']
            else:
                sub_stages = [None]

            for sub in sub_stages:
                cfg = stage_cfg.get(sub, {}) if sub else stage_cfg
                mdp_params = cfg.get('mdp_params', {})

                if not mdp_params:
                    logger.warning(f"{stage_name}{'_' + sub if sub else ''} 无MDP参数")
                    continue

                name = f"{stage_name}_{sub}" if sub else stage_name
                generate_stage_mdp(name, mdp_params, self.dirs['mdp'])

    def _step_build_system(self):
        self._run_step("系统构建", self.setup_config,
                       build_system, self.dirs, self.gmx_cmd, self.setup_config)

    def _step_add_ions(self):
        self._run_step("添加离子", self.ions_config,
                       add_ions, self.dirs, self.gmx_cmd, self.ions_config)

    def _step_minimize(self):
        self._run_step("能量最小化", self.minimize_config,
                       minimize_energy, self.dirs, self.gmx_cmd, self.minimize_config)

    def _step_nvt(self):
        self._run_step("NVT平衡", self.nvt_config,
                       run_nvt_equilibration, self.dirs, self.gmx_cmd, self.nvt_config)

    def _step_npt(self):
        self._run_step("NPT平衡", self.npt_config,
                       run_npt_equilibration, self.dirs, self.gmx_cmd, self.npt_config)

    def _step_production_md(self):
        self._run_step("生产模拟", self.md_config,
                       run_production_md, self.dirs, self.gmx_cmd, self.md_config)

    def _step_post_processing(self):
        self._run_step("后处理", self.post_config,
                       deal_result, self.dirs, self.gmx_cmd, self.total_steps, self.post_config)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='分子动力学模拟一站式流程')
    parser.add_argument('--config', '-c', type=str, default='./config.yaml')
    args = parser.parse_args()

    sim = MDSimulation(args.config)
    sim.run()
