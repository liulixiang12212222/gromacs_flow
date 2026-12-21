from pathlib import Path

from mdflow.commands import Command, CommandRunner


def test_command_runner_dry_run_does_not_execute(tmp_path):
    marker = tmp_path / "marker"
    command = Command(["/bin/sh", "-c", f"touch {marker}"] , cwd=tmp_path)
    result = CommandRunner(dry_run=True).run(command)
    assert result.returncode == 0
    assert not marker.exists()
    assert result.command == ["/bin/sh", "-c", f"touch {marker}"]


def test_command_runner_executes_list_args_and_cwd(tmp_path):
    result = CommandRunner().run(Command(["/bin/pwd"], cwd=tmp_path))
    assert result.returncode == 0
    assert Path(result.stdout.strip()) == tmp_path
