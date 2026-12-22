
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from app.agent.state import InvestigationState
from app.agent.workflow import build_workflow


def get_multiline_traceback() -> str:
    """Collect a multiline traceback until the user enters END."""

    print("\nPaste the traceback below.")
    print("Enter END on a separate line when finished.")
    print("If you do not have a traceback, just enter END.")

    lines = []

    while True:
        try:
            line = input()
        except EOFError:
            break

        if line.strip().upper() == "END":
            break

        lines.append(line)

    return "\n".join(lines).strip()


def display_interrupt(payload: dict) -> None:
    """Display the information associated with a workflow interruption."""

    print("\n" + "=" * 65)
    print(payload.get("message", "Approval required."))
    print("=" * 65)

    # Investigation report approval
    if "report" in payload:
        print("\nINVESTIGATION REPORT")
        print("-" * 65)
        print(payload.get("report", ""))

    # Fix proposal approval
    if "changes" in payload:
        print("\nFIX PROPOSAL")
        print("-" * 65)

        print(f"\nSummary:\n{payload.get('summary', '')}")
        print(f"\nRoot cause:\n{payload.get('root_cause', '')}")

        changes = payload.get("changes", [])

        for index, change in enumerate(changes, start=1):
            print(f"\n{'-' * 65}")
            print(f"CHANGE {index}")
            print("-" * 65)

            print(f"File: {change.get('file_path', '')}")
            print(
                f"Description: "
                f"{change.get('change_summary', '')}"
            )

            print(
                f"\nOriginal code:\n"
                f"{change.get('original_code', '')}"
            )

            print(
                f"\nProposed code:\n"
                f"{change.get('proposed_code', '')}"
            )

            print(
                f"\nEvidence:\n"
                f"{change.get('evidence', [])}"
            )

            print(
                f"\nExpected result:\n"
                f"{change.get('expected_result', '')}"
            )

            print(f"\nRisk:\n{change.get('risk', '')}")

        print(
            "\nExpected behavior:\n"
            f"{payload.get('expected_behavior', '')}"
        )

        print(
            "\nValidation status: "
            f"{payload.get('validation_status', 'UNKNOWN')}"
        )

        limitations = payload.get("limitations", [])

        if limitations:
            print("\nLimitations:")
            for limitation in limitations:
                print(f"- {limitation}")

    print("\n" + "=" * 65)


def ask_approval(question: str) -> bool:
    """Accept only an explicit yes or no response."""

    while True:
        decision = input(
            f"\n{question} (yes/no): "
        ).strip().lower()

        if decision in {"yes", "y"}:
            return True

        if decision in {"no", "n"}:
            return False

        print("Invalid input. Please enter yes or no.")


def handle_interruptions(result: dict, workflow, config: dict) -> dict:
    """Handle all human approval interruptions in the workflow."""

    while result.get("__interrupt__"):

        interruptions = result["__interrupt__"]

        # The workflow pauses at an interrupt node.
        # Handle the first pending interruption.
        interruption = interruptions[0]

        payload = getattr(interruption, "value", interruption)

        if not isinstance(payload, dict):
            payload = {
                "message": str(payload),
                "question": "Do you approve this action?",
            }

        display_interrupt(payload)

        question = payload.get(
            "question",
            "Do you approve this action?",
        )

        approved = ask_approval(question)

        # Resume the existing workflow with the same thread ID.
        result = workflow.invoke(
            Command(resume=approved),
            config=config,
        )

    return result


def display_final_report(result: dict) -> None:
    """Display the final investigation and verification report."""

    print("\n\n" + "=" * 65)
    print("ROOTCAUSE AI - FINAL REPORT")
    print("=" * 65)

    report = result.get("final_report")

    if report:
        print(report)
    else:
        print("No final report was generated.")

    print("\n" + "-" * 65)
    print("WORKFLOW SUMMARY")
    print("-" * 65)

    print(
        "Investigation attempts:",
        result.get("attempt_count", 0),
    )

    print(
        "Evidence sufficient:",
        result.get("is_sufficient", False),
    )

    print(
        "Fix proposal status:",
        result.get("fix_proposal_status", "NOT_GENERATED"),
    )

    print(
        "Fix validation status:",
        result.get("fix_validation_status", "NOT_VALIDATED"),
    )

    print(
        "Fix approved:",
        result.get("fix_approved", False),
    )

    print(
        "Workspace status:",
        result.get("workspace_status", "NOT_CREATED"),
    )

    print(
        "Patch application status:",
        result.get("patch_application_status", "NOT_APPLIED"),
    )

    print(
        "Test status:",
        result.get("test_status", "NOT_RUN"),
    )

    print(
        "Verification status:",
        result.get("verification_status", "NOT_VERIFIED"),
    )

    print("=" * 65)


def main() -> None:
    print("\n" + "=" * 65)
    print("WELCOME TO ROOTCAUSE AI")
    print("Agentic AI-Powered Debugging Assistant")
    print("=" * 65)

    # 1. Get project directory
    while True:
        project_input = input(
            "\nEnter the project directory path: "
        ).strip().strip('"')

        project_path = Path(project_input).expanduser().resolve()

        if project_path.is_dir():
            break

        print("Invalid directory. Please enter a valid project path.")

    # 2. Get bug description
    bug_report = input(
        "\nDescribe the bug you want to investigate:\n"
    ).strip()

    if not bug_report:
        print("Bug description cannot be empty.")
        return

    # 3. Get traceback
    traceback_text = get_multiline_traceback()

    # 4. Initialize workflow state
    initial_state: InvestigationState = {
        "project_root": str(project_path),
        "bug_report": bug_report,
        "traceback_text": traceback_text,
        "investigation_plan": [],
        "investigation_history": [],
        "attempt_count": 0,
        "max_attempts": 3,
        "evaluation_notes": "",
        "is_sufficient": False,
    }

    # 5. Build workflow
    workflow = build_workflow()

    # 6. Create a unique thread ID for this investigation
    thread_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": thread_id,
        },
        "recursion_limit": 50,
    }

    print("\nStarting investigation...")
    print("Please wait while RootCause AI analyzes your project.")

    # 7. Execute workflow
    result = workflow.invoke(
        initial_state,
        config=config,
    )

    # 8. Handle both report and fix approval interruptions
    result = handle_interruptions(
        result=result,
        workflow=workflow,
        config=config,
    )

    # 9. Display final report
    display_final_report(result)


if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")

    except Exception as error:
        print(f"\nAn unexpected error occurred: {error}")
        raise
