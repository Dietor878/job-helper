"""Estado de una oferta frente a la persona, identificada por su ID de LinkedIn.

`visto` lo escribe la shortlist diaria. Los demás son estados de seguimiento que
marca la persona: `interesa`, `aplicado`, `entrevista` y `rechazado`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class OfferState(StrEnum):
    VISTO = "visto"
    INTERESA = "interesa"
    APLICADO = "aplicado"
    ENTREVISTA = "entrevista"
    RECHAZADO = "rechazado"


TRACKING_STATES: Final = (
    OfferState.INTERESA,
    OfferState.APLICADO,
    OfferState.ENTREVISTA,
    OfferState.RECHAZADO,
)
