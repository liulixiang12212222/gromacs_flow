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


def build_system(dirs: dict, gmx_cmd: str, config: dict, *, runner: CommandRunner | None = None) -> bool:
    """
    构建模拟系统（创建盒子、添加溶剂）

    参数:
        dirs: 目录结构字典（包含 'topology', 'em' 等）
        gmx_cmd: GROMACS 命令
        config: setup_system 完整配置字典
    """
    logger.info("构建模拟系统...")
    runner = runner or CommandRunner()

    # 解析 editconf 配置
    editconf_cfg = config.get('editconf', {})
    box_type = editconf_cfg.get('box_type', 'cubic')
    box_dist = editconf_cfg.get('distance', 1.0)
    angle = editconf_cfg.get('angle', 90)  # 仅用于 triclinic
    center = editconf_cfg.get('center', True)
    free = editconf_cfg.get('free', False)
    editconf_extra = editconf_cfg.get('extra_args', [])

    # 解析水配置
    water_cfg = config.get('water', {})
    water_model = water_cfg.get('model', 'spce')
    water_file = water_cfg.get('water_file')  # 若指定则直接使用
    if not water_file:
        # 根据水模型选择默认水文件
        water_files = {
            'spc': 'spc216.gro',
            'spce': 'spc216.gro',
            'tip3p': 'spc216.gro',
            'tip4p': 'tip4p.gro',
            'tip5p': 'tip5p.gro'
        }
        water_file = water_files.get(water_model.lower(), 'spc216.gro')
    solvate_extra = water_cfg.get('solvate_extra', [])

    # 输入输出文件
    input_gro = config.get('input_gro', 'complex.gro')
    output_box = config.get('output_box', 'box.gro')
    output_solv = config.get('output_solvated', 'solvated.gro')

    # 检查输入文件
    complex_gro = dirs['topology'] / input_gro
    complex_top = dirs['topology'] / "complex.top"
    if not complex_gro.exists():
        logger.error(f"复合物坐标不存在: {complex_gro}")
        return False
    if not complex_top.exists():
        logger.error(f"复合物拓扑不存在: {complex_top}")
        return False

    # 创建盒子 (gmx editconf)
    box_gro = dirs['em'] / output_box
    cmd_editconf = [
        gmx_cmd, "editconf",
        "-f", str(complex_gro),
        "-o", str(box_gro),
        "-d", str(box_dist),
        "-bt", box_type
    ]
    if box_type.lower() == "triclinic":
        cmd_editconf.extend(["-angles", str(angle)])
    if center:
        cmd_editconf.append("-c")
    if free:
        cmd_editconf.append("-free")
    if editconf_extra:
        cmd_editconf.extend(editconf_extra)

    try:
        runner.run(Command(cmd_editconf))
        logger.info(f"创建盒子: {box_type}, 距离={box_dist}nm")
    except subprocess.CalledProcessError as e:
        logger.error(f"创建盒子失败: {e}")
        if e.stderr:
            logger.error(e.stderr)
        return False

    # 添加溶剂 (gmx solvate)
    solv_gro = dirs['em'] / output_solv
    cmd_solvate = [
        gmx_cmd, "solvate",
        "-cp", str(box_gro),
        "-cs", water_file,
        "-o", str(solv_gro),
        "-p", str(complex_top)
    ]
    if solvate_extra:
        cmd_solvate.extend(solvate_extra)

    try:
        runner.run(Command(cmd_solvate))
        logger.info(f"添加水分子: {water_model}")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"添加水失败: {e}")
        if e.stderr:
            logger.error(e.stderr)
        return False