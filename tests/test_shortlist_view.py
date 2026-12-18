"""Pruebas de la vista de la shortlist que imprimen el notebook y la consola."""

from __future__ import annotations

from job_helper.bootstrap.shortlist_view import (
    NO_OFFERS_MESSAGE,
    SIGNAL_LABELS,
    build_shortlist_view,
)
from job_helper.domain.fit_score import FitScore
from job_helper.domain.job_offer import CompanyTrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.shortlist import PassSummary, ScoredOffer, Shortlist

_FIT = FitScore(
    stack_fit=68,
    seniority=100,
    modality_and_location=50,
    salary=100,
    company_trust=60,
    company_size=0,
    total=71,
)


def _offer(**changes: object) -> ScoredOffer:
    values: dict[str, object] = {
        "linkedin_id": "4500000001",
        "title": "Backend Python",
        "company": "Empresa Ficticia S.L.",
        "modality": Modality.HYBRID,
        "url": "https://www.linkedin.com/jobs/view/4500000001",
        "location": "Madrid",
        "company_trust_signals": ("verified_page", "repost"),
        "company_size": None,
        "fit": _FIT,
    }
    values.update(changes)
    return ScoredOffer(**values)


def test_item_lleva_id_total_subnotas_y_senales_en_espanol() -> None:
    view = build_shortlist_view(Shortlist(offers=(_offer(),)))

    item = view.items[0]
    assert item.id == "4500000001"
    assert item.title == "Backend Python"
    assert item.company == "Empresa Ficticia S.L."
    assert item.location == "Madrid"
    assert item.url == "https://www.linkedin.com/jobs/view/4500000001"
    assert item.total == 71
    assert item.notes == (
        "stack 68 · seniority 100 · modalidad y ubicación 50 · salario 100 · "
        "confianza 60 · tamaño 0"
    )
    assert item.signals == ("página verificada", "republicación")
    assert view.message is None


def test_todas_las_senales_tienen_nombre() -> None:
    assert set(SIGNAL_LABELS) == set(CompanyTrustSignal.__args__)  # type: ignore[attr-defined]


def test_sin_ofertas_da_el_mensaje() -> None:
    view = build_shortlist_view(Shortlist(offers=()))

    assert view.items == ()
    assert view.message == NO_OFFERS_MESSAGE
    assert view.summary == "Pasada: 0 en shortlist."


def test_resumen_con_singulares_y_plurales() -> None:
    one = PassSummary(
        searches=1, offers_opened=1, offers_scored=1, reopened=0, fit_threshold=70
    )
    view = build_shortlist_view(Shortlist(offers=(_offer(),), summary=one))

    assert view.summary == (
        "Pasada: 1 búsqueda, 1 ficha abierta, 1 oferta nueva, "
        "0 pendientes reabiertas; 1 en shortlist (umbral 70)."
    )
