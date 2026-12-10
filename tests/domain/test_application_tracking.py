"""Pruebas del seguimiento de candidaturas: referencias, estados y lista."""

from __future__ import annotations

from datetime import date

import pytest

from job_helper.domain.application_tracking import (
    TrackedState,
    build_applications,
    parse_offer_reference,
    parse_tracking_state,
)
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.shortlist import SavedShortlist, ScoredOffer
from job_helper.shared.errors import DomainError


def _fit(total: int) -> FitScore:
    return FitScore(
        stack_fit=total,
        seniority=total,
        modality_and_location=total,
        salary=total,
        company_trust=total,
        company_size=total,
        total=total,
    )


def _scored(linkedin_id: str, total: int, title: str | None = None) -> ScoredOffer:
    return ScoredOffer(
        linkedin_id=linkedin_id,
        title=title or f"Oferta {linkedin_id}",
        company="Ejemplo Software S.L.",
        modality=Modality.HYBRID,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid (Híbrido)",
        company_trust_signals=("verified_page",),
        company_size=(11, 50),
        fit=_fit(total),
    )


@pytest.mark.parametrize(
    "reference",
    [
        "4496177439",
        "  4496177439\n",
        "https://www.linkedin.com/jobs/view/4496177439/",
        "https://www.linkedin.com/jobs/view/4496177439",
        "https://www.linkedin.com/jobs/view/4496177439/?refId=abc&trk=x",
        "https://www.linkedin.com/jobs/view/junior-ai-engineer-at-menhir-4496177439/",
        "https://www.linkedin.com/jobs/search-results/?currentJobId=4496177439&q=ia",
        "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=4496177439",
    ],
)
def test_reads_the_linkedin_id_from_an_id_or_a_link(reference: str) -> None:
    assert parse_offer_reference(reference) == "4496177439"


@pytest.mark.parametrize(
    "reference",
    ["", "   ", "Menhir AI", "12345", "https://www.linkedin.com/feed/"],
)
def test_rejects_references_without_an_offer_id(reference: str) -> None:
    with pytest.raises(DomainError) as error:
        parse_offer_reference(reference)

    assert error.value.code == "application.offer.invalid_offer_reference"
    assert "jobs/view" in error.value.message


@pytest.mark.parametrize(
    ("value", "state"),
    [
        ("interesa", OfferState.INTERESA),
        ("Aplicado", OfferState.APLICADO),
        (" entrevista ", OfferState.ENTREVISTA),
        ("rechazado", OfferState.RECHAZADO),
        (OfferState.APLICADO, OfferState.APLICADO),
    ],
)
def test_accepts_tracking_states(value: str, state: OfferState) -> None:
    assert parse_tracking_state(value) is state


@pytest.mark.parametrize("value", ["visto", "contratado", "", "aplicada"])
def test_rejects_visto_and_unknown_states(value: str) -> None:
    with pytest.raises(DomainError) as error:
        parse_tracking_state(value)

    assert error.value.code == "application.state.untracked_state"


def test_applications_take_title_and_score_from_the_latest_saved_list() -> None:
    older = SavedShortlist(
        day=date(2026, 12, 8), offers=(_scored("1", 61, title="Título viejo"),)
    )
    newer = SavedShortlist(
        day=date(2026, 12, 9), offers=(_scored("1", 72, title="Título nuevo"),)
    )
    tracked = (TrackedState(linkedin_id="1", state=OfferState.APLICADO, marked_at="t"),)

    (application,) = build_applications(tracked, (newer, older))

    assert application.title == "Título nuevo"
    assert application.company == "Ejemplo Software S.L."
    assert application.total == 72
    assert application.url == "https://www.linkedin.com/jobs/view/1"
    assert application.state is OfferState.APLICADO


def test_offer_outside_saved_lists_keeps_only_id_and_link() -> None:
    tracked = (
        TrackedState(
            linkedin_id="4496177439",
            state=OfferState.INTERESA,
            marked_at="2026-12-09T10:00:00Z",
        ),
    )

    (application,) = build_applications(tracked, ())

    assert application.title is None
    assert application.company is None
    assert application.total is None
    assert application.url == "https://www.linkedin.com/jobs/view/4496177439"


def test_most_recently_marked_application_comes_first() -> None:
    tracked = (
        TrackedState(
            linkedin_id="1", state=OfferState.APLICADO, marked_at="2026-12-08T09:00:00Z"
        ),
        TrackedState(
            linkedin_id="2",
            state=OfferState.ENTREVISTA,
            marked_at="2026-12-09T09:00:00Z",
        ),
    )

    applications = build_applications(tracked, ())

    assert [item.linkedin_id for item in applications] == ["2", "1"]
