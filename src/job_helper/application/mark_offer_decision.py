"""Caso de uso: la persona marca su decisión sobre una oferta de la shortlist.

Las decisiones son `rechazado`, `aplicado` y `pendiente`. El ID y la decisión
se validan antes de escribir: un valor no válido no deja nada en el estado.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.offer_state_store import OfferStateStore
from job_helper.domain.offer_id import parse_offer_id
from job_helper.domain.offer_state import OfferState, parse_decision


@dataclass(frozen=True, slots=True)
class MarkOfferDecisionCommand:
    offer_id: str
    decision: str


def mark_offer_decision(
    *,
    states: OfferStateStore,
) -> Callable[[MarkOfferDecisionCommand], OfferState]:
    def execute(command: MarkOfferDecisionCommand) -> OfferState:
        linkedin_id = parse_offer_id(command.offer_id)
        state = parse_decision(command.decision)
        states.mark_state(linkedin_id, state)
        return state

    return execute
