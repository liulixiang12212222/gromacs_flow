from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mdflow.commands import CommandRunner
from mdflow.plan import Plan, PlanStep


class PlanExecutionTests(unittest.TestCase):
    def test_skips_disabled_step_without_checking_missing_input(self):
        plan = Plan([PlanStep("optional", ["/bin/echo", "bad"], enabled=False, inputs=["missing.dat"])])
        result = plan.run(CommandRunner())
        self.assertEqual(result, [])

    def test_rejects_missing_input_for_enabled_step(self):
        with TemporaryDirectory() as directory:
            plan = Plan([PlanStep("needs-file", ["/bin/echo", "ok"], inputs=["missing.dat"])])
            with self.assertRaisesRegex(FileNotFoundError, "missing.dat"):
                plan.run(CommandRunner(), cwd=directory)

    def test_marker_skips_unless_force_rerun(self):
        with TemporaryDirectory() as directory:
            marker = Path(directory) / "done.marker"
            marker.write_text("done")
            plan = Plan([PlanStep("marked", ["/bin/echo", "ran"], marker="done.marker")])
            self.assertEqual(plan.run(CommandRunner(), cwd=directory), [])
            results = plan.run(CommandRunner(), cwd=directory, force_rerun=True)
            self.assertEqual(results[0].stdout.strip(), "ran")

    def test_successful_step_writes_marker_and_failure_does_not_continue(self):
        with TemporaryDirectory() as directory:
            marker = Path(directory) / "done.marker"
            plan = Plan([PlanStep("first", ["/bin/true"], marker="done.marker"), PlanStep("second", ["/bin/false"])])
            with self.assertRaises(Exception):
                plan.run(CommandRunner(), cwd=directory)
            self.assertTrue(marker.exists())


if __name__ == "__main__":
    unittest.main()
