
from app.agent.patch_validator import validate_fix_proposal


SOURCE_CODE = """\
def calculate_total(price, quantity):
    return price + quantity
"""


def make_proposal():
    return {
        "status": "READY",
        "summary": "Fix numeric addition.",
        "root_cause": "A string is added to a float.",
        "changes": [
            {
                "file_path": "app/orders.py",
                "change_summary": "Convert quantity to float.",
                "original_code": (
                    "def calculate_total(price, quantity):\n"
                    "    return price + quantity"
                ),
                "proposed_code": (
                    "def calculate_total(price, quantity):\n"
                    "    return price + float(quantity)"
                ),
                "evidence": ["return price + quantity"],
                "expected_result": "Numeric values can be added.",
                "risk": "Invalid strings can raise ValueError.",
            }
        ],
        "expected_behavior": "Order total is calculated correctly.",
        "suggested_tests": ["Test numeric string quantity."],
        "limitations": ["The fix has not been tested."],
    }


def create_project(tmp_path):
    project = tmp_path / "sample_project"
    source_dir = project / "app"
    source_dir.mkdir(parents=True)

    source_file = source_dir / "orders.py"
    source_file.write_text(SOURCE_CODE, encoding="utf-8")

    return project, source_file


def test_valid_proposal_matches_source(tmp_path):
    project, _ = create_project(tmp_path)

    result = validate_fix_proposal(
        str(project),
        make_proposal(),
    )

    assert result["status"] == "VALID"
    assert len(result["validated_changes"]) == 1
    assert result["errors"] == []


def test_missing_file_is_rejected(tmp_path):
    project, _ = create_project(tmp_path)
    proposal = make_proposal()
    proposal["changes"][0]["file_path"] = "app/missing.py"

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"
    assert result["validated_changes"] == []


def test_original_code_mismatch_is_rejected(tmp_path):
    project, _ = create_project(tmp_path)
    proposal = make_proposal()
    proposal["changes"][0]["original_code"] = "print('wrong')"

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"
    assert result["validated_changes"] == []


def test_ambiguous_original_code_is_rejected(tmp_path):
    project, source_file = create_project(tmp_path)
    source_file.write_text(
        "value = 1\nvalue = 1\n",
        encoding="utf-8",
    )

    proposal = make_proposal()
    proposal["changes"][0]["original_code"] = "value = 1"

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"
    assert result["validated_changes"] == []


def test_parent_directory_traversal_is_rejected(tmp_path):
    project, _ = create_project(tmp_path)
    proposal = make_proposal()
    proposal["changes"][0]["file_path"] = "../outside.py"

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"


def test_absolute_path_is_rejected(tmp_path):
    project, _ = create_project(tmp_path)
    proposal = make_proposal()
    proposal["changes"][0]["file_path"] = "C:/outside.py"

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"


def test_sensitive_file_is_rejected(tmp_path):
    project, _ = create_project(tmp_path)
    (project / ".env").write_text(
        "SECRET=value\n",
        encoding="utf-8",
    )

    proposal = make_proposal()
    proposal["changes"][0]["file_path"] = ".env"
    proposal["changes"][0]["original_code"] = "SECRET=value"

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"


def test_unchanged_proposed_code_is_rejected(tmp_path):
    project, _ = create_project(tmp_path)
    proposal = make_proposal()
    proposal["changes"][0]["proposed_code"] = (
        proposal["changes"][0]["original_code"]
    )

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INVALID"


def test_insufficient_proposal_is_not_validated(tmp_path):
    project, _ = create_project(tmp_path)
    proposal = make_proposal()
    proposal["status"] = "INSUFFICIENT_EVIDENCE"
    proposal["changes"] = []

    result = validate_fix_proposal(str(project), proposal)

    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["validated_changes"] == []


def test_validation_does_not_modify_source_file(tmp_path):
    project, source_file = create_project(tmp_path)
    original_content = source_file.read_text(encoding="utf-8")

    validate_fix_proposal(str(project), make_proposal())

    assert source_file.read_text(encoding="utf-8") == original_content
