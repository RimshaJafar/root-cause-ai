
from app.agent import approval


def test_explicit_true_approves_report(monkeypatch):
    monkeypatch.setattr(
        approval,
        "interrupt",
        lambda payload: True,
    )

    result = approval.human_approval({
        "final_report": "Investigation report",
    })

    assert result["approved"] is True


def test_false_rejects_report(monkeypatch):
    monkeypatch.setattr(
        approval,
        "interrupt",
        lambda payload: False,
    )

    result = approval.human_approval({
        "final_report": "Investigation report",
    })

    assert result["approved"] is False


def test_string_yes_does_not_approve(monkeypatch):
    monkeypatch.setattr(
        approval,
        "interrupt",
        lambda payload: "yes",
    )

    result = approval.human_approval({
        "final_report": "Investigation report",
    })

    assert result["approved"] is False


def test_string_no_does_not_approve(monkeypatch):
    monkeypatch.setattr(
        approval,
        "interrupt",
        lambda payload: "no",
    )

    result = approval.human_approval({
        "final_report": "Investigation report",
    })

    assert result["approved"] is False
