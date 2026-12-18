"""Vista de la shortlist para el notebook y la consola.

Convierte la `Shortlist` del caso de uso en texto listo para imprimir: el
resumen de la pasada, una línea de subnotas por oferta y las señales de
confianza con su nombre en español. No incluye el contacto de contratación.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from job_helper.domain.shortlist import PassSummary, ScoredOffer, Shortlist

NO_OFFERS_MESSAGE: Final = "No hay ofertas que superen el umbral de encaje."

SIGNAL_LABELS: Final[dict[str, str]] = {
    "verified_page": "página verificada",
    "employee_count": "número de empleados",
    "company_age": "antigüedad de la empresa",
    "recruitment_agency_or_consultancy": "agencia de selección o consultora",
    "repost": "republicación",
}


@dataclass(frozen=True, slots=True)
class ShortlistItem:
    id: str
    title: str
    company: str
    location: str | None
    url: str
    total: int
    notes: str
    signals: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ShortlistView:
    items: tuple[ShortlistItem, ...]
    summary: str
    message: str | None


def build_shortlist_view(shortlist: Shortlist) -> ShortlistView:
    """Devuelve la vista; sin ofertas, `message` explica por qué."""
    items = tuple(_item(offer) for offer in shortlist.offers)
    return ShortlistView(
        items=items,
        summary=_summary(shortlist.summary, len(items)),
        message=None if items else NO_OFFERS_MESSAGE,
    )


def _item(offer: ScoredOffer) -> ShortlistItem:
    fit = offer.fit
    notes = (
        f"stack {fit.stack_fit} · seniority {fit.seniority} · "
        f"modalidad y ubicación {fit.modality_and_location} · "
        f"salario {fit.salary} · confianza {fit.company_trust} · "
        f"tamaño {fit.company_size}"
    )
    return ShortlistItem(
        id=offer.linkedin_id,
        title=offer.title,
        company=offer.company,
        location=offer.location,
        url=offer.url,
        total=fit.total,
        notes=notes,
        signals=tuple(
            SIGNAL_LABELS.get(signal, signal) for signal in offer.company_trust_signals
        ),
    )


def _summary(summary: PassSummary | None, shortlisted: int) -> str:
    in_shortlist = f"{shortlisted} en shortlist"
    if summary is None:
        return f"Pasada: {in_shortlist}."
    parts = [
        _count(summary.searches, "búsqueda", "búsquedas"),
        _count(summary.offers_opened, "ficha abierta", "fichas abiertas"),
        _count(summary.offers_scored, "oferta nueva", "ofertas nuevas"),
        _count(summary.reopened, "pendiente reabierta", "pendientes reabiertas"),
    ]
    return (
        f"Pasada: {', '.join(parts)}; {in_shortlist} (umbral {summary.fit_threshold})."
    )


def _count(value: int, singular: str, plural: str) -> str:
    return f"{value} {singular if value == 1 else plural}"
