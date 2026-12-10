
def evaluate_fix_verification(state):
    proposal_status = state.get("fix_proposal_status")
    patch_status = state.get("patch_application_status")
    test_status = state.get("test_status")
    exit_code = state.get("test_exit_code")

    if proposal_status != "READY":
        return {
            "verification_status": "REJECTED",
            "is_verified": False,
            "verification_summary": "Fix proposal was not ready for verification.",
        }

    if patch_status == "REJECTED":
        return {
            "verification_status": "REJECTED",
            "is_verified": False,
            "verification_summary": "Fix proposal was rejected.",
        }

    if patch_status != "APPLIED":
        return {
            "verification_status": "INCONCLUSIVE",
            "is_verified": False,
            "verification_summary": "Patch was not successfully applied.",
        }

    if test_status == "PASSED" and type(exit_code) is int and exit_code == 0:
        return {
            "verification_status": "VERIFIED",
            "is_verified": True,
            "verification_summary": "All tests passed successfully after applying the fix.",
        }

    if test_status == "FAILED" and type(exit_code) is int and exit_code == 1:
        return {
            "verification_status": "FAILED",
            "is_verified": False,
            "verification_summary": "Tests ran successfully but failed after applying the fix.",
        }

    return {
        "verification_status": "INCONCLUSIVE",
        "is_verified": False,
        "verification_summary": (
            "Test results were incomplete, unreliable, or contradictory. "
            "The fix cannot be verified."
        ),
    }
