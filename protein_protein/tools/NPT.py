import logging
import subprocess
from pathlib import Path

from mdflow.commands import Command, CommandRunner
from mdflow.gpu import should_use_gpu

logger = logging.getLogger('MD_Simulation')


def run_npt_equilibration(dirs: dict, gmx_cmd: str, config: dict, *, runner: CommandRunner | None = None) -> bool:
    """
    运行 NPT 平衡模拟

    参数:
        dirs: 目录结构字典，需包含 'nvt', 'npt', 'mdp', 'topology' 等键
        gmx_cmd: GROMACS 命令
        config: simulation_stages 中 npt 阶段的完整配置字典
    """
    runner = runner or CommandRunner()
    logger.info("NPT平衡...")

    # 读取基础配置
    input_gro = config.get('input_gro', 'nvt.gro')
    input_cpt = config.get('input_cpt', 'nvt.cpt')
    output_gro = config.get('output_gro', 'npt.gro')

    # 拓扑文件路径
    complex_top = dirs['topology'] / "complex.top"
    if not complex_top.exists():
        complex_top = dirs['topology'] / "receptor.top"
        if not complex_top.exists():
            logger.error("找不到拓扑文件 complex.top 或 receptor.top")
            return False

    # 输入结构文件
    inp_gro = dirs['nvt'] / input_gro
    if not inp_gro.exists():
        logger.error(f"输入结构不存在: {inp_gro}")
        return False

    # Checkpoint 文件（可选）
    inp_cpt_path = None
    if input_cpt:
        inp_cpt_path = dirs['nvt'] / input_cpt
        if not inp_cpt_path.exists():
            logger.warning(f"Checkpoint 文件不存在: {inp_cpt_path}，将不使用 -t 选项")
            inp_cpt_path = None

    # 获取 grompp 参数
    grompp_cfg = config.get('grompp_params', {})
    maxwarn = grompp_cfg.get('maxwarn', 1)
    grompp_extra = grompp_cfg.get('extra', [])

    # MDP 文件路径
    mdp_file = dirs['mdp'] / "npt.mdp"
    if not mdp_file.exists():
        logger.error(f"MDP 文件不存在: {mdp_file}")
        return False

    # 构建 grompp 命令
    tpr_file = dirs['npt'] / "npt.tpr"
    cmd_grompp = [
        gmx_cmd, "grompp",
        "-f", str(mdp_file),
        "-c", str(inp_gro),
        "-r", str(inp_gro),      # 参考结构用于位置约束
        "-p", str(complex_top),
        "-o", str(tpr_file),
        "-maxwarn", str(maxwarn)
    ]
    if inp_cpt_path:
        cmd_grompp.extend(["-t", str(inp_cpt_path)])
    if grompp_extra:
        cmd_grompp.extend(grompp_extra)

    try:
        runner.run(Command(cmd_grompp))
        logger.debug("grompp 成功")
    except subprocess.CalledProcessError as e:
        logger.error(f"grompp 失败: {e}")
        if e.stderr:
            logger.error(e.stderr)
        return False

    # 构建 mdrun 命令
    cmd_mdrun = [gmx_cmd, "mdrun"]

    # 获取 mdrun 参数
    mdrun_cfg = config.get('mdrun_params', {})
    mdrun_extra = mdrun_cfg.get('extra', [])

    # 处理 GPU 相关选项
    use_gpu = should_use_gpu(mdrun_cfg.get('gpu', False), gmx_cmd)
    if use_gpu:
        gpu_id = mdrun_cfg.get('gpu_id', 0)
        cmd_mdrun.extend(["-gpu_id", str(gpu_id)])
        if mdrun_cfg.get('nb'):
            cmd_mdrun.extend(["-nb", mdrun_cfg['nb']])
        if mdrun_cfg.get('pme'):
            cmd_mdrun.extend(["-pme", mdrun_cfg['pme']])
        if mdrun_cfg.get('bonded'):
            cmd_mdrun.extend(["-bonded", mdrun_cfg['bonded']])
        if mdrun_cfg.get('update'):
            cmd_mdrun.extend(["-update", mdrun_cfg['update']])

    # 添加固定参数
    cmd_mdrun.extend(["-v", "-deffnm", str(dirs['npt'] / "npt")])

    # CPU 并行线程数 (gmx_mpi 单进程靠 -ntomp 开线程, 不设则单核)
    ntomp = mdrun_cfg.get('ntomp')
    if ntomp:
        cmd_mdrun.extend(['-ntomp', str(ntomp)])

    # mdrun 级断点续跑: 存在 npt.cpt 且启用 resume 时从检查点恢复
    if mdrun_cfg.get('resume', True):
        cpt_file = dirs['npt'] / "npt.cpt"
        if cpt_file.exists():
            cmd_mdrun.extend(["-cpi", str(cpt_file)])
            logger.info(f"检测到检查点文件，将从 {cpt_file} 续跑")


    # 执行 mdrun 并实时显示进度
    try:
        runner.run_stream(Command(cmd_mdrun), on_line=lambda line: print(line, end=""))

        # 重命名输出文件（若配置指定了不同的输出名）
        generated_gro = dirs['npt'] / "npt.gro"
        out_gro_path = dirs['npt'] / output_gro
        if generated_gro != out_gro_path:
            generated_gro.rename(out_gro_path)

        logger.info(f"NPT平衡完成: {out_gro_path}")
        return True

    except Exception as e:
        logger.error(f"mdrun 执行异常: {e}")
        return False
