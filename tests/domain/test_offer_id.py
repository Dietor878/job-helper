"""Pruebas de `parse_offer_id`: solo el número de LinkedIn."""

from __future__ import annotations

import pytest

from job_helper.domain.offer_id import parse_offer_id
from job_helper.shared.errors import DomainError, Kind


@pytest.mark.parametrize(
    ("text", "expected"),
    [("4500674609", "4500674609"), ("  123 ", "123"), ("7", "7")],
)
def test_accepts_digits_and_strips_spaces(text: str, expected: str) -> None:
    assert parse_offer_id(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "   ", "id-1", "12a", "../1", "1/2", "１２３", "1" * 21, "12 34"],
)
def test_rejects_anything_but_ascii_digits(text: str) -> None:
    with pytest.raises(DomainError) as caught:
        parse_offer_id(text)

    assert caught.value.code == "offer.linkedin_id.invalid_offer_id"
    assert caught.value.kind is Kind.VALIDATION


def test_rejects_non_text() -> None:
    with pytest.raises(DomainError):
        parse_offer_id(4500674609)  # type: ignore[arg-type]
