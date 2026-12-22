
from app.tools.project_scanner import scan_project


def test_scans_project_files_and_languages(tmp_path):
    (tmp_path / "app").mkdir()

    (tmp_path / "app" / "main.py").write_text(
        "print('hello')",
        encoding="utf-8",
    )

    (tmp_path / "app" / "utils.js").write_text(
        "console.log('hello')",
        encoding="utf-8",
    )

    result = scan_project(str(tmp_path))

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_files"] == 2
    assert result["summary"]["total_directories"] == 1

    paths = [file["path"] for file in result["files"]]

    assert "app/main.py" in paths
    assert "app/utils.js" in paths

    assert result["summary"]["language_counts"]["Python"] == 1
    assert result["summary"]["language_counts"]["JavaScript"] == 1


def test_ignores_generated_directories(tmp_path):
    (tmp_path / ".venv").mkdir()
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "app").mkdir()

    (tmp_path / ".venv" / "ignored.py").write_text("pass")
    (tmp_path / "node_modules" / "ignored.js").write_text("test")
    (tmp_path / "__pycache__" / "ignored.pyc").write_text("data")
    (tmp_path / "app" / "main.py").write_text("print('hello')")

    result = scan_project(str(tmp_path))

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_files"] == 1
    assert result["files"][0]["path"] == "app/main.py"


def test_returns_error_for_missing_directory(tmp_path):
    missing_path = tmp_path / "missing"

    result = scan_project(str(missing_path))

    assert result["status"] == "ERROR"
    assert "does not exist" in result["error"]


def test_returns_error_for_file_path(tmp_path):
    file_path = tmp_path / "example.py"
    file_path.write_text("print('hello')")

    result = scan_project(str(file_path))

    assert result["status"] == "ERROR"
    assert "not a directory" in result["error"]


def test_respects_max_files_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"file_{index}.py").write_text("pass")

    result = scan_project(
        str(tmp_path),
        max_files=3,
    )

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_files"] == 3
    assert result["truncated"] is True


def test_returns_error_for_invalid_max_files(tmp_path):
    result = scan_project(
        str(tmp_path),
        max_files=0,
    )

    assert result["status"] == "ERROR"


def test_supports_custom_ignored_directories(tmp_path):
    (tmp_path / "generated").mkdir()
    (tmp_path / "source").mkdir()

    (tmp_path / "generated" / "output.py").write_text("pass")
    (tmp_path / "source" / "main.py").write_text("pass")

    result = scan_project(
        str(tmp_path),
        ignored_dirs={"generated"},
    )

    assert result["status"] == "SUCCESS"
    assert result["summary"]["total_files"] == 1
    assert result["files"][0]["path"] == "source/main.py"


def test_includes_unknown_file_extensions(tmp_path):
    (tmp_path / "data.xyz").write_text("sample")

    result = scan_project(str(tmp_path))

    assert result["status"] == "SUCCESS"
    assert result["files"][0]["language"] == "Unknown"
    assert result["summary"]["total_files"] == 1
