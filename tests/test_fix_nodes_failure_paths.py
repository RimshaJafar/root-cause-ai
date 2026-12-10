
import pytest

from app.agent import fix_nodes


def test_invalid_proposal_does_not_reach_approval():
    result = fix_nodes.validate_fix_proposal_node({
        "project_root": "unused",
        "fix_proposal": {},
        "fix_proposal_status": "INSUFFICIENT_EVIDENCE",
    })

    assert result["fix_validation_status"] == "INVALID"
    assert result["patch_application_status"] == "REJECTED"

    state = {
        "fix_proposal_status": "INSUFFICIENT_EVIDENCE",
        **result,
    }

    assert fix_nodes.route_after_fix_validation(state) == "evaluate_fix"


def test_fix_approval_requires_explicit_true(monkeypatch):
    monkeypatch.setattr(
        fix_nodes,
        "interrupt",
        lambda payload: False,
    )

    result = fix_nodes.fix_approval({
        "fix_proposal": {"summary": "Test fix"},
        "fix_validation_status": "VALID",
    })

    assert result["fix_approved"] is False
    assert result["patch_application_status"] == "NOT_APPROVED"

    state = result.copy()

    assert fix_nodes.route_after_fix_approval(state) == "evaluate_fix"


def test_non_true_approval_is_rejected(monkeypatch):
    monkeypatch.setattr(
        fix_nodes,
        "interrupt",
        lambda payload: "yes",
    )

    result = fix_nodes.fix_approval({
        "fix_proposal": {"summary": "Test fix"},
        "fix_validation_status": "VALID",
    })

    assert result["fix_approved"] is False
    assert result["patch_application_status"] == "NOT_APPROVED"


def test_workspace_creation_failure_stops_pipeline(monkeypatch):
    monkeypatch.setattr(
        fix_nodes,
        "create_workspace",
        lambda *args: {
            "status": "FAILED",
            "error": "Simulated workspace failure",
        },
    )

    result = fix_nodes.create_workspace_node({
        "project_root": "unused",
        "workspace_root": "unused",
    })

    assert result["workspace_status"] == "FAILED"
    assert result["patch_application_status"] == "NOT_APPLIED"

    state = result.copy()

    assert fix_nodes.route_after_workspace(state) == "evaluate_fix"


def test_workspace_creation_exception_is_handled(monkeypatch):
    def raise_error(*args):
        raise OSError("Workspace unavailable")

    monkeypatch.setattr(
        fix_nodes,
        "create_workspace",
        raise_error,
    )

    result = fix_nodes.create_workspace_node({
        "project_root": "unused",
        "workspace_root": "unused",
    })

    assert result["workspace_status"] == "FAILED"
    assert result["patch_application_status"] == "NOT_APPLIED"
    assert "Workspace unavailable" in result["patch_application_errors"][0]


def test_patch_is_not_applied_without_approval(monkeypatch):
    def unexpected_call(*args):
        pytest.fail("Patch applier must not be called")

    monkeypatch.setattr(
        fix_nodes,
        "apply_validated_patches",
        unexpected_call,
    )

    result = fix_nodes.apply_patch_node({
        "fix_approved": False,
        "workspace_status": "CREATED",
        "workspace_path": "unused",
        "fix_proposal": {},
    })

    assert result["patch_application_status"] == "NOT_APPROVED"
    assert result["applied_files"] == []


def test_patch_is_not_applied_without_workspace(monkeypatch):
    def unexpected_call(*args):
        pytest.fail("Patch applier must not be called")

    monkeypatch.setattr(
        fix_nodes,
        "apply_validated_patches",
        unexpected_call,
    )

    result = fix_nodes.apply_patch_node({
        "fix_approved": True,
        "workspace_status": "FAILED",
        "workspace_path": "unused",
        "fix_proposal": {},
    })

    assert result["patch_application_status"] == "NOT_APPLIED"
    assert result["applied_files"] == []


