"""Seguimiento de candidaturas: referencias a ofertas y lista de candidaturas.

Dominio sin entrada ni salida; solo `pydantic`, `job_helper.domain` y
`job_helper.shared`. La persona identifica una oferta por su ID de LinkedIn o
por un enlace que lo contenga. La lista de candidaturas une el estado de cada
oferta con los datos de la última lista guardada en la que aparece; una oferta
que no está en ninguna lista guardada sale solo con su ID y su enlace.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Final

from job_helper.domain.job_card import jobs_view_url
from job_helper.domain.model import DomainModel
from job_helper.domain.offer_state import TRACKING_STATES, OfferState
from job_helper.domain.shortlist import SavedShortlist, ScoredOffer
from job_helper.shared.errors import fail

_BARE_ID_RE: Final = re.compile(r"^\d{6,}$")
_URL_ID_RES: Final = (
    re.compile(r"/jobs/view/(?:[^/?#]*?-)?(\d{6,})(?:[/?#]|$)"),
    re.compile(r"[?&]currentJobId=(\d{6,})(?:&|#|$)"),
)


class TrackedState(DomainModel):
    linkedin_id: str
    state: OfferState
    marked_at: str


class TrackedApplication(DomainModel):
    linkedin_id: str
    state: OfferState
    marked_at: str
    url: str
    title: str | None = None
    company: str | None = None
    location: str | None = None
    total: int | None = None


def parse_offer_reference(reference: str) -> str:
    """Devuelve el ID de LinkedIn de un ID suelto o de un enlace a la oferta."""
    text = reference.strip()
    if _BARE_ID_RE.match(text):
        return text
    for pattern in _URL_ID_RES:
        match = pattern.search(text)
        if match is not None:
            return match.group(1)
    fail("application.offer", "invalid_offer_reference")


def parse_tracking_state(value: str | OfferState) -> OfferState:
    """Devuelve el estado de seguimiento; `visto` y los valores ajenos se rechazan."""
    try:
        state = OfferState(str(value).strip().lower())
    except ValueError:
        fail("application.state", "untracked_state")
    if state not in TRACKING_STATES:
        fail("application.state", "untracked_state")
    return state


def build_applications(
    tracked: Iterable[TrackedState],
    saved: Iterable[SavedShortlist],
) -> tuple[TrackedApplication, ...]:
    """Une estados y listas guardadas; la candidatura más reciente va primero."""
    latest: dict[str, ScoredOffer] = {}
    for shortlist in sorted(saved, key=lambda item: item.day):
        for offer in shortlist.offers:
            latest[offer.linkedin_id] = offer
    applications = [
        _application(entry, latest.get(entry.linkedin_id)) for entry in tracked
    ]
    applications.sort(key=lambda item: (item.marked_at, item.linkedin_id), reverse=True)
    return tuple(applications)


def _application(entry: TrackedState, offer: ScoredOffer | None) -> TrackedApplication:
    if offer is None:
        return TrackedApplication(
            linkedin_id=entry.linkedin_id,
            state=entry.state,
            marked_at=entry.marked_at,
            url=jobs_view_url(entry.linkedin_id),
        )
    return TrackedApplication(
        linkedin_id=entry.linkedin_id,
        state=entry.state,
        marked_at=entry.marked_at,
        url=offer.url,
        title=offer.title,
        company=offer.company,
        location=offer.location,
        total=offer.fit.total,
    )
