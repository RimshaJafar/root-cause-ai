
import shutil
import subprocess
from pathlib import Path


DOCKER_IMAGE = "rootcause-test-runner:py310"
DEFAULT_TIMEOUT = 120
MAX_TIMEOUT = 300


def run_tests_in_docker(
    workspace_path: str,
    timeout_seconds: int = DEFAULT_TIMEOUT,
) -> dict:
    """
    Run pytest inside a restricted Docker container.

    The workspace is mounted read-only.
    The original project is never mounted.
    """

    docker_executable = shutil.which("docker")

    if not docker_executable:
        return {
            "status": "ERROR",
            "exit_code": None,
            "output": "Docker executable was not found.",
        }

    try:
        workspace = Path(workspace_path).resolve(strict=True)

        if not workspace.is_dir():
            raise ValueError("Workspace is not a directory.")

    except (OSError, RuntimeError, ValueError) as error:
        return {
            "status": "ERROR",
            "exit_code": None,
            "output": str(error),
        }

    timeout_seconds = max(
        1,
        min(int(timeout_seconds), MAX_TIMEOUT),
    )

    command = [
        docker_executable,
        "run",
        "--rm",
        "--network=none",
        "--memory=512m",
        "--cpus=1",
        "--pids-limit=128",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
        "--env=PYTHONDONTWRITEBYTECODE=1",
        "--mount",
        f"type=bind,source={workspace},target=/workspace,readonly",
        "--workdir=/workspace",
        DOCKER_IMAGE,
        "python",
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )

        output = (
            (result.stdout or "")
            + (result.stderr or "")
        ).strip()

        if result.returncode == 0:
            status = "PASSED"
        elif result.returncode == 1:
            status = "FAILED"
        else:
            status = "ERROR"

        return {
            "status": status,
            "exit_code": result.returncode,
            "output": output,
        }

    except subprocess.TimeoutExpired as error:
        output = error.stderr or ""

        if isinstance(output, bytes):
            output = output.decode(errors="replace")

        return {
            "status": "TIMEOUT",
            "exit_code": None,
            "output": str(output),
        }

    except OSError as error:
        return {
            "status": "ERROR",
            "exit_code": None,
            "output": str(error),
        }
