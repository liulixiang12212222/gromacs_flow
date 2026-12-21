import logging
import subprocess
import sys
from pathlib import Path

try:
    from mdflow.commands import Command, CommandRunner
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from mdflow.commands import Command, CommandRunner

logger = logging.getLogger('MD_Simulation')


def add_ions(dirs: dict, gmx_cmd: str, config: dict, *, runner: CommandRunner | None = None) -> bool:
    """
    添加离子到溶剂化系统

    参数:
        dirs: 目录结构字典，需包含 'em', 'topology', 'mdp' 等键
        gmx_cmd: GROMACS 命令
        config: simulation_stages 中 ions 阶段的完整配置字典
    """
    logger.info("添加离子...")
    runner = runner or CommandRunner()

    # 获取 add_ions 子配置
    add_ions_cfg = config.get('add_ions', {})
    positive = add_ions_cfg.get('positive', 'NA')
    negative = add_ions_cfg.get('negative', 'CL')
    neutral = add_ions_cfg.get('neutral', True)
    concentration = add_ions_cfg.get('concentration', 0.15)
    solvent_group = add_ions_cfg.get('solvent_group', 15)  # 可以是数字或字符串
    input_gro = add_ions_cfg.get('input_gro', 'solvated.gro')
    output_gro = add_ions_cfg.get('output_gro', 'solvated_ions.gro')
    extra_ion_args = add_ions_cfg.get('extra_args', [])

    # 获取 grompp 参数
    grompp_params = config.get('grompp_params', {})
    maxwarn = grompp_params.get('maxwarn', 1)
    grompp_extra = grompp_params.get('extra', [])

    # 拓扑文件路径
    complex_top = dirs['topology'] / "complex.top"
    if not complex_top.exists():
        # 尝试使用 receptor.top（旧版兼容）
        complex_top = dirs['topology'] / "receptor.top"
        if not complex_top.exists():
            logger.error("找不到拓扑文件 complex.top 或 receptor.top")
            return False

    # 溶剂化后的结构文件
    solv_gro = dirs['em'] / input_gro
    if not solv_gro.exists():
        logger.error(f"输入结构不存在: {solv_gro}")
        return False

    # MDP 文件路径
    mdp_file = dirs['mdp'] / "ions.mdp"
    if not mdp_file.exists():
        logger.error(f"MDP 文件不存在: {mdp_file}")
        return False

    # 构建 grompp 命令
    tpr_file = dirs['em'] / "ions.tpr"
    cmd_grompp = [
        gmx_cmd, "grompp",
        "-f", str(mdp_file),
        "-c", str(solv_gro),
        "-r", str(solv_gro),
        "-p", str(complex_top),
        "-o", str(tpr_file),
        "-maxwarn", str(maxwarn)
    ]
    if grompp_extra:
        cmd_grompp.extend(grompp_extra)

    try:
        runner.run(Command(cmd_grompp))
        logger.debug("grompp 成功，生成 ions.tpr")
    except subprocess.CalledProcessError as e:
        logger.error(f"grompp 失败: {e}")
        if e.stderr:
            logger.error(e.stderr)
        return False

    # 构建 genion 命令
    out_gro = dirs['em'] / output_gro
    cmd_genion = [
        gmx_cmd, "genion",
        "-s", str(tpr_file),
        "-o", str(out_gro),
        "-p", str(complex_top),
        "-pname", positive,
        "-nname", negative
    ]
    if neutral:
        cmd_genion.append("-neutral")
    if concentration > 0:
        cmd_genion.extend(["-conc", str(concentration)])
    if extra_ion_args:
        cmd_genion.extend(extra_ion_args)

    # 准备 genion 的交互输入（选择溶剂组）
    if isinstance(solvent_group, (int, str)):
        group_input = str(solvent_group) + "\n"
    else:
        group_input = "SOL\n"  # 默认

    try:
        runner.run(Command(cmd_genion, stdin=group_input))
        logger.info(f"离子添加完成: {positive}+ / {negative}-，浓度 {concentration} M")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"添加离子失败: {e}")
        if e.stderr:
            logger.error(e.stderr)
        return False