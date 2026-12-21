import logging
import subprocess

from mdflow.commands import Command, CommandRunner
from pathlib import Path

logger = logging.getLogger('MD_Simulation')


def deal_result(dirs: dict, gmx_cmd: str, total_steps: int, config: dict, *, runner: CommandRunner | None = None) -> bool:
    """
    结果后处理主流程
    """
    runner = runner or CommandRunner()
    logger.info("===== 开始后处理 =====")

    # ================== 基础参数 ==================
    skip = config.get('skip', 10)
    trjconv_extra = config.get('trjconv_extra', [])

    pbc_cfg = config.get('pbc', {})
    align_cfg = config.get('alignment', {})
    fit_cfg = config.get('fitting', {})
    extract_cfg = config.get('extract_last', {})
    save_pdb_cfg = config.get('save_pdb', {})
    make_ndx_cfg = config.get('make_ndx', {})

    input_tpr = config.get('input_tpr', 'md.tpr')
    input_xtc = config.get('input_xtc', 'md.xtc')

    tpr = dirs['production'] / input_tpr
    xtc = dirs['production'] / input_xtc

    if not tpr.exists() or not xtc.exists():
        logger.error(f"缺少输入文件: {tpr} 或 {xtc}")
        return False

    logger.info(f"输入轨迹: {xtc}")

    # ================== 索引文件 ==================
    ndx = None
    if make_ndx_cfg.get('enabled', True):
        groups = make_ndx_cfg.get('groups', [])
        if groups:
            ndx = dirs['production'] / make_ndx_cfg.get('output', 'index.ndx')
            if not _make_index(gmx_cmd, tpr, ndx, groups, make_ndx_cfg.get('extra_args', []), runner=runner):
                return False
        else:
            logger.warning("make_ndx 启用但未提供 groups，跳过")

    # ================== 工具函数 ==================
    def run_trjconv(inp: Path, out: Path, args: list, select: str = None) -> Path | None:
        """统一 trjconv 调用"""
        if not inp.exists():
            logger.error(f"文件不存在: {inp}")
            return None

        all_args = trjconv_extra + args
        input_str = f"{select}\n0\n" if select else "0\n"

        if _trjconv(gmx_cmd, tpr, inp, out, ndx, all_args, input_str, runner=runner):
            logger.info(f"生成: {out}")
            return out
        return None

    # ================== 1. PBC处理 ==================
    if pbc_cfg.get('enabled', True):
        logger.info("[步骤] PBC 处理")

        args = ['-pbc', pbc_cfg.get('method', 'mol')]
        if pbc_cfg.get('center', True):
            args.append('-center')

        out = dirs['production'] / config.get('output_centered', 'md_centered.xtc')
        result = run_trjconv(xtc, out, args, select='Protein_LIG')

        if result is None:
            return False
        xtc = result

    # ================== 2. 对齐 ==================
    if align_cfg.get('enabled', True):
        logger.info("[步骤] 轨迹对齐")

        out = dirs['production'] / config.get('output_aligned', 'md_aligned.xtc')
        result = run_trjconv(
            xtc,
            out,
            ['-fit', align_cfg.get('method', 'rot+trans')],
            select=align_cfg.get('reference_group', 'C-alpha')
        )

        if result is None:
            return False
        xtc = result

    # ================== 3. 降采样 ==================
    if fit_cfg.get('enabled', True):
        logger.info("[步骤] 降采样")

        out = dirs['production'] / config.get('output_fitted', 'md_fitted.xtc')
        result = run_trjconv(
            xtc,
            out,
            ['-skip', str(skip)],
            select=fit_cfg.get('group', 'Protein_LIG')
        )

        if result is None:
            return False
        xtc = result

    # ================== 4. 提取末尾 ==================
    if extract_cfg.get('enabled', True):
        logger.info("[步骤] 提取末尾轨迹")

        steps = extract_cfg.get('steps', 100)

        dt = config.get('dt', 0.002)
        total_time = total_steps

        start_time = max(total_steps - steps, 0)

        out_xtc = dirs['production'] / extract_cfg.get('output', 'final.xtc')

        result = run_trjconv(
            xtc,
            out_xtc,
            ['-b', str(start_time), '-e', str(total_time)],
            select='Protein_LIG'
        )

        if result is None:
            return False

        xtc = result  

    # ================== 5. 导出PDB ==================
    if save_pdb_cfg.get('enabled', True):
        logger.info("[步骤] 导出PDB")

        dt = config.get('dt', 0.002)
        dump_time = total_steps * dt 

        out_pdb = dirs['production'] / save_pdb_cfg.get('output', 'final.pdb')

        if run_trjconv(xtc, out_pdb, ['-dump', str(dump_time)], select='Protein_LIG') is None:
            return False

    logger.info("===== 后处理完成 =====")
    return True


# ================== 子函数 ==================

def _make_index(gmx_cmd: str, tpr: Path, out_ndx: Path, groups: list, extra_args: list, *, runner: CommandRunner | None = None) -> bool:
    """生成 index.ndx"""
    runner = runner or CommandRunner()
    logger.info("生成索引文件...")

    inp = "\n".join(groups) + "\nq\n"

    cmd = [gmx_cmd, "make_ndx", "-f", str(tpr), "-o", str(out_ndx)]
    cmd += extra_args

    try:
        runner.run(Command(cmd, stdin=inp))
        logger.info(f"索引生成成功: {out_ndx}")
        return True
    except subprocess.CalledProcessError as e:
        logger.error("make_ndx 失败")
        logger.error(e.stderr)
        return False


def _trjconv(gmx_cmd: str, tpr: Path, inp: Path, out: Path,
             ndx: Path, extra_args: list, input_str: str, *, runner: CommandRunner | None = None) -> bool:
    """执行 trjconv"""
    runner = runner or CommandRunner()
    cmd = [gmx_cmd, "trjconv", "-s", str(tpr), "-f", str(inp), "-o", str(out)]

    if ndx and ndx.exists():
        cmd += ["-n", str(ndx)]

    cmd += extra_args

    try:
        runner.run(Command(cmd, stdin=input_str))
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"trjconv 失败: {out}")
        logger.error(e.stderr)
        return False