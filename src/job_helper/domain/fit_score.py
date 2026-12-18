"""Puntuación determinista del encaje de una oferta con el perfil y los criterios.

Dominio sin entrada ni salida; solo biblioteca estándar, `pydantic` y
`job_helper.domain`. Las seis subpuntuaciones de 0 a 100 se redondean a entero
con la mitad hacia arriba, y el total se calcula con enteros y fracciones
exactas, sin coma flotante. Sin modelos ni azar: las mismas entradas dan la
misma puntuación.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Final

from job_helper.domain.criteria import Criteria, Preferences
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.model import DomainModel
from job_helper.domain.profile_terms import ProfileTerms
from job_helper.domain.seniority import Seniority
from job_helper.domain.text_match import contains_term

_FULL: Final = 100
_HALF: Final = Fraction(1, 2)
_UNKNOWN_SCORE: Final = 50

_DOMINATED_WEIGHT: Final = Fraction(1)
_LEARNING_WEIGHT: Final = Fraction(7, 10)

# Escala de modalidades: cada paso de distancia a la preferida resta 50 puntos.
# Con preferencia remota da remoto 100, híbrido 50 y presencial 0.
_MODALITY_SCALE: Final[tuple[Modality, ...]] = (
    Modality.REMOTE,
    Modality.HYBRID,
    Modality.ONSITE,
)
_MODALITY_STEP: Final = 50

_SENIORITY_WORDS: Final[dict[Seniority, tuple[str, ...]]] = {
    Seniority.JUNIOR: ("junior", "jr"),
    Seniority.MID: ("mid",),
    Seniority.SENIOR: ("senior", "sr"),
}


class FitScore(DomainModel):
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int
    total: int


def _round_half_up(value: Fraction) -> int:
    return math.floor(value + _HALF)


def _stack_fit(offer: JobOffer, profile: ProfileTerms) -> int:
    text = f"{offer.title}\n{offer.description or ''}"
    weighted_terms = [(term, _DOMINATED_WEIGHT) for term in profile.dominated] + [
        (term, _LEARNING_WEIGHT) for term in profile.learning
    ]
    total = sum((weight for _, weight in weighted_terms), Fraction(0))
    if total == 0:
        return 0
    found = sum(
        (weight for term, weight in weighted_terms if contains_term(text, term)),
        Fraction(0),
    )
    return _round_half_up(_FULL * found / total)


def _levels_in(text: str) -> set[Seniority]:
    return {
        level
        for level, words in _SENIORITY_WORDS.items()
        if any(contains_term(text, word) for word in words)
    }


def _seniority(offer: JobOffer, desired: Seniority) -> int:
    text = offer.seniority if offer.seniority else offer.title
    levels = _levels_in(text)
    if not levels:
        return _UNKNOWN_SCORE
    return _FULL if desired in levels else 0


def _modality_score(offered: Modality, preferred: Modality) -> int:
    if offered not in _MODALITY_SCALE or preferred not in _MODALITY_SCALE:
        return _UNKNOWN_SCORE
    distance = abs(_MODALITY_SCALE.index(offered) - _MODALITY_SCALE.index(preferred))
    return _FULL - _MODALITY_STEP * distance


def _modality_and_location(offer: JobOffer, preferences: Preferences) -> int:
    modality_half = _modality_score(offer.modality, preferences.modality)
    location_half = 0
    if offer.location and any(
        contains_term(offer.location, location) for location in preferences.locations
    ):
        location_half = _FULL
    return _round_half_up(Fraction(modality_half + location_half, 2))


def _salary(offer: JobOffer, criteria: Criteria) -> int:
    value: int | None = None
    if offer.salary is not None:
        if offer.salary.maximum is not None:
            value = offer.salary.maximum
        else:
            value = offer.salary.minimum
    if value is None:
        return _FULL if criteria.rules.missing_salary_does_not_penalize else 0
    preference = criteria.preferences.salary
    if value < preference.minimum:
        return 0
    if value >= preference.desired:
        return _FULL
    return _round_half_up(
        Fraction(_FULL * (value - preference.minimum))
        / (preference.desired - preference.minimum)
    )


def _company_trust(offer: JobOffer, preferences: Preferences) -> int:
    configured = set(preferences.company_trust_signals)
    if not configured:
        return 0
    present = configured & set(offer.company_trust_signals)
    return _round_half_up(Fraction(_FULL * len(present), len(configured)))


def _company_size(offer: JobOffer, preferences: Preferences) -> int:
    if offer.company_size is None:
        return 0
    low, high = offer.company_size
    if any(
        size.minimum <= low and high <= size.maximum
        for size in preferences.company_size
    ):
        return _FULL
    return 0


def score_offer(
    offer: JobOffer,
    profile: ProfileTerms,
    criteria: Criteria,
) -> FitScore:
    preferences = criteria.preferences
    rubric = criteria.rubric

    stack_fit = _stack_fit(offer, profile)
    seniority = _seniority(offer, preferences.desired_seniority)
    modality_and_location = _modality_and_location(offer, preferences)
    salary = _salary(offer, criteria)
    company_trust = _company_trust(offer, preferences)
    company_size = _company_size(offer, preferences)

    weighted = (
        stack_fit * rubric.stack_fit
        + seniority * rubric.seniority
        + modality_and_location * rubric.modality_and_location
        + salary * rubric.salary
        + company_trust * rubric.company_trust
        + company_size * rubric.company_size
    )
    total = _round_half_up(Fraction(weighted, _FULL))

    return FitScore(
        stack_fit=stack_fit,
        seniority=seniority,
        modality_and_location=modality_and_location,
        salary=salary,
        company_trust=company_trust,
        company_size=company_size,
        total=total,
    )
