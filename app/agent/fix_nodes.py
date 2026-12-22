
import tempfile
from pathlib import Path

from langgraph.types import interrupt

from app.agent import state
from app.agent.fix_proposal import generate_fix_proposal
from app.agent.patch_validator import validate_fix_proposal
from app.agent.workspace_manager import create_workspace
from app.agent.patch_applier import apply_validated_patches
from app.agent.verification_evaluator import evaluate_fix_verification
from app.agent.state import InvestigationState
from app.tools.docker_test_runner import run_tests_in_docker


def generate_fix_proposal_node(
    state: InvestigationState,
) -> dict:
    """Generate a structured fix proposal from investigation evidence."""

    try:
        return generate_fix_proposal(state)

    except Exception as error:
        return {
            "fix_proposal_status": "INSUFFICIENT_EVIDENCE",
            "fix_proposal": {
                "status": "INSUFFICIENT_EVIDENCE",
                "summary": "A fix proposal could not be generated.",
                "root_cause": "Proposal generation failed.",
                "changes": [],
                "expected_behavior": "No changes proposed.",
                "suggested_tests": [],
                "limitations": [str(error)],
            },
            
        }


def validate_fix_proposal_node(
    state: InvestigationState,
) -> dict:
    """Validate the proposal against the original project source."""

    proposal = state.get("fix_proposal", {})

    try:
        result = validate_fix_proposal(
            state["project_root"],
            proposal,
        )

        status = result.get("status", "INVALID")
        errors = result.get("errors", [])

        return {
            "fix_validation_status": status,
            "fix_validation_errors": errors,
            "patch_application_status": (
                "REJECTED" if status != "VALID" else "NOT_ATTEMPTED"
            ),
        }

    except Exception as error:
        return {
            "fix_validation_status": "INVALID",
            "fix_validation_errors": [str(error)],
            "patch_application_status": "REJECTED",
        }


def route_after_fix_validation(
    state: InvestigationState,
) -> str:
    """Only valid, evidence-supported proposals reach human approval."""

    if (
        state.get("fix_proposal_status") == "READY"
        and state.get("fix_validation_status") == "VALID"
    ):
        return "approve_fix"

    return "evaluate_fix"


def fix_approval(
    state: InvestigationState,
) -> dict:
    """Ask the user for explicit permission to apply the proposed fix."""

    proposal = state.get("fix_proposal", {})

    decision = interrupt(
        {
            "message": "Review the proposed code changes.",
            "summary": proposal.get("summary", ""),
            "root_cause": proposal.get("root_cause", ""),
            "changes": proposal.get("changes", []),
            "expected_behavior": proposal.get(
                "expected_behavior", ""
            ),
            "limitations": proposal.get("limitations", []),
            "validation_status": state.get(
                "fix_validation_status"
            ),
            "question": (
                "Do you approve applying these changes "
                "to a separate workspace?"
            ),
        }
    )

    approved = decision is True

    if not approved:
        return {
            "fix_approved": False,
            "patch_application_status": "NOT_APPROVED",
        }

    return {
        "fix_approved": True,
    }


def route_after_fix_approval(
    state: InvestigationState,
) -> str:
    if state.get("fix_approved") is True:
        return "create_workspace"

    return "evaluate_fix"


def create_workspace_node(
    state: InvestigationState,
) -> dict:
    """Create a separate project copy for patch application."""

    workspace_root = state.get("workspace_root")

    if not workspace_root:
        workspace_root = str(
            Path(tempfile.gettempdir())
            / "rootcause_ai_workspaces"
        )

    try:
        result = create_workspace(
            state["project_root"],
            workspace_root,
        )

        if result.get("status") != "CREATED":
            return {
                "workspace_status": result.get(
                    "status", "FAILED"
                ),
                "patch_application_status": "NOT_APPLIED",
                "patch_application_errors": [
                    result.get("error", "Workspace creation failed.")
                ],
            }

        return {
            "workspace_status": "CREATED",
            "workspace_path": result["workspace_path"],
        }

    except Exception as error:
        return {
            "workspace_status": "FAILED",
            "patch_application_status": "NOT_APPLIED",
            "patch_application_errors": [str(error)],
        }


