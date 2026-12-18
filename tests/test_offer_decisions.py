"""Pruebas de `mark_offer`, la entrada del notebook para marcar decisiones.

Usa un `offer-state.sqlite` real en `tmp_path`: no toca `data/` del proyecto.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import job_helper.bootstrap as bootstrap_package
from job_helper.bootstrap import offer_decisions
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore


def _pending_and_known(data_dir: Path) -> tuple[frozenset[str], frozenset[str]]:
    store = SqliteOfferStateStore(data_dir / "offer-state.sqlite")
    try:
        return store.load_pending_ids(), store.load_known_ids()
    finally:
        store.close()


def test_bootstrap_exporta_mark_offer() -> None:
    assert bootstrap_package.mark_offer is offer_decisions.mark_offer


@pytest.mark.parametrize("decision", ["rechazado", "aplicado", "pendiente"])
def test_guarda_la_decision(tmp_path: Path, decision: str) -> None:
    state = offer_decisions.mark_offer("4500000001", decision, data_dir=tmp_path)

    assert state == decision
    pending, known = _pending_and_known(tmp_path)
    assert known == frozenset({"4500000001"})
    assert pending == (
        frozenset({"4500000001"}) if decision == "pendiente" else frozenset()
    )


def test_decision_no_valida_no_escribe(tmp_path: Path) -> None:
    with pytest.raises(DailyShortlistError) as caught:
        offer_decisions.mark_offer("4500000001", "visto", data_dir=tmp_path)

    assert caught.value.message == (
        "La decisión debe ser rechazado, aplicado o pendiente."
    )
    assert _pending_and_known(tmp_path) == (frozenset(), frozenset())


def test_id_no_valido_no_escribe(tmp_path: Path) -> None:
    with pytest.raises(DailyShortlistError) as caught:
        offer_decisions.mark_offer("id-1", "aplicado", data_dir=tmp_path)

    assert "solo cifras" in caught.value.message
    assert _pending_and_known(tmp_path) == (frozenset(), frozenset())


def test_error_tecnico_sale_con_texto_generico(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "secreto-ficticio-del-estado"

    def broken(_store: object) -> object:
        def mark(_command: object) -> None:
            raise RuntimeError(secret)

        return mark

    monkeypatch.setattr(offer_decisions, "build_mark_offer_service", broken)

    with pytest.raises(DailyShortlistError) as caught:
        offer_decisions.mark_offer("4500000001", "aplicado", data_dir=tmp_path)

    assert secret not in caught.value.message
    assert caught.value.message == offer_decisions._GENERIC_MESSAGE
