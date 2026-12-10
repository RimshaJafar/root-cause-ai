
from pathlib import Path

from app.agent.patch_validator import validate_fix_proposal
from app.agent.workspace_manager import create_workspace
from app.agent.patch_applier import apply_validated_patches
from app.agent.verification_evaluator import evaluate_fix_verification
from app.tools.docker_test_runner import run_tests_in_docker


def test_real_fix_pipeline_with_docker(tmp_path):
    # 1. Create a sample project.
    project_root = tmp_path / "sample_project"
    project_root.mkdir()

    source_file = project_root / "calculator.py"
    source_file.write_text(
        "def calculate_total(price, quantity):\n"
        "    return price + quantity\n",
        encoding="utf-8",
    )

    tests_file = project_root / "test_calculator.py"
    tests_file.write_text(
        "from calculator import calculate_total\n\n"
        "def test_calculate_total():\n"
        "    assert calculate_total(10, 3) == 30\n",
        encoding="utf-8",
    )

    # 2. Create a deterministic fix proposal.

    proposal = {
    "status": "READY",
    "summary": "Correct the total calculation.",
    "root_cause": "The function adds price and quantity instead of multiplying them.",
    "changes": [
        {
            "file_path": "calculator.py",
            "change_summary": "Replace addition with multiplication.",
            "original_code": "return price + quantity",
            "proposed_code": "return price * quantity",
            "evidence": [
                "return price + quantity"
            ],
            "expected_result": "The function returns price multiplied by quantity.",
            "risk": "Low risk. Verify existing callers expect multiplication.",
        }
    ],
    "expected_behavior": "The function returns price multiplied by quantity.",
    "suggested_tests": ["test_calculate_total"],
    "limitations": [],
}
    
    # 3. Validate the proposal against the original source.
    validation = validate_fix_proposal(
        str(project_root),
        proposal,
    )

    assert validation["status"] == "VALID"

    # 4. Create an isolated workspace.
    workspace_root = tmp_path / "workspaces"

    workspace = create_workspace(
        str(project_root),
        str(workspace_root),
    )

    assert workspace["status"] == "CREATED"

    workspace_path = Path(workspace["workspace_path"])

    # 5. Apply the validated patch.
    patch_result = apply_validated_patches(
        str(workspace_path),
        proposal,
    )

    assert patch_result["status"] == "APPLIED"
    assert "calculator.py" in patch_result["applied_files"]

    # Original source must remain unchanged.
    assert "price + quantity" in source_file.read_text(encoding="utf-8")

    # Workspace must contain the patched source.
    patched_source = (
        workspace_path / "calculator.py"
    ).read_text(encoding="utf-8")

    assert "price * quantity" in patched_source

    # 6. Execute tests inside Docker.
    docker_result = run_tests_in_docker(
        str(workspace_path)
    )

    # 7. Evaluate the actual execution result.
    verification_state = {
        "fix_proposal_status": "READY",
        "patch_application_status": patch_result["status"],
        "test_status": docker_result["status"],
        "test_exit_code": docker_result["exit_code"],
    }

    verification = evaluate_fix_verification(
        verification_state
    )

    assert docker_result["status"] == "PASSED", docker_result
    assert docker_result["exit_code"] == 0

    assert verification["verification_status"] == "VERIFIED"
    assert verification["is_verified"] is True
