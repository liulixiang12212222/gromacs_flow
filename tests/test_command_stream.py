"""Streaming execution must forward progress, report failures and reap children."""
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from mdflow.commands import Command, CommandRunner


class StreamingTests(unittest.TestCase):
    def test_streams_combined_output_and_stdin(self):
        lines = []
        result = CommandRunner().run_stream(
            Command(
                [sys.executable, "-u", "-c", "import sys; print(input()); print('progress', file=sys.stderr)"],
                stdin="group\n",
            ),
            on_line=lines.append,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual("".join(lines), "group\nprogress\n")

    def test_failure_keeps_diagnostic_tail(self):
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            CommandRunner().run_stream(
                Command([sys.executable, "-c", "print('fatal diagnostic'); raise SystemExit(3)"])
            )
        self.assertEqual(raised.exception.returncode, 3)
        self.assertIn("fatal diagnostic", raised.exception.output)

    def test_dry_run_never_executes(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "unexpected"
            result = CommandRunner(dry_run=True).run_stream(
                Command([sys.executable, "-c", f"from pathlib import Path; Path({str(target)!r}).touch()"]),
                on_line=lambda _: self.fail("unexpected output"),
            )
            self.assertTrue(result.dry_run)
            self.assertFalse(target.exists())

    def test_callback_error_terminates_and_reaps_child(self):
        started = time.monotonic()
        with self.assertRaisesRegex(RuntimeError, "consumer failed"):
            CommandRunner().run_stream(
                Command(
                    [sys.executable, "-u", "-c", "import time; print('ready', flush=True); time.sleep(30)"]
                ),
                on_line=lambda _: (_ for _ in ()).throw(RuntimeError("consumer failed")),
            )
        self.assertLess(time.monotonic() - started, 5)


if __name__ == "__main__":
    unittest.main()
