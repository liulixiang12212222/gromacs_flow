import unittest
from mdflow.commands import Command, CommandRunner


class CommandInputTests(unittest.TestCase):
    def test_command_runner_passes_text_stdin(self):
        result = CommandRunner().run(Command(["/bin/cat"], stdin="selected-group\n"))
        self.assertEqual(result.stdout, "selected-group\n")


if __name__ == "__main__":
    unittest.main()
