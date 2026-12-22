
from app.tools.code_parser import (
    parse_python_source,
    parse_python_file,
)


def test_extracts_imports():
    source = """
import os
import json as js
from pathlib import Path
from app.tools import registry
"""

    result = parse_python_source(source)

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_imports"] == 4
    assert result["imports"][0]["names"][0]["name"] == "os"
    assert result["imports"][1]["names"][0]["alias"] == "js"
    assert result["imports"][2]["module"] == "pathlib"
    assert result["imports"][3]["module"] == "app.tools"


def test_extracts_functions_and_arguments():
    source = """
def calculate(price, quantity, *args, discount=0, **kwargs):
    return price * quantity

async def fetch_data(url):
    return url
"""

    result = parse_python_source(source)

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_functions"] == 2

    function = result["functions"][0]

    assert function["name"] == "calculate"
    assert function["arguments"]["positional"] == [
        "price",
        "quantity",
    ]
    assert function["arguments"]["vararg"] == "args"
    assert function["arguments"]["keyword_only"] == ["discount"]
    assert function["arguments"]["kwarg"] == "kwargs"

    assert result["functions"][1]["is_async"] is True


def test_extracts_classes_and_methods():
    source = """
class OrderService(BaseService):
    def create_order(self, price):
        return price

    async def fetch_order(self, order_id):
        return order_id
"""

    result = parse_python_source(source)

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_classes"] == 1
    assert result["summary"]["total_methods"] == 2

    class_info = result["classes"][0]

    assert class_info["name"] == "OrderService"
    assert class_info["bases"] == ["BaseService"]
    assert class_info["methods"][0]["name"] == "create_order"
    assert class_info["methods"][1]["is_async"] is True


def test_extracts_decorators():
    source = """
@staticmethod
def calculate():
    pass

@property
class Example:
    pass
"""

    result = parse_python_source(source)

    assert result["functions"][0]["decorators"] == ["staticmethod"]
    assert result["classes"][0]["decorators"] == ["property"]


def test_extracts_relative_imports():
    source = "from ..tools.registry import build_tools"

    result = parse_python_source(source)

    imported = result["imports"][0]

    assert imported["module"] == "tools.registry"
    assert imported["level"] == 2
    assert imported["names"][0]["name"] == "build_tools"


def test_returns_syntax_error():
    source = """
def broken_function(
    print("missing closing parenthesis")
"""

    result = parse_python_source(source)

    assert result["status"] == "ERROR"
    assert result["error"]["type"] == "SyntaxError"
    assert result["error"]["line"] is not None


def test_empty_file_returns_empty_structure():
    result = parse_python_source("")

    assert result["status"] == "SUCCESS"
    assert result["imports"] == []
    assert result["functions"] == []
    assert result["classes"] == []
    assert result["summary"]["total_functions"] == 0


def test_parse_python_file(tmp_path):
    project = tmp_path / "sample_project"
    project.mkdir()

    source_file = project / "main.py"
    source_file.write_text(
        "def hello(name):\n    return name\n",
        encoding="utf-8",
    )

    result = parse_python_file(
        file_path="main.py",
        project_root=str(project),
    )

    assert result["status"] == "SUCCESS"
    assert result["file_path"] == "main.py"
    assert result["functions"][0]["name"] == "hello"


def test_rejects_file_outside_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    outside_file = tmp_path / "outside.py"
    outside_file.write_text("x = 1", encoding="utf-8")

    result = parse_python_file(
        file_path=str(outside_file),
        project_root=str(project),
    )

    assert result["status"] == "ERROR"
    assert "outside" in result["error"].lower()


def test_rejects_non_python_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    source_file = project / "notes.txt"
    source_file.write_text("hello", encoding="utf-8")

    result = parse_python_file(
        file_path="notes.txt",
        project_root=str(project),
    )

    assert result["status"] == "ERROR"
    assert "Python" in result["error"]


def test_rejects_file_above_size_limit(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    source_file = project / "large.py"
    source_file.write_text("x = 123456789", encoding="utf-8")

    result = parse_python_file(
        file_path="large.py",
        project_root=str(project),
        max_file_size_bytes=5,
    )

    assert result["status"] == "ERROR"
    assert "size" in result["error"].lower()


def test_rejects_zero_size_limit(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    source_file = project / "main.py"
    source_file.write_text("x = 1", encoding="utf-8")

    result = parse_python_file(
        file_path="main.py",
        project_root=str(project),
        max_file_size_bytes=0,
    )

    assert result["status"] == "ERROR"
    assert "greater than zero" in result["error"]
