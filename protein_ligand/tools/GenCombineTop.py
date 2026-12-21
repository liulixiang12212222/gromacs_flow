import logging
import re
from pathlib import Path

logger = logging.getLogger('MD_Simulation')


class GenTop:
    """拓扑合并类"""

    def __init__(self, output_dir: str, ff: str, water_model: str, config: dict = None):
        self.output_dir = Path(output_dir)
        self.ff = ff
        self.water_model = water_model
        self.config = config or {}

        self.ligand_name = self.config.get('ligand_molname', 'LIG')
        self.output_cfg = self.config.get('output', {})

        self.receptor_top = self.config.get('receptor_top', 'receptor.top')
        self.receptor_gro = self.config.get('receptor_gro', 'receptor.gro')
        self.ligand_top = self.config.get('ligand_top', 'ligand.top')
        self.ligand_gro = self.config.get('ligand_gro', 'ligand.gro')
        self.ligand_itp = self.config.get('ligand_itp', 'ligand.itp')

        self.out_top = self.output_cfg.get('top', 'complex.top')
        self.out_gro = self.output_cfg.get('gro', 'complex.gro')

    def merge_topologies(self) -> bool:
        logger.info("开始合并拓扑...")

        req_files = [
            self.output_dir / self.receptor_top,
            self.output_dir / self.receptor_gro,
            self.output_dir / self.ligand_top,
            self.output_dir / self.ligand_itp,
        ]
        if not self._check_files(req_files):
            return False

        self._rename_ligand_files()

        rec_content = self._read_file(self.output_dir / self.receptor_top)
        lig_content = self._read_file(self.output_dir / self.ligand_top)

        rec_content = self._insert_ligand_itp(rec_content, self.ligand_itp)

        rec_line = self._extract_molecule_line(rec_content)
        lig_line = self._format_ligand_line(lig_content)

        final = self._replace_molecules(rec_content, rec_line, lig_line)

        out_top = self.output_dir / self.out_top
        out_top.write_text(final)

        self._merge_coordinates(self.output_dir / self.ligand_gro)

        logger.info(f"拓扑合并完成: {out_top}")
        return True

    def _check_files(self, files):
        for f in files:
            if not f.exists():
                logger.error(f"缺少文件: {f}")
                return False
        return True

    def _read_file(self, path: Path) -> str:
        return path.read_text()

    def _insert_ligand_itp(self, content: str, itp_name: str) -> str:
        pattern = r'#include\s+".+forcefield\.itp"'
        match = re.search(pattern, content)

        lig_line = f'#include "{itp_name}"  ; 配体参数'

        if match:
            pos = match.end()
            return content[:pos] + "\n" + lig_line + content[pos:]
        else:
            logger.warning("未找到 forcefield include，已插入 ligand.itp")
            return lig_line + "\n" + content

    def _extract_molecule_line(self, content: str):
        in_block = False
        for line in content.splitlines():
            s = line.strip()
            if s == '[ molecules ]':
                in_block = True
            elif in_block:
                if s.startswith('['):
                    break
                if s and not s.startswith(';'):
                    return s
        return None

    def _format_ligand_line(self, content: str):
        line = self._extract_molecule_line(content)
        if line:
            parts = line.split()
            return f"{self.ligand_name} {parts[1]}"
        return f"{self.ligand_name} 1"

    def _replace_molecules(self, content, rec_line, lig_line):
        lines = content.splitlines()
        out = []
        in_block = False

        for line in lines:
            s = line.strip()
            if s == '[ molecules ]':
                in_block = True
                out.extend([
                    "[ molecules ]",
                    "; Compound        #mols",
                    rec_line if rec_line else "",
                    lig_line
                ])
                continue

            if in_block:
                if s.startswith('['):
                    in_block = False
                    out.append(line)
                continue

            out.append(line)

        return "\n".join(out) + "\n"

    def _rename_ligand_files(self):
        self._modify_itp(self.output_dir / self.ligand_itp)
        self._modify_gro(self.output_dir / self.ligand_gro)
        self._modify_top(self.output_dir / self.ligand_top)

    def _modify_itp(self, path: Path):
        if not path.exists():
            return

        lines = path.read_text().splitlines()
        new_lines = []

        in_moleculetype = False
        in_atoms = False

        for line in lines:
            s = line.strip()

            # ===== 1. 处理 moleculetype =====
            if s.startswith('[ moleculetype ]'):
                in_moleculetype = True
                new_lines.append(line)
                continue

            if in_moleculetype:
                if s and not s.startswith(';'):
                    parts = line.split()
                    if len(parts) >= 2:
                        parts[0] = self.ligand_name
                        new_lines.append("  ".join(parts))
                    else:
                        new_lines.append(line)
                    in_moleculetype = False
                    continue
                else:
                    new_lines.append(line)
                    continue

            # ===== 2. 处理 atoms =====
            if s.startswith('[ atoms ]'):
                in_atoms = True
                new_lines.append(line)
                continue

            if in_atoms:
                if s.startswith('['):
                    in_atoms = False
                    new_lines.append(line)
                    continue

                if s and not s.startswith(';'):
                    parts = line.split()
                    if len(parts) >= 5:
                        parts[3] = self.ligand_name  # ⚠️只改resname
                        new_lines.append("  ".join(parts))
                    else:
                        new_lines.append(line)
                else:
                    new_lines.append(line)
                continue

            # ===== 其他部分完全不动 =====
            new_lines.append(line)

        path.write_text("\n".join(new_lines) + "\n")

    def _modify_gro(self, path: Path):
        if not path.exists():
            return
        lines = path.read_text().splitlines()
        new = lines[:2]
        for line in lines[2:-1]:
            new.append(line[:5] + f"{self.ligand_name:<5}" + line[10:])
        new.append(lines[-1])
        path.write_text("\n".join(new) + "\n")

    def _modify_top(self, path: Path):
        if not path.exists():
            return
        lines = path.read_text().splitlines()
        new = []
        for line in lines:
            if line.strip() and not line.startswith(";"):
                parts = line.split()
                if len(parts) >= 2:
                    parts[0] = self.ligand_name
                    new.append("  ".join(parts))
                    continue
            new.append(line)
        path.write_text("\n".join(new) + "\n")

    def _merge_coordinates(self, lig_gro: Path):
        rec_gro = self.output_dir / self.receptor_gro
        out_gro = self.output_dir / self.out_gro

        if not rec_gro.exists() or not lig_gro.exists():
            logger.error("GRO文件缺失")
            return

        rec = rec_gro.read_text().splitlines()
        lig = lig_gro.read_text().splitlines()

        rec_atoms = int(rec[1])
        lig_atoms = lig[2:-1]

        new_lig = []
        for i, line in enumerate(lig_atoms):
            new_id = rec_atoms + i + 1
            new_lig.append(line[:15] + f"{new_id:5d}" + line[20:])

        total = rec_atoms + len(new_lig)

        out = [
            rec[0],
            str(total),
            *rec[2:-1],
            *new_lig,
            rec[-1]
        ]

        out_gro.write_text("\n".join(out) + "\n")
        logger.info(f"GRO合并完成: {out_gro}")