def test_patch_application_failure_stops_docker(monkeypatch):
    monkeypatch.setattr(
        fix_nodes,
        "apply_validated_patches",
        lambda *args: {
            "status": "FAILED",
            "applied_files": [],
            "errors": ["Simulated patch failure"],
        },
    )

    result = fix_nodes.apply_patch_node({
        "fix_approved": True,
        "workspace_status": "CREATED",
        "workspace_path": "unused",
        "fix_proposal": {},
    })

    assert result["patch_application_status"] == "FAILED"
    assert fix_nodes.route_after_patch(result) == "evaluate_fix"

    def unexpected_call(*args):
        pytest.fail("Docker must not run after patch failure")

    monkeypatch.setattr(
        fix_nodes,
        "run_tests_in_docker",
        unexpected_call,
    )

    test_result = fix_nodes.run_tests_node({
        "patch_application_status": "FAILED",
        "workspace_path": "unused",
    })

    assert test_result["test_status"] == "ERROR"
    assert test_result["test_exit_code"] is None


def test_patch_application_exception_is_handled(monkeypatch):
    def raise_error(*args):
        raise OSError("Cannot write patch")

    monkeypatch.setattr(
        fix_nodes,
        "apply_validated_patches",
        raise_error,
    )

    result = fix_nodes.apply_patch_node({
        "fix_approved": True,
        "workspace_status": "CREATED",
        "workspace_path": "unused",
        "fix_proposal": {},
    })

    assert result["patch_application_status"] == "FAILED"
    assert "Cannot write patch" in result["patch_application_errors"][0]


@pytest.mark.parametrize(
    ("docker_result", "expected_status", "expected_exit_code"),
    [
        ({"status": "FAILED", "exit_code": 1, "output": "Tests failed"}, "FAILED", 1),
        ({"status": "TIMEOUT", "exit_code": None, "output": "Timed out"}, "TIMEOUT", None),
        ({"status": "ERROR", "exit_code": None, "output": "Docker error"}, "ERROR", None),
    ],
)
def test_docker_failure_results_are_preserved(
    monkeypatch,
    docker_result,
    expected_status,
    expected_exit_code,
):
    monkeypatch.setattr(
        fix_nodes,
        "run_tests_in_docker",
        lambda workspace: docker_result,
    )

    result = fix_nodes.run_tests_node({
        "patch_application_status": "APPLIED",
        "workspace_path": "unused",
    })

    assert result["test_status"] == expected_status
    assert result["test_exit_code"] == expected_exit_code


def test_docker_exception_is_handled(monkeypatch):
    def raise_error(*args):
        raise RuntimeError("Docker crashed")

    monkeypatch.setattr(
        fix_nodes,
        "run_tests_in_docker",
        raise_error,
    )

    result = fix_nodes.run_tests_node({
        "patch_application_status": "APPLIED",
        "workspace_path": "unused",
    })

    assert result["test_status"] == "ERROR"
    assert result["test_exit_code"] is None
    assert "Docker crashed" in result["test_output"]


@pytest.mark.parametrize(
    ("test_status", "exit_code", "expected"),
    [
        ("FAILED", 1, "FAILED"),
        ("TIMEOUT", None, "INCONCLUSIVE"),
        ("ERROR", None, "INCONCLUSIVE"),
        ("PASSED", 1, "INCONCLUSIVE"),
        ("FAILED", 0, "INCONCLUSIVE"),
    ],
)
def test_failed_or_unreliable_tests_never_verify_fix(
    test_status,
    exit_code,
    expected,
):
    result = fix_nodes.evaluate_fix_node({
        "fix_proposal_status": "READY",
        "patch_application_status": "APPLIED",
        "test_status": test_status,
        "test_exit_code": exit_code,
    })

    assert result["verification_status"] == expected
    assert result["is_verified"] is False


def test_evaluator_exception_is_handled(monkeypatch):
    def raise_error(state):
        raise RuntimeError("Evaluator crashed")

    monkeypatch.setattr(
        fix_nodes,
        "evaluate_fix_verification",
        raise_error,
    )

    result = fix_nodes.evaluate_fix_node({
        "fix_proposal_status": "READY",
        "patch_application_status": "APPLIED",
        "test_status": "PASSED",
        "test_exit_code": 0,
    })

    assert result["verification_status"] == "INCONCLUSIVE"
    assert result["is_verified"] is False
    assert "Evaluator crashed" in result["verification_summary"]
