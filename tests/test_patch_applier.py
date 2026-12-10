
from pathlib import Path

from app.agent.patch_applier import apply_validated_patches


def make_proposal(original, proposed):
    return {
        "status": "READY",
        "summary": "Fix the calculation bug.",
        "root_cause": "Incorrect calculation.",
        "changes": [
            {
                "file_path": "app.py",
                "change_summary": "Correct calculation.",
                "original_code": original,
                "proposed_code": proposed,
                "evidence": ["Incorrect calculation."],
                "expected_result": "Correct total.",
                "risk": "LOW",
            }
        ],
        "expected_behavior": "Correct result.",
        "suggested_tests": ["Run pytest."],
        "limitations": [],
    }


def test_applies_patch_to_workspace(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    source = workspace / "app.py"
    source.write_text(
        "def calculate():\n    return 10 + 20\n",
        encoding="utf-8",
    )

    proposal = make_proposal(
        "return 10 + 20",
        "return 10 * 20",
    )

    result = apply_validated_patches(
        str(workspace),
        proposal,
    )

    assert result["status"] == "APPLIED"
    assert source.read_text(encoding="utf-8") == (
        "def calculate():\n    return 10 * 20\n"
    )


def test_rejects_invalid_proposal(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    source = workspace / "app.py"
    source.write_text("print('hello')", encoding="utf-8")

    proposal = make_proposal(
        "code that does not exist",
        "new code",
    )

    result = apply_validated_patches(
        str(workspace),
        proposal,
    )

    assert result["status"] == "REJECTED"
    assert source.read_text(encoding="utf-8") == "print('hello')"


def test_original_project_remains_unchanged(tmp_path):
    original = tmp_path / "original"
    workspace = tmp_path / "workspace"

    original.mkdir()
    workspace.mkdir()

    original_file = original / "app.py"
    workspace_file = workspace / "app.py"

    original_file.write_text("return 10 + 20", encoding="utf-8")
    workspace_file.write_text("return 10 + 20", encoding="utf-8")

    proposal = make_proposal(
        "return 10 + 20",
        "return 10 * 20",
    )

    result = apply_validated_patches(
        str(workspace),
        proposal,
    )

    assert result["status"] == "APPLIED"
    assert original_file.read_text(encoding="utf-8") == "return 10 + 20"
    assert workspace_file.read_text(encoding="utf-8") == "return 10 * 20"


def test_rejects_ambiguous_patch(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    source = workspace / "app.py"
    source.write_text(
        "return 10 + 20\nreturn 10 + 20",
        encoding="utf-8",
    )

    proposal = make_proposal(
        "return 10 + 20",
        "return 10 * 20",
    )

    result = apply_validated_patches(
        str(workspace),
        proposal,
    )

    assert result["status"] == "REJECTED"
    assert source.read_text(encoding="utf-8") == (
        "return 10 + 20\nreturn 10 + 20"
    )
