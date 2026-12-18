"""Pruebas del caso de uso de borrado manual de ofertas (TASK-05, Ronda 2).

Usa un doble del puerto `SemanticMemory` que aplica el corte sobre `saved_at` en
memoria, y el reloj se fija con `clock`. Todos los datos son ficticios.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from job_helper.application.purge_old_offers import (
    OFFER_BLOCK_AFTER,
    PurgeOldOffersCommand,
    PurgeOldOffersResult,
    block_from_cutoff,
    delete_before_cutoff,
    purge_old_offers,
)
from job_helper.application.semantic_memory import OfferMemory

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


class FakeSemanticMemory:
    """Doble del puerto: guarda ofertas con `saved_at` y registra cada corte recibido.

    El perfil no está en `offers`; cualquier llamada a `remember_profile` queda
    registrada para comprobar que el borrado no la hace.
    """

    def __init__(self, offers: dict[str, datetime | None]) -> None:
        self.offers = dict(offers)
        self.cutoffs: list[datetime] = []
        self.calls: list[str] = []

    def remember_profile(self, text: str) -> None:
        self.calls.append("remember_profile")

    def remember_offer(self, record: OfferMemory) -> None:
        self.calls.append("remember_offer")

    def forget_offers_saved_before(self, cutoff: datetime) -> int:
        self.calls.append("forget_offers_saved_before")
        self.cutoffs.append(cutoff)
        doomed = [
            key
            for key, saved_at in self.offers.items()
            if saved_at is not None and saved_at < cutoff
        ]
        for key in doomed:
            del self.offers[key]
        return len(doomed)


def _run(memory: FakeSemanticMemory, now: datetime = NOW) -> PurgeOldOffersResult:
    use_case: Callable[[PurgeOldOffersCommand], PurgeOldOffersResult] = (
        purge_old_offers(memory=memory, clock=lambda: now)
    )
    return use_case(PurgeOldOffersCommand())


def test_block_from_cutoff_es_30_dias_antes_del_reloj() -> None:
    assert OFFER_BLOCK_AFTER == timedelta(days=30)
    assert block_from_cutoff(NOW) == datetime(2026, 11, 4, 12, 0, tzinfo=timezone.utc)


def test_delete_before_cutoff_es_bloqueo_menos_5_anos() -> None:
    assert delete_before_cutoff(NOW) == datetime(
        2021, 11, 4, 12, 0, tzinfo=timezone.utc
    )


def test_delete_before_cutoff_con_29_de_febrero_usa_28() -> None:
    """El bloqueo cae en 29 de febrero de 2028; 5 años antes no existe, así que 28."""
    now = datetime(2028, 3, 30, 12, 0, tzinfo=timezone.utc)

    assert block_from_cutoff(now) == datetime(2028, 2, 29, 12, 0, tzinfo=timezone.utc)
    assert delete_before_cutoff(now) == datetime(
        2023, 2, 28, 12, 0, tzinfo=timezone.utc
    )


def test_el_caso_de_uso_pasa_el_corte_de_supresion_a_la_memoria() -> None:
    """Escenario 12 (corte): la memoria recibe el corte de supresión del reloj."""
    memory = FakeSemanticMemory({})

    _run(memory)

    assert memory.cutoffs == [datetime(2021, 11, 4, 12, 0, tzinfo=timezone.utc)]


def test_suprime_solo_las_ofertas_bloqueadas_5_anos() -> None:
    """Escenario 8: la oferta de 5 años y 31 días sale; las demás se quedan."""
    memory = FakeSemanticMemory(
        {
            # 5 años y 31 días antes de NOW: 2021-12-04 menos 31 días.
            "antigua": datetime(2021, 11, 3, 12, 0, tzinfo=timezone.utc),
            "reciente": NOW - timedelta(days=29),
            "sin-fecha": None,
        }
    )

    result = _run(memory)

    assert result == PurgeOldOffersResult(removed=1)
    assert memory.offers == {
        "reciente": NOW - timedelta(days=29),
        "sin-fecha": None,
    }
    assert memory.calls == ["forget_offers_saved_before"]


def test_bloquea_sin_suprimir_las_ofertas_de_mas_de_30_dias() -> None:
    """Escenario 12: una oferta de 31 días queda; no suprime ni cuenta."""
    saved_at = NOW - timedelta(days=31)
    memory = FakeSemanticMemory({"bloqueada": saved_at})

    result = _run(memory)

    assert result == PurgeOldOffersResult(removed=0)
    assert memory.offers == {"bloqueada": saved_at}


def test_oferta_un_dia_antes_del_corte_se_suprime() -> None:
    """Con `saved_at` anterior al corte de supresión, la oferta se suprime."""
    memory = FakeSemanticMemory(
        {"justo": datetime(2021, 11, 3, 12, 0, tzinfo=timezone.utc)}
    )

    assert _run(memory) == PurgeOldOffersResult(removed=1)


def test_oferta_sin_fecha_no_se_borra() -> None:
    """CB-02: sin `saved_at` la oferta no se purga ni cuenta."""
    memory = FakeSemanticMemory({"sin-fecha": None})

    result = _run(memory)

    assert result == PurgeOldOffersResult(removed=0)
    assert memory.offers == {"sin-fecha": None}


def test_el_borrado_no_toca_el_perfil_ni_escribe_ofertas() -> None:
    """RF-05: el caso de uso solo llama al borrado de la memoria."""
    memory = FakeSemanticMemory({"antigua": datetime(2020, 1, 1, tzinfo=timezone.utc)})

    _run(memory)

    assert memory.calls == ["forget_offers_saved_before"]


def test_el_resultado_cuenta_solo_las_suprimidas_en_esta_llamada() -> None:
    memory = FakeSemanticMemory(
        {
            "antigua-1": datetime(2020, 1, 1, tzinfo=timezone.utc),
            "antigua-2": datetime(2020, 2, 1, tzinfo=timezone.utc),
            "bloqueada": NOW - timedelta(days=31),
        }
    )

    assert _run(memory) == PurgeOldOffersResult(removed=2)
    assert _run(memory) == PurgeOldOffersResult(removed=0)


def test_el_reloj_se_consulta_al_ejecutar_no_al_componer() -> None:
    lecturas: list[datetime] = []
    memory = FakeSemanticMemory({})

    def reloj() -> datetime:
        lecturas.append(NOW)
        return NOW

    use_case = purge_old_offers(memory=memory, clock=reloj)
    assert lecturas == []

    use_case(PurgeOldOffersCommand())
    assert len(lecturas) == 1
