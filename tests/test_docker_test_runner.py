
from pathlib import Path
from unittest.mock import patch, Mock

from app.tools.docker_test_runner import run_tests_in_docker


def test_rejects_missing_workspace(tmp_path):
    missing = tmp_path / "missing"

    result = run_tests_in_docker(str(missing))

    assert result["status"] == "ERROR"
    assert result["exit_code"] is None


@patch("app.tools.docker_test_runner.shutil.which")
def test_docker_not_installed(mock_which, tmp_path):
    mock_which.return_value = None

    result = run_tests_in_docker(str(tmp_path))

    assert result["status"] == "ERROR"
    assert "not found" in result["output"]


@patch("app.tools.docker_test_runner.subprocess.run")
@patch("app.tools.docker_test_runner.shutil.which")
def test_successful_test_execution(mock_which, mock_run, tmp_path):
    mock_which.return_value = "docker.exe"
    mock_run.return_value = Mock(
        returncode=0,
        stdout="4 passed",
        stderr="",
    )

    result = run_tests_in_docker(str(tmp_path))

    assert result["status"] == "PASSED"
    assert result["exit_code"] == 0
    assert "4 passed" in result["output"]


@patch("app.tools.docker_test_runner.subprocess.run")
@patch("app.tools.docker_test_runner.shutil.which")
def test_failed_tests(mock_which, mock_run, tmp_path):
    mock_which.return_value = "docker.exe"
    mock_run.return_value = Mock(
        returncode=1,
        stdout="1 failed",
        stderr="",
    )

    result = run_tests_in_docker(str(tmp_path))

    assert result["status"] == "FAILED"
    assert result["exit_code"] == 1


@patch("app.tools.docker_test_runner.subprocess.run")
@patch("app.tools.docker_test_runner.shutil.which")
def test_test_timeout(mock_which, mock_run, tmp_path):
    import subprocess

    mock_which.return_value = "docker.exe"
    mock_run.side_effect = subprocess.TimeoutExpired(
        cmd="docker",
        timeout=120,
    )

    result = run_tests_in_docker(str(tmp_path))

    assert result["status"] == "TIMEOUT"
    assert result["exit_code"] is None


@patch("app.tools.docker_test_runner.subprocess.run")
@patch("app.tools.docker_test_runner.shutil.which")
def test_container_uses_safety_restrictions(
    mock_which,
    mock_run,
    tmp_path,
):
    mock_which.return_value = "docker.exe"
    mock_run.return_value = Mock(
        returncode=0,
        stdout="2 passed",
        stderr="",
    )

    run_tests_in_docker(str(tmp_path))

    command = mock_run.call_args.args[0]

    assert "--network=none" in command
    assert "--read-only" in command
    assert "--cap-drop=ALL" in command
    assert "--memory=512m" in command
    assert "--pids-limit=128" in command

    mount_index = command.index("--mount")
    assert command[mount_index + 1].endswith(
        "target=/workspace,readonly"
    )
