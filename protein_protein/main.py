import sys
from pathlib import Path
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import logging
from pathlib import Path
from mdflow.paths import WorkflowPaths
import argparse

from protein_protein.tools.config_loader import init_config
from protein_protein.tools.GenReceptorTop import GenRecTop
from protein_protein.tools.CreateMdpFile import generate_stage_mdp
from protein_protein.tools.SetupSystem import build_system
from protein_protein.tools.Addions import add_ions
from protein_protein.tools.Minimize import minimize_energy
from protein_protein.tools.NVT import run_nvt_equilibration
from protein_protein.tools.NPT import run_npt_equilibration
from protein_protein.tools.MD import run_production_md
from protein_protein.tools.DealXtc import deal_result

logger = logging.getLogger('MD_Simulation')
logging.basicConfig(level=logging.INFO, format='%(message)s')


class MDSimulation:
    def __init__(self, config_path: str):
        logger.info("===== 初始化模拟 =====")

        self.config = init_config(config_path)
        global_config = self.config.get_global()

        paths = WorkflowPaths.from_config(config_path, global_config)
        structure = global_config.get('complex_structure')
        self.complex_structure = paths.resolve_input(structure) if structure else None
        self.output_dir = paths.output_dir
        self.gmx_cmd = global_config.get('gmx_cmd', 'gmx_mpi')
        self.clean_intermediate = global_config.get('clean_intermediate', False)

        self.protein_complex_config = self.config.get_protein_complex_config()

        self.dirs = self._create_directories()

        self.protein_complex_topology = self.config.get_protein_complex_topology()
        self.setup_config = self.config.get_setup_system()
        self.post_config = self.config.get_post_processing()

        sim_stages = self.config.config.get('simulation_stages', {})
        self.ions_config = sim_stages.get('ions', {})
        self.minimize_config = sim_stages.get('em', {})
        self.nvt_config = sim_stages.get('nvt', {})
        self.npt_config = sim_stages.get('npt', {})
        self.md_config = sim_stages.get('md', {})

        mdp = self.md_config.get('mdp_params', {})
        self.total_time = mdp.get('nsteps', 50000) * mdp.get('dt', 0.002)

        logger.info(f"输出目录: {self.output_dir}")
        logger.info(f"GROMACS命令: {self.gmx_cmd}")
        logger.info(f"总模拟时间: {self.total_time} ps")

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

    # ================= 通用执行器 =================
    def _run_step(self, name, func, cfg, *args, **kwargs):
        if not cfg.get('enabled', True):
            logger.info(f"[STEP] {name}：跳过")
            return

        # 阶段级断点续跑: 检测输出 .gro 已存在则跳过（除非 force_rerun=true）
        force = cfg.get('force_rerun', False)
        marker_gro = cfg.get('output_gro')
        if marker_gro and not force:
            # 第二参数 = dirs dict
            dirs = args[0] if args else kwargs.get('dirs')
            stage_dir_key = cfg.get('_stage_dir_key')  # 例如 'nvt' / 'npt' / 'production' / 'em'
            if dirs and stage_dir_key and stage_dir_key in dirs:
                marker = dirs[stage_dir_key] / marker_gro
                if marker.exists():
                    logger.info(f"[STEP] {name}：跳过（已存在 {marker}，force_rerun=true 重跑）")
                    return

        logger.info(f"[STEP] {name}：开始")
        ok = func(*args, **kwargs)
        if ok is False:
            logger.error(f"[STEP] {name}：失败，终止流程")
            raise RuntimeError(f"步骤 {name} 失败")
        logger.info(f"[STEP] {name}：完成")

    # ================= 主流程 =================
    def run(self):
        self._step_prepare_complex()
        self._step_generate_topology()
        self._step_generate_mdp()

        self._run_step("系统构建", build_system, self.setup_config,
                       self.dirs, self.gmx_cmd, self.setup_config,
                       input_prefix="complex", system_type="protein_complex")

        self._run_step("添加离子", add_ions, self.ions_config,
                       self.dirs, self.gmx_cmd, self.ions_config)

        em_cfg = dict(self.minimize_config)
        em_cfg['_stage_dir_key'] = 'em'
        self._run_step("能量最小化", minimize_energy, em_cfg,
                       self.dirs, self.gmx_cmd, self.minimize_config)

        nvt_cfg = dict(self.nvt_config)
        nvt_cfg['_stage_dir_key'] = 'nvt'
        self._run_step("NVT平衡", run_nvt_equilibration, nvt_cfg,
                       self.dirs, self.gmx_cmd, self.nvt_config)

        npt_cfg = dict(self.npt_config)
        npt_cfg['_stage_dir_key'] = 'npt'
        self._run_step("NPT平衡", run_npt_equilibration, npt_cfg,
                       self.dirs, self.gmx_cmd, self.npt_config)

        md_cfg = dict(self.md_config)
        md_cfg['_stage_dir_key'] = 'production'
        self._run_step("生产模拟", run_production_md, md_cfg,
                       self.dirs, self.gmx_cmd, self.md_config)

        self._step_post_processing()

    # ================= 结构处理 =================
    def _step_prepare_complex(self):
        logger.info("[STEP] 复合物预处理")

        if not self.complex_structure or not Path(self.complex_structure).is_file():
            raise FileNotFoundError(f"复合物结构文件未找到: {self.complex_structure}")

        out = self.dirs['prepare'] / "complex_clean.pdb"

        keep_chains = self.protein_complex_config.get('keep_chains')
        remove_water = self.protein_complex_config.get('remove_water', True)

        with open(self.complex_structure) as fin, open(out, 'w') as fout:
            for line in fin:
                if line.startswith(('ATOM', 'HETATM')):
                    if remove_water and line[17:20].strip() in ['HOH', 'WAT']:
                        continue
                    if keep_chains and line[21] not in keep_chains:
                        continue
                fout.write(line)

        logger.info(f"结构处理完成: {out}")
        logger.info(f"保留链: {keep_chains if keep_chains else '全部'}")

    # ================= 拓扑 =================
    def _step_generate_topology(self):
        if not self.protein_complex_topology.get('enabled', True):
            logger.info("[STEP] 拓扑生成：跳过")
            return

        logger.info("[STEP] 拓扑生成")

        gen = GenRecTop(
            self.protein_complex_topology,
            str(self.dirs['topology']),
            self.gmx_cmd
        )

        return gen.gen_receptor_topology(
            self.dirs['prepare'],
            self.dirs['topology'],
            self.dirs['topology'],
            input_filename="complex_clean.pdb",
            output_prefix="complex"
        )

    # ================= MDP =================
    def _step_generate_mdp(self):
        logger.info("[STEP] 生成MDP文件")

        stages = self.config.config.get('simulation_stages', {})

        for name, cfg in stages.items():
            if not cfg.get('enabled', True):
                continue

            # ===== 情况1：双最小化（em）=====
            if name == 'em' and cfg.get('double_minimization', False):
                logger.info("检测到双最小化 (steep + cg)")

                for sub in ['steep', 'cg']:
                    sub_cfg = cfg.get(sub, {})
                    if not sub_cfg.get('enabled', True):
                        logger.info(f"em.{sub}：跳过（未启用）")
                        continue
                    params = sub_cfg.get('mdp_params', {})

                    if params:
                        generate_stage_mdp(f"{name}_{sub}", params, self.dirs['mdp'])
                    else:
                        logger.warning(f"{name}.{sub} 缺少 mdp_params")

            # ===== 情况2：普通子阶段 =====
            elif 'steep' in cfg or 'cg' in cfg:
                for sub in ['steep', 'cg']:
                    sub_cfg = cfg.get(sub, {})
                    if not sub_cfg.get('enabled', True):
                        continue

                    params = sub_cfg.get('mdp_params', {})
                    if params:
                        generate_stage_mdp(f"{name}_{sub}", params, self.dirs['mdp'])
                    else:
                        logger.warning(f"{name}.{sub} 缺少 mdp_params")

            # ===== 情况3：普通阶段 =====
            else:
                params = cfg.get('mdp_params', {})
                if params:
                    generate_stage_mdp(name, params, self.dirs['mdp'])
                else:
                    logger.warning(f"{name} 无MDP参数")

    # ================= 后处理 =================
    def _step_post_processing(self):
        if not self.post_config.get('enabled', True):
            logger.info("[STEP] 后处理：跳过")
            return

        logger.info("[STEP] 后处理")

        keep_chains = self.protein_complex_config.get('keep_chains')

        return deal_result(
            self.dirs,
            self.gmx_cmd,
            self.total_time,  # 总模拟时间 (ps)
            self.post_config,
            keep_chains=keep_chains
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='蛋白复合物MD模拟流程')
    parser.add_argument("-c", "--config", default='./config.yaml')
    args = parser.parse_args()

    sim = MDSimulation(args.config)
    sim.run()
