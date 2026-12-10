"""Puerto del seguimiento de candidaturas sobre el estado de las ofertas."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.application_tracking import TrackedState
from job_helper.domain.offer_state import OfferState


@runtime_checkable
class OfferTracking(Protocol):
    """Marca el estado de una oferta y lee los estados de seguimiento.

    `load_tracked` devuelve las ofertas con un estado distinto de `visto`. Es un
    puerto aparte de `OfferStateStore`: la shortlist diaria no lee estados.
    """

    def mark_state(self, linkedin_id: str, state: OfferState) -> None: ...

    def load_tracked(self) -> tuple[TrackedState, ...]: ...
