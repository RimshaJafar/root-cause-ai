
import json

from app.agent import fix_proposal
from app.agent.fix_proposal import (
    FixProposal,
    ProposedChange,
    generate_fix_proposal,
)


def make_state():
    findings = """
Inspected app/orders.py.

Exact source:
def calculate_total(price, quantity):
    return price + quantity

The traceback reports:
TypeError: unsupported operand type(s) for +: 'float' and 'str'
"""

    return {
        "bug_report": "Order creation fails when quantity is a string.",
        "traceback_text": (
            "TypeError: unsupported operand type(s) for +: "
            "'float' and 'str'"
        ),
        "investigation_history": [findings],
        "current_findings": findings,
        "evaluation_notes": "DECISION: SUFFICIENT",
        "is_sufficient": True,
    }


def valid_response():
    return {
        "status": "READY",
        "summary": "Convert quantity to a numeric value.",
        "root_cause": "A string is added to a float.",
        "changes": [
            {
                "file_path": "app/orders.py",
                "change_summary": "Convert quantity before addition.",
                "original_code": (
                    "def calculate_total(price, quantity):\n"
                    "    return price + quantity"
                ),
                "proposed_code": (
                    "def calculate_total(price, quantity):\n"
                    "    return price + float(quantity)"
                ),
                "evidence": [
                    "return price + quantity",
                    "TypeError: unsupported operand type(s) for +: "
                    "'float' and 'str'",
                ],
                "expected_result": (
                    "Numeric inputs can be added without a type error."
                ),
                "risk": "Invalid numeric strings may still raise ValueError.",
            }
        ],
        "expected_behavior": "Valid numeric quantities are accepted.",
        "suggested_tests": ["Test with a numeric string quantity."],
        "limitations": ["The proposed change has not been tested."],
    }


class FakeResponse:
    def __init__(self, content):
        self.content = content


class FakeModel:
    def __init__(self, content):
        self.content = content

    def invoke(self, prompt):
        return FakeResponse(self.content)


def test_proposed_change_rejects_absolute_path():
    data = valid_response()
    data["changes"][0]["file_path"] = "D:/secret/orders.py"

    try:
        FixProposal.model_validate(data)
        assert False, "Expected absolute path to be rejected."
    except ValueError:
        pass


def test_proposed_change_rejects_parent_directory():
    data = valid_response()
    data["changes"][0]["file_path"] = "../outside.py"

    try:
        FixProposal.model_validate(data)
        assert False, "Expected parent path to be rejected."
    except ValueError:
        pass


def test_ready_proposal_requires_changes():
    data = valid_response()
    data["changes"] = []

    try:
        FixProposal.model_validate(data)
        assert False, "Expected empty READY proposal to be rejected."
    except ValueError:
        pass


def test_insufficient_proposal_cannot_contain_changes():
    data = valid_response()
    data["status"] = "INSUFFICIENT_EVIDENCE"

    try:
        FixProposal.model_validate(data)
        assert False, "Expected changes to be rejected."
    except ValueError:
        pass


def test_generate_fix_proposal_success(monkeypatch):
    response = json.dumps(valid_response())

    monkeypatch.setattr(
        fix_proposal,
        "get_model",
        lambda: FakeModel(response),
    )

    result = generate_fix_proposal(make_state())

    assert result["fix_proposal_status"] == "READY"
    assert len(result["fix_proposal"]["changes"]) == 1
    assert result["fix_proposal"]["changes"][0]["file_path"] == (
        "app/orders.py"
    )


def test_generate_fix_proposal_rejects_unsupported_evidence(monkeypatch):
    data = valid_response()
    data["changes"][0]["evidence"] = [
        "This evidence does not exist in the investigation."
    ]

    monkeypatch.setattr(
        fix_proposal,
        "get_model",
        lambda: FakeModel(json.dumps(data)),
    )

    result = generate_fix_proposal(make_state())

    assert result["fix_proposal_status"] == "INSUFFICIENT_EVIDENCE"
    assert result["fix_proposal"]["changes"] == []


def test_generate_fix_proposal_skips_insufficient_investigation(monkeypatch):
    monkeypatch.setattr(
        fix_proposal,
        "get_model",
        lambda: (_ for _ in ()).throw(
            AssertionError("Model should not be called.")
        ),
    )

    state = make_state()
    state["is_sufficient"] = False

    result = generate_fix_proposal(state)

    assert result["fix_proposal_status"] == "INSUFFICIENT_EVIDENCE"
    assert result["fix_proposal"]["changes"] == []


def test_generate_fix_proposal_handles_model_error(monkeypatch):
    monkeypatch.setattr(
        fix_proposal,
        "get_model",
        lambda: (_ for _ in ()).throw(RuntimeError("API unavailable")),
    )

    result = generate_fix_proposal(make_state())

    assert result["fix_proposal_status"] == "INSUFFICIENT_EVIDENCE"
    assert result["fix_proposal"]["changes"] == []
