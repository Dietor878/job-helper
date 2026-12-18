"""Estado de una oferta frente a la persona, identificada por su ID de LinkedIn.

`visto` lo escribe cada listado. `rechazado`, `aplicado` y `pendiente` son las
decisiones que marca la persona. `pendiente` guarda la oferta para el próximo
listado: ese listado la reabre y, al terminar, la deja en `visto`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from job_helper.shared.errors import fail


class OfferState(StrEnum):
    VISTO = "visto"
    RECHAZADO = "rechazado"
    APLICADO = "aplicado"
    PENDIENTE = "pendiente"


DECISIONS: Final[tuple[OfferState, ...]] = (
    OfferState.RECHAZADO,
    OfferState.APLICADO,
    OfferState.PENDIENTE,
)


def parse_decision(text: str) -> OfferState:
    """Convierte el texto de una decisión en su estado.

    Acepta `rechazado`, `aplicado` y `pendiente`, sin distinguir mayúsculas ni
    espacios alrededor. `visto` no es una decisión: lo escribe el listado.
    """
    candidate = text.strip().lower() if isinstance(text, str) else ""
    for state in DECISIONS:
        if candidate == state.value:
            return state
    fail("offer.decision", "invalid_decision")
