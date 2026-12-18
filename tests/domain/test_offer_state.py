"""Pruebas de OfferState: los cuatro estados y las decisiones de la persona."""

from __future__ import annotations

import pytest

from job_helper.domain.offer_state import DECISIONS, OfferState, parse_decision
from job_helper.shared.errors import DomainError, Kind


def test_has_exactly_four_states() -> None:
    assert [state.value for state in OfferState] == [
        "visto",
        "rechazado",
        "aplicado",
        "pendiente",
    ]


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("visto", OfferState.VISTO),
        ("rechazado", OfferState.RECHAZADO),
        ("aplicado", OfferState.APLICADO),
        ("pendiente", OfferState.PENDIENTE),
    ],
)
def test_each_state_is_built_from_its_text_value(text: str, state: OfferState) -> None:
    assert OfferState(text) is state


def test_members_compare_equal_to_their_text_value() -> None:
    assert OfferState.VISTO == "visto"
    assert str(OfferState.APLICADO) == "aplicado"


@pytest.mark.parametrize("text", ["Visto", "APLICADO", "descartado", ""])
def test_rejects_values_outside_the_four_states(text: str) -> None:
    with pytest.raises(ValueError):
        OfferState(text)


def test_decisions_are_the_three_states_the_person_marks() -> None:
    assert DECISIONS == (
        OfferState.RECHAZADO,
        OfferState.APLICADO,
        OfferState.PENDIENTE,
    )


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("rechazado", OfferState.RECHAZADO),
        (" Aplicado ", OfferState.APLICADO),
        ("PENDIENTE", OfferState.PENDIENTE),
    ],
)
def test_parse_decision_accepts_case_and_spaces(text: str, state: OfferState) -> None:
    assert parse_decision(text) is state


@pytest.mark.parametrize("text", ["visto", "descartado", "", "  "])
def test_parse_decision_rejects_other_values(text: str) -> None:
    with pytest.raises(DomainError) as caught:
        parse_decision(text)

    assert caught.value.code == "offer.decision.invalid_decision"
    assert caught.value.kind is Kind.VALIDATION
    assert "rechazado, aplicado o pendiente" in caught.value.message


def test_parse_decision_rejects_non_text() -> None:
    with pytest.raises(DomainError):
        parse_decision(None)  # type: ignore[arg-type]
