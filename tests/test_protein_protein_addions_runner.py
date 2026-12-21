from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mdflow.commands import CommandRunner
from protein_protein.tools.Addions import add_ions


class ProteinProteinAddionsRunnerTests(unittest.TestCase):
    def test_addions_uses_shared_runner_and_preserves_group_stdin(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            em, topology, mdp = root / "em", root / "topology", root / "mdp"
            for folder in (em, topology, mdp):
                folder.mkdir()
            (em / "solvated.gro").write_text("coordinates", encoding="utf-8")
            (mdp / "ions.mdp").write_text("mdp", encoding="utf-8")
            (topology / "complex.top").write_text("topology", encoding="utf-8")
            calls, input_log = root / "calls", root / "stdin"
            fake = root / "gmx-fake"
            fake.write_text(
                "#!/bin/sh\n"
                f"echo \"$1\" >> '{calls}'\n"
                f"if [ \"$1\" = genion ]; then cat >> '{input_log}'; fi\n"
                "while [ $# -gt 0 ]; do if [ \"$1\" = -o ]; then shift; touch \"$1\"; break; fi; shift; done\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            config = {"add_ions": {"solvent_group": "SOL"}}
            result = add_ions({"em": em, "topology": topology, "mdp": mdp}, str(fake), config, runner=CommandRunner())
            self.assertTrue(result)
            self.assertEqual(calls.read_text(encoding="utf-8").splitlines(), ["grompp", "genion"])
            self.assertEqual(input_log.read_text(encoding="utf-8"), "SOL\n")


if __name__ == "__main__":
    unittest.main()
