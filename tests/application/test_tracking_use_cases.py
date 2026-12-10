"""Pruebas de los casos de uso de seguimiento y de listas guardadas, con dobles."""

from __future__ import annotations

from datetime import date

import pytest

from job_helper.application.list_applications import (
    ListApplicationsCommand,
    list_applications,
)
from job_helper.application.list_saved_shortlists import (
    ListSavedShortlistsCommand,
    list_saved_shortlists,
)
from job_helper.application.offer_tracking import OfferTracking
from job_helper.application.shortlist_archive import ShortlistArchive
from job_helper.application.track_offer import TrackOfferCommand, track_offer
from job_helper.domain.application_tracking import TrackedState
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.shortlist import SavedShortlist, ScoredOffer, Shortlist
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


class FakeTracking:
    def __init__(self, tracked: tuple[TrackedState, ...] = ()) -> None:
        self.tracked = tracked
        self.marks: list[tuple[str, OfferState]] = []

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        self.marks.append((linkedin_id, state))

    def load_tracked(self) -> tuple[TrackedState, ...]:
        return self.tracked


class FakeArchive:
    def __init__(self, saved: tuple[SavedShortlist, ...] = ()) -> None:
        self.saved = saved

    def save(self, day: date, shortlist: Shortlist) -> None:
        raise AssertionError("no se guarda nada")

    def load_all(self) -> tuple[SavedShortlist, ...]:
        return self.saved


def test_doubles_satisfy_the_ports() -> None:
    assert isinstance(FakeTracking(), OfferTracking)
    assert isinstance(FakeArchive(), ShortlistArchive)


def test_track_offer_marks_the_id_read_from_the_link() -> None:
    tracking = FakeTracking()

    linkedin_id = track_offer(tracking=tracking)(
        TrackOfferCommand(
            offer="https://www.linkedin.com/jobs/view/4496177439/",
            state="aplicado",
        )
    )

    assert linkedin_id == "4496177439"
    assert tracking.marks == [("4496177439", OfferState.APLICADO)]


@pytest.mark.parametrize(
    ("offer", "state"),
    [("no es un enlace", "aplicado"), ("4496177439", "visto")],
)
def test_track_offer_rejects_bad_input_without_writing(offer: str, state: str) -> None:
    tracking = FakeTracking()

    with pytest.raises(DomainError):
        track_offer(tracking=tracking)(TrackOfferCommand(offer=offer, state=state))

    assert tracking.marks == []


def test_list_applications_joins_states_and_saved_lists() -> None:
    tracking = FakeTracking(
        (TrackedState(linkedin_id="1", state=OfferState.ENTREVISTA, marked_at="t"),)
    )
    archive = FakeArchive(
        (SavedShortlist(day=date(2026, 12, 9), offers=(_scored("1", 72),)),)
    )

    (application,) = list_applications(tracking=tracking, archive=archive)(
        ListApplicationsCommand()
    )

    assert application.title == "Oferta 1"
    assert application.state is OfferState.ENTREVISTA


def test_list_saved_shortlists_limits_to_the_latest_days() -> None:
    saved = tuple(
        SavedShortlist(day=date(2026, 12, day), offers=(_scored(str(day), 70),))
        for day in (9, 8, 7)
    )
    use_case = list_saved_shortlists(archive=FakeArchive(saved))

    assert use_case(ListSavedShortlistsCommand(days=2)) == saved[:2]
    assert use_case(ListSavedShortlistsCommand(days=None)) == saved
    assert use_case(ListSavedShortlistsCommand(days=0)) == ()
