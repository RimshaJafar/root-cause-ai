
from pathlib import Path

from app.agent.workspace_manager import create_workspace


def create_sample_project(tmp_path):
    project = tmp_path / "sample-project"
    app_dir = project / "app"
    tests_dir = project / "tests"

    app_dir.mkdir(parents=True)
    tests_dir.mkdir()

    (app_dir / "orders.py").write_text(
        "def calculate_total(price, quantity):\n"
        "    return price + quantity\n",
        encoding="utf-8",
    )

    (tests_dir / "test_orders.py").write_text(
        "def test_example():\n"
        "    assert True\n",
        encoding="utf-8",
    )

    return project


def test_workspace_is_created(tmp_path):
    project = create_sample_project(tmp_path)
    workspace_root = tmp_path / "workspaces"

    result = create_workspace(
        str(project),
        str(workspace_root),
    )

    assert result["status"] == "CREATED"
    assert Path(result["workspace_path"]).is_dir()
    assert result["copied_count"] == 2


def test_original_project_remains_unchanged(tmp_path):
    project = create_sample_project(tmp_path)
    original_file = project / "app" / "orders.py"
    original_content = original_file.read_text(encoding="utf-8")

    create_workspace(
        str(project),
        str(tmp_path / "workspaces"),
    )

    assert original_file.read_text(encoding="utf-8") == original_content


def test_sensitive_files_are_not_copied(tmp_path):
    project = create_sample_project(tmp_path)

    (project / ".env").write_text(
        "API_KEY=secret\n",
        encoding="utf-8",
    )

    (project / "credentials.json").write_text(
        '{"password": "secret"}',
        encoding="utf-8",
    )

    result = create_workspace(
        str(project),
        str(tmp_path / "workspaces"),
    )

    workspace = Path(result["workspace_path"])

    assert result["status"] == "CREATED"
    assert not (workspace / ".env").exists()
    assert not (workspace / "credentials.json").exists()
    assert result["skipped_count"] == 2


def test_ignored_directories_are_not_copied(tmp_path):
    project = create_sample_project(tmp_path)

    git_dir = project / ".git"
    venv_dir = project / ".venv"

    git_dir.mkdir()
    venv_dir.mkdir()

    (git_dir / "config").write_text(
        "git data",
        encoding="utf-8",
    )

    (venv_dir / "data.txt").write_text(
        "environment data",
        encoding="utf-8",
    )

    result = create_workspace(
        str(project),
        str(tmp_path / "workspaces"),
    )

    workspace = Path(result["workspace_path"])

    assert result["status"] == "CREATED"
    assert not (workspace / ".git").exists()
    assert not (workspace / ".venv").exists()


def test_workspace_and_project_must_not_overlap(tmp_path):
    project = create_sample_project(tmp_path)

    result = create_workspace(
        str(project),
        str(project / "workspaces"),
    )

    assert result["status"] == "INVALID"


def test_each_run_gets_a_unique_workspace(tmp_path):
    project = create_sample_project(tmp_path)
    workspace_root = tmp_path / "workspaces"

    first = create_workspace(
        str(project),
        str(workspace_root),
    )

    second = create_workspace(
        str(project),
        str(workspace_root),
    )

    assert first["status"] == "CREATED"
    assert second["status"] == "CREATED"
    assert first["run_id"] != second["run_id"]
    assert first["workspace_path"] != second["workspace_path"]


def test_missing_project_is_rejected(tmp_path):
    result = create_workspace(
        str(tmp_path / "missing-project"),
        str(tmp_path / "workspaces"),
    )

    assert result["status"] == "FAILED"
