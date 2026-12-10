
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.agent.state import InvestigationState

from app.agent.nodes import (
    plan_investigation,
    investigate,
    evaluate_evidence,
    generate_final_report,
)

from app.agent.approval import human_approval

from app.agent.fix_nodes import (
    generate_fix_proposal_node,
    validate_fix_proposal_node,
    route_after_fix_validation,
    fix_approval,
    route_after_fix_approval,
    create_workspace_node,
    route_after_workspace,
    apply_patch_node,
    route_after_patch,
    run_tests_node,
    evaluate_fix_node,
    generate_verification_report_node,
)


# --------------------------------------------------
# Milestone 3 — Investigation routing
# --------------------------------------------------

def route_after_evaluation(
    state: InvestigationState,
) -> str:

    if state.get("is_sufficient", False):
        return "finalize"

    if (
        state.get("attempt_count", 0)
        >= state.get("max_attempts", 3)
    ):
        return "finalize"

    return "investigate"


def route_after_report_approval(
    state: InvestigationState,
) -> str:
    """Continue only when the report is approved and evidence is sufficient."""

    if (
        state.get("approved") is True
        and state.get("is_sufficient") is True
    ):
        return "generate_fix"

    return "end"


# --------------------------------------------------
# Milestone 4 — Workflow construction
# --------------------------------------------------

def build_workflow():

    workflow = StateGraph(InvestigationState)

    # --------------------------------------------------
    # Investigation nodes
    # --------------------------------------------------

    workflow.add_node(
        "planner",
        plan_investigation,
    )

    workflow.add_node(
        "investigator",
        investigate,
    )

    workflow.add_node(
        "evaluator",
        evaluate_evidence,
    )

    workflow.add_node(
        "finalizer",
        generate_final_report,
    )

    workflow.add_node(
        "human_approval",
        human_approval,
    )

    # --------------------------------------------------
    # Fix proposal and verification nodes
    # --------------------------------------------------

    workflow.add_node(
        "generate_fix",
        generate_fix_proposal_node,
    )

    workflow.add_node(
        "validate_fix",
        validate_fix_proposal_node,
    )

    workflow.add_node(
        "fix_approval",
        fix_approval,
    )

    workflow.add_node(
        "create_workspace",
        create_workspace_node,
    )

    workflow.add_node(
        "apply_patch",
        apply_patch_node,
    )

    workflow.add_node(
        "run_tests",
        run_tests_node,
    )

    workflow.add_node(
        "evaluate_fix",
        evaluate_fix_node,
    )

    workflow.add_node(
        "verification_report",
        generate_verification_report_node,
    )

    # --------------------------------------------------
    # Initial investigation flow
    # --------------------------------------------------

    workflow.add_edge(
        START,
        "planner",
    )

    workflow.add_edge(
        "planner",
        "investigator",
    )

    workflow.add_edge(
        "investigator",
        "evaluator",
    )

    # --------------------------------------------------
    # Investigation retry routing
    # --------------------------------------------------

    workflow.add_conditional_edges(
        "evaluator",
        route_after_evaluation,
        {
            "investigate": "investigator",
            "finalize": "finalizer",
        },
    )

    # --------------------------------------------------
    # Investigation report approval
    # --------------------------------------------------

    workflow.add_edge(
        "finalizer",
        "human_approval",
    )

    workflow.add_conditional_edges(
        "human_approval",
        route_after_report_approval,
        {
            "generate_fix": "generate_fix",
            "end": END,
        },
    )

    # --------------------------------------------------
    # Generate and validate fix proposal
    # --------------------------------------------------

    workflow.add_edge(
        "generate_fix",
        "validate_fix",
    )

    workflow.add_conditional_edges(
        "validate_fix",
        route_after_fix_validation,
        {
            "approve_fix": "fix_approval",
            "evaluate_fix": "evaluate_fix",
        },
    )

    # --------------------------------------------------
    # Explicit approval before applying changes
    # --------------------------------------------------

    workflow.add_conditional_edges(
        "fix_approval",
        route_after_fix_approval,
        {
            "create_workspace": "create_workspace",
            "evaluate_fix": "evaluate_fix",
        },
    )

    # --------------------------------------------------
    # Create isolated workspace
    # --------------------------------------------------

    workflow.add_conditional_edges(
        "create_workspace",
        route_after_workspace,
        {
            "apply_patch": "apply_patch",
            "evaluate_fix": "evaluate_fix",
        },
    )

    # --------------------------------------------------
    # Apply validated patch
    # --------------------------------------------------

    workflow.add_conditional_edges(
        "apply_patch",
        route_after_patch,
        {
            "run_tests": "run_tests",
            "evaluate_fix": "evaluate_fix",
        },
    )

    # --------------------------------------------------
    # Execute tests and evaluate results
    # --------------------------------------------------

    workflow.add_edge(
        "run_tests",
        "evaluate_fix",
    )

    workflow.add_edge(
        "evaluate_fix",
        "verification_report",
    )

    workflow.add_edge(
        "verification_report",
        END,
    )

    # --------------------------------------------------
    # Checkpointing and compilation
    # --------------------------------------------------

    memory = MemorySaver()

    return workflow.compile(
        checkpointer=memory,
    )