def route_after_workspace(
    state: InvestigationState,
) -> str:
    if (
        state.get("workspace_status") == "CREATED"
        and state.get("workspace_path")
    ):
        return "apply_patch"

    return "evaluate_fix"


def apply_patch_node(
    state: InvestigationState,
) -> dict:
    """Apply the proposal only inside the isolated workspace."""

    if not state.get("fix_approved"):
        return {
            "patch_application_status": "NOT_APPROVED",
            "applied_files": [],
            "patch_application_errors": [
                "Explicit fix approval was not provided."
            ],
        }

    if state.get("workspace_status") != "CREATED":
        return {
            "patch_application_status": "NOT_APPLIED",
            "applied_files": [],
            "patch_application_errors": [
                "A valid isolated workspace was not created."
            ],
        }

    try:
        result = apply_validated_patches(
            state["workspace_path"],
            state["fix_proposal"],
        )

        return {
            "patch_application_status": result.get(
                "status", "FAILED"
            ),
            "applied_files": result.get(
                "applied_files", []
            ),
            "patch_application_errors": result.get(
                "errors", []
            ),
        }

    except Exception as error:
        return {
            "patch_application_status": "FAILED",
            "applied_files": [],
            "patch_application_errors": [str(error)],
        }


def route_after_patch(
    state: InvestigationState,
) -> str:
    if state.get("patch_application_status") == "APPLIED":
        return "run_tests"

    return "evaluate_fix"


def run_tests_node(
    state: InvestigationState,
) -> dict:
    """Run the test suite against the patched workspace in Docker."""

    if state.get("patch_application_status") != "APPLIED":
        return {
            "test_status": "ERROR",
            "test_exit_code": None,
            "test_output": (
                "Tests were not executed because the patch "
                "was not successfully applied."
            ),
        }

    try:
        result = run_tests_in_docker(
            state["workspace_path"]
        )

        return {
            "test_status": result.get("status", "ERROR"),
            "test_exit_code": result.get("exit_code"),
            "test_output": result.get("output", ""),
        }

    except Exception as error:
        return {
            "test_status": "ERROR",
            "test_exit_code": None,
            "test_output": str(error),
        }


def evaluate_fix_node(
    state: InvestigationState,
) -> dict:
    """Evaluate whether the proposed fix passed verification."""

    try:
        return evaluate_fix_verification(state)

    except Exception as error:
        return {
            "verification_status": "INCONCLUSIVE",
            "verification_summary": (
                f"Fix verification could not be completed: {error}"
            ),
            "is_verified": False,
        }


def generate_verification_report_node(
    state: InvestigationState,
) -> dict:
    """Append actual patch and test results to the investigation report."""

    report = state.get("final_report", "")

    verification_status = state.get(
        "verification_status",
        "INCONCLUSIVE",
    )

    summary = state.get(
        "verification_summary",
        "No verification summary available.",
    )

    applied_files = state.get("applied_files", [])
    errors = state.get("patch_application_errors", [])
    test_output = state.get("test_output", "")
    patch_status = state.get(
    "patch_application_status",
    "NOT_APPLIED",
)    

    section = f"""

## Fix Proposal and Verification

**Proposal status:** {state.get("fix_proposal_status", "UNKNOWN")}

**Validation status:** {state.get("fix_validation_status", "UNKNOWN")}

**Fix approved:** {state.get("fix_approved", False)}

**Workspace status:** {state.get("workspace_status", "NOT_CREATED")}

**Patch application status:** {
    state.get("patch_application_status", "NOT_APPLIED")
}

**Verification status:** {verification_status}

**Verification summary:**
{summary}

**Files changed in the isolated workspace:**
"""

    if applied_files:
        section += "\n" + "\n".join(
            f"- `{file_path}`"
            for file_path in applied_files
        )
    else:
        section += "\n- No files were changed."

    section += f"""

**Test status:** {state.get("test_status", "NOT_RUN")}

**Test exit code:** {state.get("test_exit_code")}

**Test output:**
```text
{test_output[:12000] if test_output else "No test output available."}
```
"""

    if errors:
        section += "\n**Patch/workspace errors:**\n"
        section += "\n".join(f"- {error}" for error in errors)

    section += """

**Important:** Changes were applied only to the isolated workspace.
The original project was not modified by this workflow.
"""

    return {
        "final_report": report + section,
    }
