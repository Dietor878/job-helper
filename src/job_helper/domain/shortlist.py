"""Lista diaria de ofertas que mejor encajan con el perfil.

Dominio sin entrada ni salida; solo `pydantic` y `job_helper.domain`. Las
ofertas ya puntuadas se descartan si quedan por debajo del umbral de
`Limits.fit_threshold`, se ordenan de mayor a menor puntuación y se devuelven
como máximo cinco. Entre puntuaciones iguales se conserva el orden del
documento, porque el orden estable de Python no reordena empates.

`ScoredOffer` no tiene campo de contacto de contratación: el contacto no sale
del caso de uso ni llega a la lista que se muestra ni a la que se guarda.

`SavedShortlist` es la lista guardada de un día. `merge_saved_offers` combina
dos ejecuciones del mismo día: una oferta repetida conserva su última versión y
el resultado se ordena de mayor a menor puntuación.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Final

from job_helper.domain.criteria import Limits
from job_helper.domain.fit_score import FitScore
from job_helper.domain.job_offer import CompanyTrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.model import DomainModel

SHORTLIST_SIZE: Final = 5


class ScoredOffer(DomainModel):
    linkedin_id: str
    title: str
    company: str
    modality: Modality
    url: str
    location: str | None
    company_trust_signals: tuple[CompanyTrustSignal, ...]
    company_size: tuple[int, int] | None
    fit: FitScore


class Shortlist(DomainModel):
    offers: tuple[ScoredOffer, ...]


def select_shortlist(
    scored: Iterable[ScoredOffer],
    limits: Limits,
) -> Shortlist:
    eligible = [offer for offer in scored if offer.fit.total >= limits.fit_threshold]
    ordered = sorted(eligible, key=lambda offer: offer.fit.total, reverse=True)
    return Shortlist(offers=tuple(ordered[:SHORTLIST_SIZE]))


class SavedShortlist(DomainModel):
    day: date
    offers: tuple[ScoredOffer, ...]


def merge_saved_offers(
    existing: Iterable[ScoredOffer],
    new: Iterable[ScoredOffer],
) -> tuple[ScoredOffer, ...]:
    by_id: dict[str, ScoredOffer] = {}
    for offer in (*existing, *new):
        by_id[offer.linkedin_id] = offer
    ordered = sorted(by_id.values(), key=lambda offer: offer.fit.total, reverse=True)
    return tuple(ordered)
