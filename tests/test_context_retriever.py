
from app.tools.context_retriever import retrieve_relevant_context


def create_file(root, relative_path, content):
    file_path = root / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return file_path


def test_retrieves_function_matching_bug_description(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "orders.py",
        """
def create_order(price, quantity):
    return price + quantity

def delete_order(order_id):
    return True
""",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="TypeError in create_order when adding price and quantity",
    )

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_selected"] > 0
    assert result["context"][0]["name"] == "create_order"


def test_prioritizes_function_at_traceback_line(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "orders.py",
        """
def create_order():
    return 1


def delete_order():
    return 2
""",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Unexpected error",
        traceback='File "orders.py", line 2, in create_order',
    )

    assert result["status"] == "SUCCESS"
    assert result["context"][0]["name"] == "create_order"


def test_extracts_traceback_file_and_line(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "main.py",
        "def run_app():\n    return True\n",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Application failed",
        traceback='File "main.py", line 2, in run_app',
    )

    locations = result["query"]["traceback_locations"]

    assert locations == [
        {
            "file": "main.py",
            "line": 2,
        }
    ]


def test_retrieves_related_dependency_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "main.py",
        "from services.order_service import create_order\n",
    )

    create_file(
        project,
        "services/__init__.py",
        "",
    )

    create_file(
        project,
        "services/order_service.py",
        """
def create_order():
    return calculate_total()
""",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Error in create_order",
        traceback='File "main.py", line 1, in <module>',
    )

    selected_files = result["summary"]["selected_files"]

    assert "main.py" in selected_files
    assert "services/order_service.py" in selected_files


def test_respects_max_results(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "main.py",
        """
def create_order():
    pass

def update_order():
    pass

def delete_order():
    pass
""",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="order function",
        max_results=1,
    )

    assert result["summary"]["total_selected"] <= 1


def test_rejects_missing_project(tmp_path):
    result = retrieve_relevant_context(
        project_root=str(tmp_path / "missing"),
        bug_description="Application error",
    )

    assert result["status"] == "ERROR"


def test_rejects_invalid_max_results(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Application error",
        max_results=0,
    )

    assert result["status"] == "ERROR"


def test_rejects_invalid_chunk_size(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Application error",
        max_chars_per_chunk=0,
    )

    assert result["status"] == "ERROR"


def test_returns_empty_context_for_unrelated_query(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "main.py",
        """
def calculate_total(price, quantity):
    return price * quantity
""",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Unrelated xyzproblem",
    )

    assert result["status"] == "SUCCESS"
    assert result["context"] == []


def test_handles_syntax_error_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    create_file(
        project,
        "broken.py",
        "def broken(:\n    pass",
    )

    result = retrieve_relevant_context(
        project_root=str(project),
        bug_description="Syntax error",
    )

    assert result["status"] == "SUCCESS"
    assert result["context"] == []
