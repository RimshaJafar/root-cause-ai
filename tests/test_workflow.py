
import uuid

from langgraph.types import Command

import app.agent.workflow as workflow_module


# --------------------------------------------------
# Routing unit tests
# --------------------------------------------------

def test_route_to_finalizer_when_evidence_is_sufficient():

    state = {
        "is_sufficient": True,
        "attempt_count": 1,
        "max_attempts": 3,
    }

    assert (
        workflow_module.route_after_evaluation(state)
        == "finalize"
    )


def test_route_to_investigator_when_evidence_is_insufficient():

    state = {
        "is_sufficient": False,
        "attempt_count": 1,
        "max_attempts": 3,
    }

    assert (
        workflow_module.route_after_evaluation(state)
        == "investigate"
    )


def test_route_to_finalizer_when_max_attempts_are_reached():

    state = {
        "is_sufficient": False,
        "attempt_count": 3,
        "max_attempts": 3,
    }

    assert (
        workflow_module.route_after_evaluation(state)
        == "finalize"
    )


def test_route_to_finalizer_when_attempts_exceed_limit():

    state = {
        "is_sufficient": False,
        "attempt_count": 4,
        "max_attempts": 3,
    }

    assert (
        workflow_module.route_after_evaluation(state)
        == "finalize"
    )


# --------------------------------------------------
# Report approval routing tests
# --------------------------------------------------

def test_report_approval_routes_to_fix_when_approved_and_sufficient():

    state = {
        "approved": True,
        "is_sufficient": True,
    }

    assert (
        workflow_module.route_after_report_approval(state)
        == "generate_fix"
    )


def test_report_rejection_stops_workflow():

    state = {
        "approved": False,
        "is_sufficient": True,
    }

    assert (
        workflow_module.route_after_report_approval(state)
        == "end"
    )


def test_insufficient_evidence_stops_fix_generation():

    state = {
        "approved": True,
        "is_sufficient": False,
    }

    assert (
        workflow_module.route_after_report_approval(state)
        == "end"
    )


# --------------------------------------------------
# Mock workflow nodes
# --------------------------------------------------

def setup_mock_nodes(monkeypatch, evaluator):

    def fake_planner(state):

        return {
            "investigation_plan": [
                "Inspect relevant source code.",
                "Analyze traceback.",
                "Identify root cause.",
            ],
            "attempt_count": 0,
            "investigation_history": [],
        }

    def fake_investigator(state):

        attempt = state.get("attempt_count", 0) + 1

        history = list(
            state.get("investigation_history", [])
        )

        history.append(
            f"Mock investigation attempt {attempt}"
        )

        return {
            "attempt_count": attempt,
            "investigation_history": history,
            "current_findings": (
                f"Findings from attempt {attempt}"
            ),
        }

    def fake_finalizer(state):

        return {
            "final_report": "Mock final investigation report."
        }

    # --------------------------------------------------
    # Mock Milestone 4 nodes
    # --------------------------------------------------

    def fake_fix_proposal(state):

        return {
            "fix_proposal_status": "INSUFFICIENT_EVIDENCE",
            "fix_proposal": {
                "status": "INSUFFICIENT_EVIDENCE",
                "summary": "Mock proposal.",
                "root_cause": "Mock root cause.",
                "changes": [],
                "expected_behavior": "No changes proposed.",
                "suggested_tests": [],
                "limitations": [
                    "Mock proposal for workflow testing."
                ],
            },
        }

    def fake_validate_fix(state):

        return {
            "fix_validation_status": "INSUFFICIENT_EVIDENCE",
            "fix_validation_errors": [],
            "patch_application_status": "REJECTED",
        }

    def fake_evaluate_fix(state):

        return {
            "verification_status": "REJECTED",
            "verification_summary": "No fix was proposed.",
            "is_verified": False,
        }

    def fake_verification_report(state):

        return {
            "final_report": (
                state.get("final_report", "")
                + "\nMock verification report."
            ),
        }

    # --------------------------------------------------
    # Register mocks
    # --------------------------------------------------

    monkeypatch.setattr(
        workflow_module,
        "plan_investigation",
        fake_planner,
    )

    monkeypatch.setattr(
        workflow_module,
        "investigate",
        fake_investigator,
    )

    monkeypatch.setattr(
        workflow_module,
        "evaluate_evidence",
        evaluator,
    )

    monkeypatch.setattr(
        workflow_module,
        "generate_final_report",
        fake_finalizer,
    )

    monkeypatch.setattr(
        workflow_module,
        "generate_fix_proposal_node",
        fake_fix_proposal,
    )

    monkeypatch.setattr(
        workflow_module,
        "validate_fix_proposal_node",
        fake_validate_fix,
    )

    monkeypatch.setattr(
        workflow_module,
        "evaluate_fix_node",
        fake_evaluate_fix,
    )

    monkeypatch.setattr(
        workflow_module,
        "generate_verification_report_node",
        fake_verification_report,
    )


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def create_initial_state(max_attempts=3):

    return {
        "project_root": "sample-project",
        "bug_report": "Sample bug",
        "traceback_text": "Sample traceback",
        "investigation_plan": [],
        "investigation_history": [],
        "attempt_count": 0,
        "max_attempts": max_attempts,
        "is_sufficient": False,
        "approved": False,
    }


def create_config():

    return {
        "configurable": {
            "thread_id": str(uuid.uuid4()),
        },
        "recursion_limit": 30,
    }


# --------------------------------------------------
# Full workflow tests
# --------------------------------------------------

