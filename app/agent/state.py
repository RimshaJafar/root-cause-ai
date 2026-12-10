
from typing import TypedDict


class InvestigationState(TypedDict, total=False):
    # User input
    project_root: str
    bug_report: str
    traceback_text: str

    # Planning
    investigation_plan: list[str]

    # Investigation
    investigation_history: list[str]
    current_findings: str

    # Evaluation and workflow control
    evaluation_notes: str
    attempt_count: int
    max_attempts: int
    is_sufficient: bool

    # Final report and approval
    final_report: str
    approved: bool

    # Fix proposal
    fix_proposal: dict
    fix_proposal_status: str

    # Fix validation and approval
    fix_validation_status: str
    fix_validation_errors: list[str]
    fix_approved: bool

    # Workspace
    workspace_root: str
    workspace_path: str
    workspace_status: str

    # Patch application
    patch_application_status: str
    applied_files: list[str]
    patch_application_errors: list[str]

    # Test execution
    test_status: str
    test_output: str
    test_exit_code: int

    # Fix verification
    verification_status: str
    verification_summary: str
    is_verified: bool
