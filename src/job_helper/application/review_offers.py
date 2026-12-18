"""Caso de uso: repasar las ofertas guardadas, puntuadas con los criterios actuales.

Lee los snapshots que dejó el listado, sin abrir LinkedIn ni escribir nada, y
los puntúa con el perfil y los criterios del momento. Una oferta puede tener
aquí otra nota que el día del listado si la persona cambió esos ficheros.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from job_helper.application.criteria_source import CriteriaSource
from job_helper.application.offer_archive import OfferArchive
from job_helper.application.offer_state_reader import OfferStateReader
from job_helper.application.profile_source import ProfileSource
from job_helper.domain.fit_score import FitScore, score_offer
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_state import OfferState
from job_helper.domain.profile_terms import parse_profile_terms


@dataclass(frozen=True, slots=True)
class ReviewOffersCommand:
    """Sin campos: el repaso depende solo de los puertos."""


@dataclass(frozen=True, slots=True)
class ReviewedOffer:
    offer: JobOffer
    fit: FitScore
    state: OfferState
    read_at: datetime
    above_threshold: bool


@dataclass(frozen=True, slots=True)
class OfferReview:
    offers: tuple[ReviewedOffer, ...]
    fit_threshold: int
    unreadable: int


def review_offers(
    *,
    profile: ProfileSource,
    criteria: CriteriaSource,
    archive: OfferArchive,
    states: OfferStateReader,
) -> Callable[[ReviewOffersCommand], OfferReview]:
    def execute(command: ReviewOffersCommand) -> OfferReview:
        loaded_criteria = criteria.load()
        terms = parse_profile_terms(profile.load())
        threshold = loaded_criteria.limits.fit_threshold
        known = states.load_states()
        content = archive.load_all()

        reviewed: list[ReviewedOffer] = []
        for entry in content.offers:
            fit = score_offer(entry.offer, terms, loaded_criteria)
            reviewed.append(
                ReviewedOffer(
                    offer=entry.offer,
                    fit=fit,
                    state=known.get(entry.offer.linkedin_id, OfferState.VISTO),
                    read_at=entry.read_at,
                    above_threshold=fit.total >= threshold,
                )
            )
        reviewed.sort(key=lambda item: (-item.fit.total, item.offer.linkedin_id))
        return OfferReview(
            offers=tuple(reviewed),
            fit_threshold=threshold,
            unreadable=content.unreadable,
        )

    return execute
