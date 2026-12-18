"""Pruebas del caso de uso `mark_offer_decision` con un estado doble."""

from __future__ import annotations

import pytest

from job_helper.application.mark_offer_decision import (
    MarkOfferDecisionCommand,
    mark_offer_decision,
)
from job_helper.domain.offer_state import OfferState
from job_helper.shared.errors import DomainError


class FakeStates:
    def __init__(self) -> None:
        self.marks: list[tuple[str, OfferState]] = []

    def load_known_ids(self) -> frozenset[str]:
        return frozenset()

    def load_pending_ids(self) -> frozenset[str]:
        return frozenset()

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        self.marks.append((linkedin_id, state))

    def mark_rejected(self, linkedin_id: str) -> None:
        self.mark_state(linkedin_id, OfferState.RECHAZADO)

    def mark_applied(self, linkedin_id: str) -> None:
        self.mark_state(linkedin_id, OfferState.APLICADO)


@pytest.mark.parametrize(
    ("decision", "state"),
    [
        ("rechazado", OfferState.RECHAZADO),
        ("aplicado", OfferState.APLICADO),
        ("pendiente", OfferState.PENDIENTE),
    ],
)
def test_marks_each_decision(decision: str, state: OfferState) -> None:
    states = FakeStates()
    mark = mark_offer_decision(states=states)

    result = mark(MarkOfferDecisionCommand(offer_id=" 4500000001 ", decision=decision))

    assert result is state
    assert states.marks == [("4500000001", state)]


@pytest.mark.parametrize(
    ("offer_id", "decision"),
    [("4500000001", "visto"), ("4500000001", "quizá"), ("../1", "aplicado")],
)
def test_invalid_input_writes_nothing(offer_id: str, decision: str) -> None:
    states = FakeStates()
    mark = mark_offer_decision(states=states)

    with pytest.raises(DomainError):
        mark(MarkOfferDecisionCommand(offer_id=offer_id, decision=decision))

    assert states.marks == []
