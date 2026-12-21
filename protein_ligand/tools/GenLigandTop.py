import logging
import shutil
import subprocess
from pathlib import Path

from mdflow.commands import Command, CommandRunner

logger = logging.getLogger('MD_Simulation')


class GenLigTop:

    def __init__(self, config: dict, output_dir: str, runner: CommandRunner | None = None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.runner = runner or CommandRunner()

        self.ligand_file = config.get('ligand_file', 'ligand.pdb')
        self.obabel_cfg = config.get('openbabel', {})
        self.acpype_cfg = config.get('acpype', {})
        self.output_cfg = config.get('output', {})

        if shutil.which('obabel') is None:
            raise RuntimeError("未找到 obabel")
        if shutil.which('acpype') is None:
            raise RuntimeError("未找到 acpype")

    def gen_ligand_topology(self, ligand_path: Path,
                            ligand_out_path: Path,
                            ligand_top_path: Path,
                            cwd: Path = None) -> bool:

        ligand_file = ligand_path / self.ligand_file
        if not ligand_file.exists():
            logger.error(f"配体文件不存在: {ligand_file}")
            return False

        work_dir = Path(cwd or ligand_path)
        work_dir.mkdir(exist_ok=True)

        mol2 = work_dir / "ligand.mol2"

        if not self._run_cmd(["obabel", str(ligand_file), "-O", str(mol2)]):
            return False

        return self._run_acpype(mol2, work_dir)

    def _run_cmd(self, cmd, cwd=None, env=None):
        try:
            self.runner.run(Command(cmd, cwd=cwd, env=env))
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"命令失败: {' '.join(cmd)}")
            return False

    def _run_acpype(self, mol2: Path, work_dir: Path):
        cmd = ["acpype", "-i", mol2.name, "-o", "gmx"]

        if not self._run_cmd(cmd, cwd=work_dir):
            return False

        ac_dir = work_dir / f"{mol2.stem}.acpype"
        if not ac_dir.exists():
            logger.error("ACPYPE输出不存在")
            return False

        mapping = {
            f"{mol2.stem}_GMX.top": self.output_cfg.get('top', "ligand.top"),
            f"{mol2.stem}_GMX.gro": self.output_cfg.get('gro', "ligand.gro"),
            f"{mol2.stem}_GMX.itp": self.output_cfg.get('itp', "ligand.itp"),
        }

        for src, dst in mapping.items():
            shutil.copy(ac_dir / src, self.output_dir / dst)

        logger.info("配体拓扑生成完成")
        return True
