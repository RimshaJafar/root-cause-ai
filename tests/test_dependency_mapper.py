
from app.tools.dependency_mapper import map_project_dependencies


def create_file(root, relative_path, content):
    file_path = root / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return file_path


def test_maps_direct_imports(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "main.py", "import services.order_service")
    create_file(project, "services/__init__.py", "")
    create_file(project, "services/order_service.py", "def create_order():\n    pass\n")

    result = map_project_dependencies(str(project))

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_modules"] == 3

    assert any(
        edge["source"] == "main"
        and edge["target"] == "services.order_service"
        for edge in result["edges"]
    )


def test_maps_from_imports(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "main.py", "from services import order_service")
    create_file(project, "services/__init__.py", "")
    create_file(project, "services/order_service.py", "def create_order():\n    pass\n")

    result = map_project_dependencies(str(project))

    assert any(
        edge["source"] == "main"
        and edge["target"] == "services.order_service"
        for edge in result["edges"]
    )


def test_maps_relative_imports(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "app/__init__.py", "")
    create_file(project, "app/main.py", "from . import helpers")
    create_file(project, "app/helpers.py", "def help_user():\n    pass\n")

    result = map_project_dependencies(str(project))

    assert any(
        edge["source"] == "app.main"
        and edge["target"] == "app.helpers"
        for edge in result["edges"]
    )


def test_maps_parent_relative_imports(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "app/__init__.py", "")
    create_file(project, "app/utils/__init__.py", "")
    create_file(project, "app/utils/helper.py", "def help_user():\n    pass\n")
    create_file(
        project,
        "app/services/__init__.py",
        "from ..utils import helper\n",
    )

    result = map_project_dependencies(str(project))

    assert any(
        edge["source"] == "app.services"
        and edge["target"] == "app.utils.helper"
        for edge in result["edges"]
    )


def test_records_external_imports_as_unresolved(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "main.py", "import requests\nimport os\n")

    result = map_project_dependencies(str(project))

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_unresolved_imports"] == 2


def test_dependency_counts_are_calculated(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "main.py", "import services.order_service")
    create_file(project, "services/__init__.py", "")
    create_file(project, "services/order_service.py", "import database.connection")
    create_file(project, "database/__init__.py", "")
    create_file(project, "database/connection.py", "def connect():\n    pass\n")

    result = map_project_dependencies(str(project))

    assert result["summary"]["dependency_counts"]["main"] == 1
    assert result["summary"]["dependency_counts"]["services.order_service"] == 1
    assert result["summary"]["dependent_counts"]["services.order_service"] == 1
    assert result["summary"]["dependent_counts"]["database.connection"] == 1


def test_ignores_non_python_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "main.py", "x = 1")
    create_file(project, "README.md", "# Sample")
    create_file(project, "config.json", "{}")

    result = map_project_dependencies(str(project))

    assert result["summary"]["total_modules"] == 1
    assert result["nodes"][0]["module"] == "main"


def test_handles_invalid_python_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(project, "main.py", "def broken(:\n    pass")

    result = map_project_dependencies(str(project))

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_modules"] == 1
    assert result["summary"]["total_dependencies"] == 0
    assert result["unresolved_imports"][0]["file"] == "main.py"


def test_missing_project_returns_error(tmp_path):
    project = tmp_path / "missing"

    result = map_project_dependencies(str(project))

    assert result["status"] == "ERROR"
