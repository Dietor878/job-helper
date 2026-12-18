"""Caso de uso: lista diaria de ofertas que mejor encajan con el perfil.

Cada pasada recolecta ofertas nuevas, guarda su snapshot sin el contacto de
contratación, reabre las ofertas `pendiente` desde su snapshot, puntúa todas y
devuelve como máximo cinco con el resumen de la pasada. Al terminar, las nuevas
y las reabiertas quedan en `visto`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.criteria_source import CriteriaSource
from job_helper.application.offer_snapshot_store import OfferSnapshotStore
from job_helper.application.offer_source import OfferSource
from job_helper.application.offer_state_store import OfferStateStore
from job_helper.application.profile_source import ProfileSource
from job_helper.application.run_brake import RunBrake
from job_helper.application.semantic_memory import OfferMemory, SemanticMemory
from job_helper.domain.criteria import Criteria
from job_helper.domain.fit_score import score_offer
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_state import OfferState
from job_helper.domain.profile_terms import ProfileTerms, parse_profile_terms
from job_helper.domain.search_url import build_search_steps
from job_helper.domain.shortlist import (
    PassSummary,
    ScoredOffer,
    Shortlist,
    select_shortlist,
)
from job_helper.domain.volume_budget import volume_budget


@dataclass(frozen=True, slots=True)
class BuildDailyShortlistCommand:
    """Sin campos: la ejecución depende solo de los puertos y de los criterios."""


def build_daily_shortlist(
    *,
    profile: ProfileSource,
    criteria: CriteriaSource,
    offers: OfferSource,
    states: OfferStateStore,
    snapshots: OfferSnapshotStore,
    memory: SemanticMemory,
    new_brake: Callable[[], RunBrake],
) -> Callable[[BuildDailyShortlistCommand], Shortlist]:
    def execute(command: BuildDailyShortlistCommand) -> Shortlist:
        loaded_criteria = criteria.load()
        profile_text = profile.load()
        steps = build_search_steps(loaded_criteria)

        brake = new_brake()
        brake.start(limits=loaded_criteria.limits)

        seen_ids = states.load_known_ids()
        budget = volume_budget(loaded_criteria.limits)

        collected, final_budget = offers.collect_offers(
            steps,
            criteria=loaded_criteria,
            seen_ids=seen_ids,
            brake=brake,
            budget=budget,
        )
        for offer in collected:
            snapshots.save(offer.model_copy(update={"hiring_contact": None}))
        reopened = _load_pending(states, snapshots)

        terms = parse_profile_terms(profile_text)
        scored = tuple(_score(offer, terms, loaded_criteria) for offer in collected)
        rescored = tuple(_score(offer, terms, loaded_criteria) for offer in reopened)

        memory.remember_profile(profile_text)
        for offer, entry in zip(collected, scored, strict=True):
            memory.remember_offer(
                OfferMemory(
                    linkedin_id=offer.linkedin_id,
                    title=offer.title,
                    company=offer.company,
                    url=offer.url,
                    description=offer.description,
                    total=entry.fit.total,
                )
            )
            states.mark_state(offer.linkedin_id, OfferState.VISTO)
        for offer in reopened:
            states.mark_state(offer.linkedin_id, OfferState.VISTO)

        brake.finish(result="completed")
        selected = select_shortlist((*scored, *rescored), loaded_criteria.limits)
        return Shortlist(
            offers=selected.offers,
            summary=PassSummary(
                searches=final_budget.searches,
                offers_opened=final_budget.offers_opened,
                offers_scored=len(collected),
                reopened=len(reopened),
                fit_threshold=loaded_criteria.limits.fit_threshold,
            ),
        )

    return execute


def _load_pending(
    states: OfferStateStore,
    snapshots: OfferSnapshotStore,
) -> tuple[JobOffer, ...]:
    """Devuelve las ofertas `pendiente` con snapshot, en orden de ID.

    Una `pendiente` sin snapshot no se puede puntuar: sigue `pendiente`.
    """
    reopened: list[JobOffer] = []
    for linkedin_id in sorted(states.load_pending_ids()):
        offer = snapshots.load(linkedin_id)
        if offer is not None:
            reopened.append(offer)
    return tuple(reopened)


def _score(offer: JobOffer, terms: ProfileTerms, criteria: Criteria) -> ScoredOffer:
    return ScoredOffer(
        linkedin_id=offer.linkedin_id,
        title=offer.title,
        company=offer.company,
        modality=offer.modality,
        url=offer.url,
        location=offer.location,
        company_trust_signals=offer.company_trust_signals,
        company_size=offer.company_size,
        fit=score_offer(offer, terms, criteria),
    )
