"""Caso de uso: marcar el estado de seguimiento de una oferta."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.offer_tracking import OfferTracking
from job_helper.domain.application_tracking import (
    parse_offer_reference,
    parse_tracking_state,
)
from job_helper.domain.offer_state import OfferState


@dataclass(frozen=True, slots=True)
class TrackOfferCommand:
    """`offer` es el ID de LinkedIn o un enlace que lo contiene."""

    offer: str
    state: str | OfferState


def track_offer(*, tracking: OfferTracking) -> Callable[[TrackOfferCommand], str]:
    def execute(command: TrackOfferCommand) -> str:
        linkedin_id = parse_offer_reference(command.offer)
        state = parse_tracking_state(command.state)
        tracking.mark_state(linkedin_id, state)
        return linkedin_id

    return execute
