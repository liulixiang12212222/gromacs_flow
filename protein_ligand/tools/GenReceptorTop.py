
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


class GenRecTop:

    def __init__(self, config: dict, output_dir: str, gmx_cmd="gmx_mpi", runner=None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.gmx_cmd = gmx_cmd
        self.runner = runner or CommandRunner()

        self.forcefield = config.get('forcefield', 'charmm27')
        self.water_model = config.get('water_model', 'spce')
        self.pdb2gmx_cfg = config.get('pdb2gmx', {})

    def gen_receptor_topology(self, receptor_path: Path,
                              receptor_out_path: Path,
                              receptor_top_path: Path) -> bool:

        pdb = receptor_path / "receptor.pdb"
        if not pdb.exists():
            logger.error("受体文件不存在")
            return False

        cmd = self._build_cmd(pdb, receptor_out_path, receptor_top_path)
        return self._run(cmd)

    def _build_cmd(self, pdb, out, top):
        cmd = [
            self.gmx_cmd, "pdb2gmx",
            "-f", str(pdb),
            "-o", str(out / "receptor.gro"),
            "-p", str(top / "receptor.top"),
            "-i", str(out / "receptor.itp"),
            "-ff", self.forcefield,
            "-water", self.water_model
        ]

        if self.pdb2gmx_cfg.get('ignh', True):
            cmd.append("-ignh")

        return cmd

    def _run(self, cmd):
        try:
            self.runner.run(Command(cmd))
            logger.info("受体拓扑生成完成")
            return True
        except subprocess.CalledProcessError as exc:
            logger.error("GROMACS执行失败: %s", exc.stderr or exc)
            return False
