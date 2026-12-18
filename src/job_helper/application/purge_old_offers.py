"""Caso de uso: borrado manual de las ofertas guardadas hace tiempo (RF-05, RF-09).

Una oferta se bloquea a los 30 días de `saved_at` (`block_from`) y se suprime
cuando lleva bloqueada 5 años, es decir, con `saved_at` anterior a
`delete_before` (`block_from` menos 5 años). El bloqueo no es un campo: es la
fecha. Una oferta con `saved_at` entre `delete_before` y `block_from` sigue
bloqueada: no se suprime ni cuenta, porque el borrado solo alcanza lo anterior
a `delete_before`. `delete_before_cutoff` es el único punto donde se calcula el
corte de supresión.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from job_helper.application.semantic_memory import SemanticMemory

OFFER_BLOCK_AFTER = timedelta(days=30)
OFFER_BLOCK_PERIOD_YEARS = 5


@dataclass(frozen=True, slots=True)
class PurgeOldOffersCommand:
    """Sin campos: el corte sale del reloj y de las constantes del caso de uso."""


@dataclass(frozen=True, slots=True)
class PurgeOldOffersResult:
    """Cuántas ofertas se suprimieron. Las bloqueadas no cuentan."""

    removed: int


def block_from_cutoff(now: datetime) -> datetime:
    """Inicio del bloqueo: `saved_at` anterior a este instante queda bloqueado."""
    return now - OFFER_BLOCK_AFTER


def delete_before_cutoff(now: datetime) -> datetime:
    """Corte de supresión: `saved_at` anterior a este instante se suprime.

    El plazo de 5 años se cuenta desde el inicio del bloqueo (`block_from_cutoff`,
    es decir, `saved_at` más 30 días). Si el día no existe 5 años antes
    (29 de febrero), usa el 28 de febrero.
    """
    return _subtract_years(block_from_cutoff(now), OFFER_BLOCK_PERIOD_YEARS)


def _subtract_years(moment: datetime, years: int) -> datetime:
    try:
        return moment.replace(year=moment.year - years)
    except ValueError:
        return moment.replace(year=moment.year - years, month=2, day=28)


def purge_old_offers(
    *,
    memory: SemanticMemory,
    clock: Callable[[], datetime],
) -> Callable[[PurgeOldOffersCommand], PurgeOldOffersResult]:
    """Devuelve el caso de uso listo para ejecutarse; no se llama desde la shortlist."""

    def execute(command: PurgeOldOffersCommand) -> PurgeOldOffersResult:
        cutoff = delete_before_cutoff(clock())
        removed = memory.forget_offers_saved_before(cutoff)
        return PurgeOldOffersResult(removed=removed)

    return execute