def test_workflow_retries_until_evidence_is_sufficient(
    monkeypatch,
):

    def fake_evaluator(state):

        sufficient = state["attempt_count"] >= 2

        return {
            "is_sufficient": sufficient,
            "evaluation_notes": (
                "Evidence sufficient."
                if sufficient
                else "More investigation required."
            ),
        }

    setup_mock_nodes(
        monkeypatch,
        fake_evaluator,
    )

    workflow = workflow_module.build_workflow()

    config = create_config()

    result = workflow.invoke(
        create_initial_state(),
        config=config,
    )

    # The workflow should perform two attempts.
    assert result["attempt_count"] == 2

    # The investigation report should be generated.
    assert (
        result["final_report"]
        == "Mock final investigation report."
    )

    # The workflow should pause for report approval.
    assert result.get("__interrupt__")

    # Resume with report approval.
    result = workflow.invoke(
        Command(resume=True),
        config=config,
    )

    assert result["approved"] is True

    # The workflow should continue into fix proposal generation.
    assert (
        result["fix_proposal_status"]
        == "INSUFFICIENT_EVIDENCE"
    )

    # It should finish with verification information.
    assert "Mock verification report." in result["final_report"]


def test_workflow_stops_at_maximum_attempts(
    monkeypatch,
):

    def fake_evaluator(state):

        return {
            "is_sufficient": False,
            "evaluation_notes": "Evidence is insufficient.",
        }

    setup_mock_nodes(
        monkeypatch,
        fake_evaluator,
    )

    workflow = workflow_module.build_workflow()

    config = create_config()

    result = workflow.invoke(
        create_initial_state(max_attempts=3),
        config=config,
    )

    # It must not exceed three attempts.
    assert result["attempt_count"] == 3

    # It should still generate an investigation report.
    assert result["final_report"]

    # The workflow should pause for report approval.
    assert result.get("__interrupt__")


def test_workflow_handles_human_rejection(
    monkeypatch,
):

    def fake_evaluator(state):

        return {
            "is_sufficient": True,
            "evaluation_notes": "Evidence is sufficient.",
        }

    setup_mock_nodes(
        monkeypatch,
        fake_evaluator,
    )

    workflow = workflow_module.build_workflow()

    config = create_config()

    result = workflow.invoke(
        create_initial_state(),
        config=config,
    )

    assert result.get("__interrupt__")

    # Resume with report rejection.
    result = workflow.invoke(
        Command(resume=False),
        config=config,
    )

    assert result["approved"] is False
    assert result["attempt_count"] == 1

    # A rejected report must not generate a fix proposal.
    assert "fix_proposal_status" not in result



def test_workflow_completes_successful_fix_approval_path(monkeypatch):
    def fake_evaluator(state):
        return {
            "is_sufficient": True,
            "evaluation_notes": "Evidence is sufficient.",
        }

    setup_mock_nodes(monkeypatch, fake_evaluator)

    monkeypatch.setattr(
        workflow_module,
        "generate_fix_proposal_node",
        lambda state: {
            "fix_proposal_status": "READY",
            "fix_proposal": {
                "status": "READY",
                "summary": "Fix the calculation.",
                "root_cause": "Incorrect calculation operator.",
                "changes": [{"file": "app.py"}],
                "expected_behavior": "Correct calculation.",
                "suggested_tests": ["test_calculation"],
                "limitations": [],
            },
        },
    )

    monkeypatch.setattr(
        workflow_module,
        "validate_fix_proposal_node",
        lambda state: {
            "fix_validation_status": "VALID",
            "fix_validation_errors": [],
            "patch_application_status": "NOT_ATTEMPTED",
        },
    )

    monkeypatch.setattr(
        workflow_module,
        "create_workspace_node",
        lambda state: {
            "workspace_status": "CREATED",
            "workspace_path": "mock-workspace",
        },
    )

    monkeypatch.setattr(
        workflow_module,
        "apply_patch_node",
        lambda state: {
            "patch_application_status": "APPLIED",
            "applied_files": ["app.py"],
            "patch_application_errors": [],
        },
    )

    monkeypatch.setattr(
        workflow_module,
        "run_tests_node",
        lambda state: {
            "test_status": "PASSED",
            "test_exit_code": 0,
            "test_output": "2 passed",
        },
    )

    monkeypatch.setattr(
        workflow_module,
        "evaluate_fix_node",
        lambda state: {
            "verification_status": "VERIFIED",
            "verification_summary": "The fix passed verification.",
            "is_verified": True,
        },
    )

    workflow = workflow_module.build_workflow()
    config = create_config()

    # First approval: approve the investigation report.
    result = workflow.invoke(
        create_initial_state(),
        config=config,
    )

    assert result.get("__interrupt__")

    # Resume and reach the second approval: approve the fix.
    result = workflow.invoke(
        Command(resume=True),
        config=config,
    )

    assert result.get("__interrupt__")

    # Resume the workflow after approving the proposed fix.
    result = workflow.invoke(
        Command(resume=True),
        config=config,
    )

    assert result["approved"] is True
    assert result["fix_approved"] is True
    assert result["fix_proposal_status"] == "READY"
    assert result["fix_validation_status"] == "VALID"
    assert result["workspace_status"] == "CREATED"
    assert result["patch_application_status"] == "APPLIED"
    assert result["applied_files"] == ["app.py"]
    assert result["test_status"] == "PASSED"
    assert result["test_exit_code"] == 0
    assert result["verification_status"] == "VERIFIED"
    assert result["is_verified"] is True
    assert "Mock verification report." in result["final_report"]