
from langgraph.types import Command

from app.agent import workflow


def test_complete_workflow_pauses_and_resumes_at_both_approvals(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "plan_investigation",
        lambda state: {
            "investigation_plan": ["Inspect the failing function"],
        },
    )

    monkeypatch.setattr(
        workflow,
        "investigate",
        lambda state: {
            "investigation_history": ["Inspected the failing function"],
            "current_findings": "Found the root cause",
        },
    )

    monkeypatch.setattr(
        workflow,
        "evaluate_evidence",
        lambda state: {
            "is_sufficient": True,
            "attempt_count": 1,
        },
    )

    monkeypatch.setattr(
        workflow,
        "generate_final_report",
        lambda state: {
            "final_report": "The investigation found a type mismatch.",
        },
    )

    monkeypatch.setattr(
        workflow,
        "generate_fix_proposal_node",
        lambda state: {
            "fix_proposal_status": "READY",
            "fix_proposal": {
                "summary": "Correct the type mismatch",
                "changes": [],
            },
        },
    )

    monkeypatch.setattr(
        workflow,
        "validate_fix_proposal_node",
        lambda state: {
            "fix_validation_status": "VALID",
            "fix_validation_errors": [],
            "patch_application_status": "NOT_ATTEMPTED",
        },
    )

    monkeypatch.setattr(
        workflow,
        "create_workspace_node",
        lambda state: {
            "workspace_status": "CREATED",
            "workspace_path": "test-workspace",
        },
    )

    monkeypatch.setattr(
        workflow,
        "apply_patch_node",
        lambda state: {
            "patch_application_status": "APPLIED",
            "applied_files": ["app/example.py"],
            "patch_application_errors": [],
        },
    )

    monkeypatch.setattr(
        workflow,
        "run_tests_node",
        lambda state: {
            "test_status": "PASSED",
            "test_exit_code": 0,
            "test_output": "All tests passed",
        },
    )

    monkeypatch.setattr(
        workflow,
        "evaluate_fix_node",
        lambda state: {
            "verification_status": "VERIFIED",
            "verification_summary": "The fix passed verification.",
            "is_verified": True,
        },
    )

    monkeypatch.setattr(
        workflow,
        "generate_verification_report_node",
        lambda state: {
            "final_report": (
                state.get("final_report", "")
                + "\nFix verification: VERIFIED"
            ),
        },
    )

    graph = workflow.build_workflow()

    config = {
        "configurable": {
            "thread_id": "workflow-pause-resume-test",
        }
    }

    initial_state = {
        "project_root": "test-project",
        "bug_report": "A function fails because of a type mismatch.",
        "traceback_text": "TypeError: unsupported operand types",
        "attempt_count": 0,
        "max_attempts": 3,
    }

    # First pause: investigation report approval
    first_result = graph.invoke(initial_state, config=config)

    assert first_result.get("__interrupt__")
    assert first_result["final_report"] == (
        "The investigation found a type mismatch."
    )

    # Resume after approving the investigation report
    second_result = graph.invoke(
        Command(resume=True),
        config=config,
    )

    # Second pause: fix proposal approval
    assert second_result.get("__interrupt__")
    assert second_result["approved"] is True
    assert second_result["fix_proposal_status"] == "READY"

    # Resume after approving the fix
    final_result = graph.invoke(
        Command(resume=True),
        config=config,
    )

    assert not final_result.get("__interrupt__")
    assert final_result["fix_approved"] is True
    assert final_result["workspace_status"] == "CREATED"
    assert final_result["patch_application_status"] == "APPLIED"
    assert final_result["test_status"] == "PASSED"
    assert final_result["verification_status"] == "VERIFIED"
    assert final_result["is_verified"] is True
    assert "Fix verification: VERIFIED" in final_result["final_report"]
