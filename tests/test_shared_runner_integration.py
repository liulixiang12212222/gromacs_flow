import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mdflow.commands import CommandRunner
from protein_ligand.tools.GenReceptorTop import GenRecTop


class SharedCommandRunnerIntegrationTests(unittest.TestCase):
    def test_receptor_topology_command_uses_injected_shared_runner(self):
        with TemporaryDirectory() as tmp:
            executable = Path(tmp) / "gmx-fake"
            output = Path(tmp) / "called"
            executable.write_text(f"#!/bin/sh\nprintf called > '{output}'\n", encoding="utf-8")
            executable.chmod(0o755)
            tool = GenRecTop({}, tmp, str(executable), runner=CommandRunner())
            self.assertTrue(tool._run([str(executable), "pdb2gmx"]))
            self.assertEqual(output.read_text(encoding="utf-8"), "called")

    def test_receptor_topology_failure_remains_nonfatal_to_legacy_caller(self):
        with TemporaryDirectory() as tmp:
            executable = Path(tmp) / "gmx-fake"
            executable.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
            executable.chmod(0o755)
            tool = GenRecTop({}, tmp, str(executable), runner=CommandRunner())
            self.assertFalse(tool._run([str(executable), "pdb2gmx"]))


if __name__ == "__main__":
    unittest.main()
