import logging
import subprocess
from pathlib import Path

from mdflow.commands import Command, CommandRunner

logger = logging.getLogger('MD_Simulation')


def minimize_energy(dirs: dict, gmx_cmd: str, config: dict, *, runner: CommandRunner | None = None) -> bool:
    """
    执行能量最小化，支持单阶段或双阶段（最速下降 + 共轭梯度）

    参数:
        dirs: 目录结构字典，需包含 'em', 'topology', 'mdp' 等键
        gmx_cmd: GROMACS 命令
        config: simulation_stages 中 minimization 阶段的完整配置字典
    """
    runner = runner or CommandRunner()
    logger.info("能量最小化...")

    # 读取基础配置
    double_minimization = config.get('double_minimization', False)
    input_gro = config.get('input_gro', 'solvated_ions.gro')
    output_gro = config.get('output_gro', 'em.gro')

    # 拓扑文件路径
    complex_top = dirs['topology'] / "complex.top"
    if not complex_top.exists():
        complex_top = dirs['topology'] / "receptor.top"
        if not complex_top.exists():
            logger.error("找不到拓扑文件 complex.top 或 receptor.top")
            return False

    # 输入结构文件
    inp_gro = dirs['em'] / input_gro
    if not inp_gro.exists():
        logger.error(f"输入结构不存在: {inp_gro}")
        return False

    # em 顶层 mdrun 参数 (子阶段未配置时回退)
    em_mdrun_params = config.get('mdrun_params', {})

    # 辅助函数：运行单个最小化阶段
    def run_minim_stage(stage_name: str, stage_cfg: dict, inp_gro: Path, out_gro: Path) -> bool:
        """运行一个最小化阶段，返回成功状态"""
        mdp_file = dirs['mdp'] / f"{stage_name}.mdp"
        if not mdp_file.exists():
            logger.error(f"MDP 文件不存在: {mdp_file}")
            return False

        # 获取 grompp 参数
        grompp_cfg = stage_cfg.get('grompp_params', {})
        maxwarn = grompp_cfg.get('maxwarn', 1)
        grompp_extra = grompp_cfg.get('extra', [])

        tpr_file = dirs['em'] / f"{stage_name}.tpr"

        # 构建 grompp 命令
        cmd_grompp = [
            gmx_cmd, "grompp",
            "-f", str(mdp_file),
            "-c", str(inp_gro),
            "-r", str(inp_gro),
            "-p", str(complex_top),
            "-o", str(tpr_file),
            "-maxwarn", str(maxwarn)
        ]
        if grompp_extra:
            cmd_grompp.extend(grompp_extra)

        try:
            # logger.info(f"正在运行 grompp: {cmd_grompp}")
            runner.run(Command(cmd_grompp))
            logger.info(f"grompp 成功: {stage_name}")
        except subprocess.CalledProcessError as e:
            logger.error(f"grompp 失败 ({stage_name}): {e}")
            if e.stderr:
                logger.error(e.stderr)
            return False

        # 构建 mdrun 命令
        cmd_mdrun = [gmx_cmd, "mdrun"]

        # 添加固定参数
        cmd_mdrun.extend(["-v", "-deffnm", str(tpr_file.with_suffix(''))])

        # CPU 并行线程数 (gmx_mpi 单进程靠 -ntomp 开线程, 不设则单核)
        mdrun_cfg = stage_cfg.get('mdrun_params', {}) or em_mdrun_params
        ntomp = mdrun_cfg.get('ntomp')
        if ntomp:
            cmd_mdrun.extend(['-ntomp', str(ntomp)])

        # 执行 mdrun，并实时显示进度
        try:
            # process = subprocess.run(cmd_mdrun, check=True, text=True)
            # print("正在运行 mdrun:", cmd_mdrun)
            runner.run_stream(Command(cmd_mdrun), on_line=lambda line: print(line, end=""))

            # mdrun 成功后才重命名输出文件
            generated_gro = tpr_file.with_suffix('.gro')
            if generated_gro.exists() and generated_gro != out_gro:
                generated_gro.rename(out_gro)
                logger.info(f"最小化阶段完成: {stage_name} -> {out_gro}")
            else:
                logger.info(f"最小化阶段完成: {stage_name} ")

            return True

        except Exception as e:
            logger.error(f"mdrun 执行异常 ({stage_name}): {e}")
            return False

    # 双阶段最小化（各子阶段可单独 enabled）
    if double_minimization:
        steep_cfg = config.get('steep', {})
        cg_cfg = config.get('cg', {})
        steep_on = steep_cfg.get('enabled', True) and bool(steep_cfg.get('mdp_params'))
        cg_on = cg_cfg.get('enabled', True) and bool(cg_cfg.get('mdp_params'))

        if not steep_on and not cg_on:
            logger.error("em 阶段所有子最小化均未启用")
            return False

        final_out = dirs['em'] / output_gro

        # 仅 steep
        if steep_on and not cg_on:
            return run_minim_stage("em_steep", steep_cfg, inp_gro, final_out)

        # 仅 cg
        if cg_on and not steep_on:
            return run_minim_stage("em_cg", cg_cfg, inp_gro, final_out)

        # steep -> cg 串行
        steep_out = dirs['em'] / "em_steep.gro"
        if not run_minim_stage("em_steep", steep_cfg, inp_gro, steep_out):
            return False
        return run_minim_stage("em_cg", cg_cfg, steep_out, final_out)

    # 单阶段最小化
    else:
        if 'steep' in config and config['steep'].get('enabled', True):
            stage_cfg = config['steep']
            stage_name = "em_steep"
        elif 'cg' in config and config['cg'].get('enabled', True):
            stage_cfg = config['cg']
            stage_name = "em_cg"
        else:
            # 兼容旧式顶层配置
            stage_cfg = {
                'mdp_params': config.get('mdp_params', {}),
                'grompp_params': config.get('grompp_params', {}),
                'mdrun_params': config.get('mdrun_params', {})
            }
            stage_name = "em"

        out_gro = dirs['em'] / output_gro
        return run_minim_stage(stage_name, stage_cfg, inp_gro, out_gro)