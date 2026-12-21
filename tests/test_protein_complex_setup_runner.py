from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mdflow.commands import CommandRunner
from protein_protein.tools.SetupSystem import build_system


class ProteinComplexSetupRunnerTests(unittest.TestCase):
    def test_setup_uses_shared_runner_for_both_gromacs_commands(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            topology, em = root / "topology", root / "em"
            topology.mkdir(); em.mkdir()
            (topology / "complex.gro").write_text("structure", encoding="utf-8")
            (topology / "complex.top").write_text("topology", encoding="utf-8")
            calls = root / "calls"
            fake = root / "gmx-fake"
            fake.write_text(f"#!/bin/sh\necho $1 >> '{calls}'\n", encoding="utf-8")
            fake.chmod(0o755)
            result = build_system({"topology": topology, "em": em}, str(fake), {}, runner=CommandRunner())
            self.assertTrue(result)
            self.assertEqual(calls.read_text(encoding="utf-8").splitlines(), ["editconf", "solvate"])


if __name__ == "__main__":
    unittest.main()
