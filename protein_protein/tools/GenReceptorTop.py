import logging
import re
import subprocess
from pathlib import Path

from mdflow.commands import Command, CommandRunner
from typing import List, Dict, Any

logger = logging.getLogger('MD_Simulation')


class GenRecTop:
    """蛋白复合物拓扑生成类"""

    def __init__(self, config: dict, output_dir: str, gmx_cmd: str = "gmx_mpi", *, runner: CommandRunner | None = None):
        """
        参数:
            config: 完整的 protein_complex_topology 配置字典（包含 forcefield, water_model, pdb2gmx, output 等）
            output_dir: 输出目录（用于存放 gro, top, itp 等）
            gmx_cmd: GROMACS 命令
        """
        self.config = config
        self.output_dir = Path(output_dir)
        self.gmx_cmd = gmx_cmd
        self.runner = runner or CommandRunner()

        # 基础参数
        self.forcefield = config.get('forcefield', 'amber03')
        self.water_model = config.get('water_model', 'spce')
        self.pdb2gmx_config = config.get('pdb2gmx', {})
        self.output_cfg = config.get('output', {})

        # 检查 GROMACS 可用性
        try:
            self.runner.run(Command([self.gmx_cmd, "-version"]))
        except (subprocess.CalledProcessError, FileNotFoundError):
            raise RuntimeError(f"GROMACS 命令 '{self.gmx_cmd}' 不可用")

    def gen_receptor_topology(self, input_dir: Path,
                              output_dir: Path,
                              top_dir: Path,
                              input_filename: str = "complex_clean.pdb",
                              output_prefix: str = "complex") -> bool:
        """
        生成蛋白复合物拓扑文件

        参数:
            input_dir: 输入PDB文件所在目录
            output_dir: 输出 gro, itp 等文件的目录
            top_dir: 输出 top 文件的目录
            input_filename: 输入PDB文件名
            output_prefix: 输出文件前缀
        """
        logger.info("生成蛋白复合物拓扑...")

        input_pdb = input_dir / input_filename
        if not input_pdb.exists():
            logger.error(f"PDB文件不存在: {input_pdb}")
            return False

        # 获取输出文件名
        gro_file = self.output_cfg.get('gro', f"{output_prefix}.gro")
        top_file = self.output_cfg.get('top', f"{output_prefix}.top")
        itp_file = self.output_cfg.get('itp', f"{output_prefix}.itp")

        # 构建 pdb2gmx 命令
        cmd = [
            self.gmx_cmd, "pdb2gmx",
            "-f", str(input_pdb),
            "-o", str(output_dir / gro_file),
            "-p", str(top_dir / top_file),
            "-i", str(output_dir / itp_file),
            "-water", self.water_model,
            "-ff", self.forcefield,
        ]

        # 根据配置添加选项
        if self.pdb2gmx_config.get('ignh', True):
            cmd.append("-ignh")

        # 处理 His 残基
        his_cfg = self.pdb2gmx_config.get('his', '0')
        if his_cfg == "1":
            cmd.append("-his")

        # 处理末端
        term_cfg = self.pdb2gmx_config.get('termini', '0')
        if term_cfg == "1":
            cmd.append("-ter")

        # 其他选项
        missing = self.pdb2gmx_config.get('missing')
        if missing:
            if missing == "auto":
                cmd.append("-missing")
            elif missing == "none":
                pass  # 不加 -missing，让 pdb2gmx 处理缺失残基

        if self.pdb2gmx_config.get('ss', False):
            cmd.append("-ss")

        merge = self.pdb2gmx_config.get('merge')
        if merge:
            cmd.extend(["-merge", merge])
        else:
            # 默认合并所有链
            cmd.extend(["-merge", "all"])

        keep = self.pdb2gmx_config.get('keep')
        if keep:
            cmd.extend(["-keep", keep])

        vsite = self.pdb2gmx_config.get('vsite', 'none')
        if vsite:
            cmd.extend(["-vsite", vsite])

        # 输出格式
        output_format = self.pdb2gmx_config.get('output_format', 'gro')
        if output_format.lower() == 'pdb':
            # 替换输出文件格式
            cmd[cmd.index("-o") + 1] = str(output_dir / gro_file.replace('.gro', '.pdb'))

        # 添加额外参数
        extra_args = self.pdb2gmx_config.get('extra_args', [])
        if extra_args:
            cmd.extend(extra_args)

        # 构建交互式输入
        # 构建交互式输入
        interactive = self._build_interactive_input()

        # 防卡死: 交互提示无法预知时, 30 秒内无新提示则终止
        if interactive:
            logger.debug(f"交互输入 {len(interactive)} 行: {interactive[:5]} ...")

        # 执行命令
        try:
            self.runner.run(Command(cmd, stdin="".join(interactive) if interactive else None, timeout=600))

            # 多链未合并时 pdb2gmx 不会自动 include posre，需手动补
            self._ensure_posres_includes(Path(top_dir) / top_file)

            logger.info(f"蛋白复合物拓扑生成完成: {top_dir / top_file}")
            return True
        except subprocess.TimeoutExpired:
            logger.error("pdb2gmx 超时（存在未处理的交互提示），已终止")
            return False
        except Exception as e:
            logger.error(f"拓扑生成失败: {e}")
            return False

    def _build_interactive_input(self) -> List[str]:
        """构建交互式输入行（针对 -his 和 -ter 的响应）"""
        interactive = []

        # 处理 His 残基选择
        his_residues = self.pdb2gmx_config.get('his_residues', [])
        if his_residues:
            state_map = {"HSD": "0", "HSE": "1", "HSP": "2"}
            for spec in his_residues:
                m = re.search(r'(\d+)([A-Z]+)$', spec)
                if m:
                    res_num = m.group(1)
                    state = m.group(2).upper()
                    interactive.append(f"{state_map.get(state, '0')}\n")
                else:
                    logger.warning(f"无法解析 His 残基规格: {spec}，使用默认值 0")
                    interactive.append("0\n")

        # 处理二硫键确认提示（-ss 时 pdb2gmx 对每个候选 Cys 对询问 y/n）
        # 提示数量无法预知，提供充足响应；y = 形成该二硫键
        if self.pdb2gmx_config.get('ss', False):
            interactive.extend(["y\n"] * 500)

        # 处理末端修饰选择
        term_mods = self.pdb2gmx_config.get('termini_modifications', [])
        if term_mods:
            n_map = {"NH3+": "0", "NH2": "1", "5'": "2", "None": "3"}
            c_map = {"COO-": "0", "COOH": "1", "CT2": "2", "CT3": "3", "3'": "4", "None": "5"}
            for spec in term_mods:
                if ':' in spec:
                    ttype, tval = spec.split(':', 1)
                elif ' ' in spec:
                    ttype, tval = spec.split(' ', 1)
                else:
                    logger.warning(f"无法解析末端修饰规格: {spec}")
                    continue
                ttype = ttype.strip()
                tval = tval.strip()
                if 'C' in ttype or 'c' in ttype:
                    interactive.append(f"{c_map.get(tval, '0')}\n")
                elif 'N' in ttype or 'n' in ttype:
                    interactive.append(f"{n_map.get(tval, '0')}\n")

        return interactive

    def _ensure_posres_includes(self, top_path: Path):
        """多链未合并时 pdb2gmx 不自动 include posre，手动补 #ifdef POSRES 段

        否则 NVT/NPT 的 define: -DPOSRES 静默无效，平衡阶段蛋白无位置约束。
        """
        if not top_path.exists():
            return
        text = top_path.read_text()
        if '#ifdef POSRES' in text:
            return

        pr_files = sorted(top_path.parent.glob('*_pr.itp'))
        if not pr_files:
            return

        includes = "\n".join(f'#include "{f.name}"' for f in pr_files)
        block = f"\n#ifdef POSRES\n{includes}\n#endif\n"

        # 插到 [ system ] 段之前（分子定义之后）
        if "\n[ system ]" in text:
            text = text.replace("\n[ system ]", block + "\n[ system ]", 1)
        else:
            text += block

        top_path.write_text(text)
        logger.info(f"已补 POSRES include: {[f.name for f in pr_files]}")