"""Puerto de lectura del estado de cada oferta."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.offer_state import OfferState


@runtime_checkable
class OfferStateReader(Protocol):
    """`load_states` devuelve el estado de cada ID conocido."""

    def load_states(self) -> dict[str, OfferState]: ...
