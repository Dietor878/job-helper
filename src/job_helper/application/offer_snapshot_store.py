"""Puerto de los snapshots de ofertas: la oferta tal como la leyó el listado."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.job_offer import JobOffer


@runtime_checkable
class OfferSnapshotStore(Protocol):
    """Guarda y devuelve la última versión leída de cada oferta.

    El listado guarda un snapshot por oferta recolectada, sin el contacto de
    contratación. Con él se reabre una oferta `pendiente` y se generan la carta
    y el CV. `load` devuelve `None` si no hay snapshot de ese ID.
    """

    def save(self, offer: JobOffer) -> None: ...

    def load(self, linkedin_id: str) -> JobOffer | None: ...
