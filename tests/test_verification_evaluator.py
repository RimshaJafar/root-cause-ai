import pytest

from app.agent.verification_evaluator import (
    evaluate_fix_verification,
)


def make_state(**overrides):
    state = {
        "fix_proposal_status": "READY",
        "patch_application_status": "APPLIED",
        "test_status": "PASSED",
        "test_exit_code": 0,
    }

    state.update(overrides)
    return state


def test_returns_verified_when_all_tests_pass():
    result = evaluate_fix_verification(make_state())

    assert result["verification_status"] == "VERIFIED"
    assert result["is_verified"] is True


def test_returns_failed_when_tests_fail():
    result = evaluate_fix_verification(
        make_state(
            test_status="FAILED",
            test_exit_code=1,
        )
    )

    assert result["verification_status"] == "FAILED"
    assert result["is_verified"] is False


def test_returns_rejected_when_proposal_is_not_ready():
    result = evaluate_fix_verification(
        make_state(fix_proposal_status="INSUFFICIENT_EVIDENCE")
    )

    assert result["verification_status"] == "REJECTED"
    assert result["is_verified"] is False


def test_returns_rejected_when_patch_is_rejected():
    result = evaluate_fix_verification(
        make_state(patch_application_status="REJECTED")
    )

    assert result["verification_status"] == "REJECTED"


def test_returns_inconclusive_when_patch_was_not_applied():
    result = evaluate_fix_verification(
        make_state(patch_application_status="FAILED")
    )

    assert result["verification_status"] == "INCONCLUSIVE"


def test_returns_inconclusive_when_docker_times_out():
    result = evaluate_fix_verification(
        make_state(
            test_status="TIMEOUT",
            test_exit_code=None,
        )
    )

    assert result["verification_status"] == "INCONCLUSIVE"


def test_returns_inconclusive_when_test_result_is_missing():
    result = evaluate_fix_verification(
        make_state(
            test_status=None,
            test_exit_code=None,
        )
    )

    assert result["verification_status"] == "INCONCLUSIVE"


def test_marks_passed_status_with_nonzero_exit_code_inconclusive():
    result = evaluate_fix_verification(
        make_state(
            test_status="PASSED",
            test_exit_code=1,
        )
    )

    assert result["verification_status"] == "INCONCLUSIVE"
    assert result["is_verified"] is False


def test_does_not_trust_zero_exit_code_without_passed_status():
    result = evaluate_fix_verification(
        make_state(
            test_status="ERROR",
            test_exit_code=0,
        )
    )

    assert result["verification_status"] == "INCONCLUSIVE"


def test_boolean_exit_code_is_not_accepted():
    result = evaluate_fix_verification(
        make_state(test_exit_code=True)
    )

    assert result["verification_status"] == "INCONCLUSIVE"