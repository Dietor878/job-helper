"""Pruebas de build_daily_shortlist con dobles y datos ficticios (TASK-13).

Cubre límite, umbral, marcas `visto`, freno bloqueado, riesgo sin lista parcial,
cierre del freno con `completed`, la lista guardada del día y que
`hiring_contact` no sale del caso de uso.
El freno es un `RunBrake` real sobre un bloqueador y un registro dobles; la
puntuación se sustituye por totales fijados para que cada test controle el
resultado.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pytest

from job_helper.application import build_daily_shortlist as use_case_module
from job_helper.application.build_daily_shortlist import (
    BuildDailyShortlistCommand,
    build_daily_shortlist,
)
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    build_run_brake,
)
from job_helper.application.run_log_writer import RunLogEntry
from job_helper.domain.criteria import (
    CompanySize,
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rubric,
    Rules,
    SalaryPreference,
    Search,
)
from job_helper.domain.fit_score import FitScore
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.profile_terms import ProfileTerms
from job_helper.domain.search_url import build_search_steps
from job_helper.domain.seniority import Seniority
from job_helper.domain.shortlist import SavedShortlist, Shortlist
from job_helper.domain.volume_budget import volume_budget
from job_helper.shared.errors import DomainError

_PROFILE_TEXT = (
    "## Dominado\nPython, SQL\n\n## En aprendizaje\nGo\n\n## Notas\nTexto ficticio.\n"
)
_CONTACT = "Contacto Ficticio <contacto@example.invalid>"


def _criteria(fit_threshold: int = 70) -> Criteria:
    return Criteria(
        searches=(
            Search(
                roles=("desarrollador backend",),
                locations=("Madrid",),
                modalities=(Modality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=Limits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=fit_threshold,
        ),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36000, desired=50000),
            modality=Modality.REMOTE,
            desired_seniority=Seniority.MID,
            company_size=(CompanySize(minimum=11, maximum=50),),
            company_trust_signals=("verified_page",),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
        ),
        rubric=Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=Rules(
            missing_salary_does_not_penalize=True,
            company_trust_signals=("verified_page",),
        ),
        accepted_languages=("español",),
    )


def _offer(linkedin_id: str, **changes: Any) -> JobOffer:
    values: dict[str, Any] = {
        "linkedin_id": linkedin_id,
        "title": f"Oferta ficticia {linkedin_id}",
        "company": "Empresa Ficticia S.L.",
        "modality": Modality.REMOTE,
        "url": f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        "location": "Madrid",
        "description": f"Descripción ficticia {linkedin_id}.",
        "hiring_contact": _CONTACT,
    }
    values.update(changes)
    return JobOffer(**values)


class FakeProfileSource:
    def __init__(self, text: str = _PROFILE_TEXT) -> None:
        self.text = text
        self.calls = 0

    def load(self) -> str:
        self.calls += 1
        return self.text


class FakeCriteriaSource:
    def __init__(self, criteria: Criteria) -> None:
        self.criteria = criteria
        self.calls = 0

    def load(self) -> Criteria:
        self.calls += 1
        return self.criteria


class FakeOfferSource:
    """Devuelve las ofertas dadas y guarda los argumentos de la llamada.

    `before_return` permite simular una señal de riesgo dentro de la recolección.
    """

    def __init__(
        self,
        offers: tuple[JobOffer, ...] = (),
        *,
        events: list[str],
        before_return: Callable[[Any], None] | None = None,
    ) -> None:
        self.offers = offers
        self.events = events
        self.before_return = before_return
        self.calls: list[dict[str, Any]] = []

    def collect_offers(
        self,
        steps: Any,
        *,
        criteria: Criteria,
        seen_ids: frozenset[str],
        brake: Any,
        budget: Any,
    ) -> tuple[tuple[JobOffer, ...], Any]:
        self.events.append("collect")
        self.calls.append(
            {
                "steps": tuple(steps),
                "criteria": criteria,
                "seen_ids": seen_ids,
                "budget": budget,
            }
        )
        if self.before_return is not None:
            self.before_return(brake)
        return self.offers, budget


class FakeOfferStateStore:
    def __init__(self, seen: frozenset[str], *, events: list[str]) -> None:
        self.seen = seen
        self.events = events
        self.loads = 0
        self.marks: list[tuple[str, OfferState]] = []

    def load_known_ids(self) -> frozenset[str]:
        self.loads += 1
        return self.seen

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        self.events.append(f"mark:{linkedin_id}")
        self.marks.append((linkedin_id, state))


class FakeShortlistArchive:
    def __init__(self, *, events: list[str] | None = None) -> None:
        self.events = events
        self.saved: list[tuple[date, Shortlist]] = []

    def save(self, day: date, shortlist: Shortlist) -> None:
        if self.events is not None:
            self.events.append("save")
        self.saved.append((day, shortlist))

    def load_all(self) -> tuple[SavedShortlist, ...]:
        return ()


_TODAY = date(2026, 12, 9)


class FakeRunBlocker:
    def __init__(self, *, blocked: bool = False) -> None:
        self.is_blocked = blocked
        self.block_calls: list[str] = []

    def blocked(self) -> bool:
        return self.is_blocked

    def block(self, *, signal: str, when: Any) -> None:
        self.block_calls.append(signal)
        self.is_blocked = True


class FakeRunLogWriter:
    def __init__(self) -> None:
        self.entries: list[RunLogEntry] = []

    def write(self, entry: RunLogEntry) -> None:
        self.entries.append(entry)


@dataclass
class Harness:
    events: list[str] = field(default_factory=list)
    profile: FakeProfileSource = field(default_factory=FakeProfileSource)
    criteria: FakeCriteriaSource = field(
        default_factory=lambda: FakeCriteriaSource(_criteria())
    )
    offers: FakeOfferSource | None = None
    states: FakeOfferStateStore | None = None
    blocker: FakeRunBlocker = field(default_factory=FakeRunBlocker)
    log: FakeRunLogWriter = field(default_factory=FakeRunLogWriter)
    archive: FakeShortlistArchive = field(default_factory=FakeShortlistArchive)

    def __post_init__(self) -> None:
        if self.offers is None:
            self.offers = FakeOfferSource(events=self.events)
        if self.states is None:
            self.states = FakeOfferStateStore(frozenset(), events=self.events)

    def execute(self) -> Any:
        assert self.offers is not None
        assert self.states is not None
        brake_factory = _brake_factory(self.blocker, self.log)
        use_case = build_daily_shortlist(
            profile=self.profile,
            criteria=self.criteria,
            offers=self.offers,
            states=self.states,
            archive=self.archive,
            today=lambda: _TODAY,
            new_brake=brake_factory,
        )
        return use_case(BuildDailyShortlistCommand())


def _brake_factory(blocker: FakeRunBlocker, log: FakeRunLogWriter) -> Callable[[], Any]:
    def _new() -> Any:
        return build_run_brake(blocker, log)

    return _new


def _fixed_scores(
    monkeypatch: pytest.MonkeyPatch,
    totals: dict[str, int],
) -> list[ProfileTerms]:
    """Sustituye score_offer por totales fijados; devuelve los términos recibidos."""
    received_terms: list[ProfileTerms] = []

    def _score(offer: JobOffer, terms: ProfileTerms, criteria: Criteria) -> FitScore:
        received_terms.append(terms)
        total = totals[offer.linkedin_id]
        return FitScore(
            stack_fit=total,
            seniority=total,
            modality_and_location=total,
            salary=total,
            company_trust=total,
            company_size=total,
            total=total,
        )

    monkeypatch.setattr(use_case_module, "score_offer", _score)
    return received_terms


# Ocho ofertas en orden de documento; tres bajan de 70 (69, 50 y 30).
_EIGHT_TOTALS = {
    "1": 76,
    "2": 69,
    "3": 95,
    "4": 50,
    "5": 84,
    "6": 30,
    "7": 90,
    "8": 80,
}


def test_returns_at_most_five_offers_above_threshold_in_total_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixed_scores(monkeypatch, _EIGHT_TOTALS)
    offers = tuple(_offer(key) for key in _EIGHT_TOTALS)
    harness = Harness(offers=FakeOfferSource(offers, events=[]))

    shortlist = harness.execute()

    assert [entry.linkedin_id for entry in shortlist.offers] == [
        "3",
        "7",
        "5",
        "8",
        "1",
    ]
    assert all(entry.fit.total >= 70 for entry in shortlist.offers)
    assert len(shortlist.offers) == 5


def test_cuts_to_five_when_more_than_five_pass_the_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    totals = {"a": 99, "b": 98, "c": 97, "d": 96, "e": 95, "f": 94, "g": 71}
    _fixed_scores(monkeypatch, totals)
    offers = tuple(_offer(key) for key in totals)
    harness = Harness(offers=FakeOfferSource(offers, events=[]))

    shortlist = harness.execute()

    assert [entry.linkedin_id for entry in shortlist.offers] == [
        "a",
        "b",
        "c",
        "d",
        "e",
    ]


def test_threshold_is_inclusive_and_excludes_only_below(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    totals = {"justo": 70, "debajo": 69}
    _fixed_scores(monkeypatch, totals)
    offers = tuple(_offer(key) for key in totals)
    harness = Harness(offers=FakeOfferSource(offers, events=[]))

    shortlist = harness.execute()

    assert [entry.linkedin_id for entry in shortlist.offers] == ["justo"]


def test_equal_totals_keep_document_order(monkeypatch: pytest.MonkeyPatch) -> None:
    totals = {"primera": 80, "segunda": 80, "mejor": 90}
    _fixed_scores(monkeypatch, totals)
    offers = tuple(_offer(key) for key in totals)
    harness = Harness(offers=FakeOfferSource(offers, events=[]))

    shortlist = harness.execute()

    assert [entry.linkedin_id for entry in shortlist.offers] == [
        "mejor",
        "primera",
        "segunda",
    ]


def test_marks_every_collected_offer_visto_even_below_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixed_scores(monkeypatch, _EIGHT_TOTALS)
    offers = tuple(_offer(key) for key in _EIGHT_TOTALS)
    harness = Harness(offers=FakeOfferSource(offers, events=[]))

    harness.execute()

    assert harness.states is not None
    assert harness.states.marks == [(key, OfferState.VISTO) for key in _EIGHT_TOTALS]


def test_no_offer_above_threshold_gives_empty_list_and_still_marks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    totals = {"x": 10, "y": 20}
    _fixed_scores(monkeypatch, totals)
    offers = tuple(_offer(key) for key in totals)
    harness = Harness(offers=FakeOfferSource(offers, events=[]))

    shortlist = harness.execute()

    assert shortlist.offers == ()
    assert harness.states is not None
    assert [linkedin_id for linkedin_id, _ in harness.states.marks] == ["x", "y"]
    assert harness.log.entries[-1].result == "completed"


def test_zero_offers_gives_empty_list_and_still_writes_the_run_log() -> None:
    harness = Harness()

    shortlist = harness.execute()

    assert shortlist.offers == ()
    assert [entry.result for entry in harness.log.entries] == ["completed"]


def test_hiring_contact_never_reaches_state_log_or_shortlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixed_scores(monkeypatch, {"1": 90})
    harness = Harness(offers=FakeOfferSource((_offer("1"),), events=[]))

    shortlist = harness.execute()

    assert harness.states is not None
    assert harness.offers is not None
    leaked = [
        repr(harness.states.marks),
        repr(harness.log.entries),
        repr(shortlist.model_dump()),
        repr(harness.archive.saved),
    ]
    assert all(_CONTACT not in text for text in leaked)


def test_collect_offers_receives_search_steps_known_ids_and_budget() -> None:
    criteria = _criteria()
    harness = Harness(
        criteria=FakeCriteriaSource(criteria),
        states=FakeOfferStateStore(frozenset({"9", "10"}), events=[]),
    )

    harness.execute()

    assert harness.offers is not None
    assert len(harness.offers.calls) == 1
    call = harness.offers.calls[0]
    assert call["steps"] == build_search_steps(criteria)
    assert call["seen_ids"] == frozenset({"9", "10"})
    assert call["budget"] == volume_budget(criteria.limits)
    assert call["criteria"] == criteria


def test_scoring_receives_terms_parsed_from_the_profile_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    received = _fixed_scores(monkeypatch, {"1": 90})
    harness = Harness(offers=FakeOfferSource((_offer("1"),), events=[]))

    harness.execute()

    assert received == [ProfileTerms(dominated=("python", "sql"), learning=("go",))]


def test_pipeline_runs_in_the_documented_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    totals = {"1": 90, "2": 80}
    _fixed_scores(monkeypatch, totals)
    events: list[str] = []
    harness = Harness(
        events=events,
        offers=FakeOfferSource((_offer("1"), _offer("2")), events=events),
        states=FakeOfferStateStore(frozenset(), events=events),
    )

    harness.execute()

    assert events == ["collect", "mark:1", "mark:2"]
    assert [entry.result for entry in harness.log.entries] == ["completed"]


def test_completed_run_closes_brake_once_with_completed_result() -> None:
    harness = Harness(offers=FakeOfferSource((_offer("1"),), events=[]))

    harness.execute()

    assert len(harness.log.entries) == 1
    assert harness.log.entries[0].result == "completed"
    assert harness.log.entries[0].signal is None
    assert harness.blocker.block_calls == []


def test_sin_roles_falla_antes_de_navegar_y_sin_registro() -> None:
    """CB-01: sin roles la búsqueda es de validación; no se abre ni se registra."""
    base = _criteria()
    no_roles = base.model_copy(
        update={"searches": (base.searches[0].model_copy(update={"roles": ()}),)}
    )
    harness = Harness(criteria=FakeCriteriaSource(no_roles))

    with pytest.raises(DomainError) as exc_info:
        harness.execute()

    assert exc_info.value.code == "search.roles.no_roles"
    assert harness.offers is not None
    assert harness.offers.calls == []
    assert harness.log.entries == []


def test_blocked_run_raises_and_does_not_collect_offers() -> None:
    harness = Harness(
        blocker=FakeRunBlocker(blocked=True),
        offers=FakeOfferSource((_offer("1"),), events=[]),
    )

    with pytest.raises(RunBlockedError):
        harness.execute()

    assert harness.offers is not None
    assert harness.offers.calls == []
    assert harness.log.entries == []


def test_blocked_run_does_not_mark() -> None:
    harness = Harness(blocker=FakeRunBlocker(blocked=True))

    with pytest.raises(RunBlockedError):
        harness.execute()

    assert harness.states is not None
    assert harness.states.marks == []


def test_risk_detected_propagates_without_partial_list_or_marks() -> None:
    def _hit_captcha(brake: Any) -> None:
        brake.observe(
            url="https://www.linkedin.com/checkpoint/challenge",
            title="Ficticio",
        )

    events: list[str] = []
    harness = Harness(
        events=events,
        offers=FakeOfferSource(
            (_offer("1"),),
            events=events,
            before_return=_hit_captcha,
        ),
    )

    with pytest.raises(RiskDetectedError):
        harness.execute()

    assert harness.states is not None
    assert harness.states.marks == []
    assert harness.archive.saved == []
    assert events == ["collect"]


def test_risk_detected_blocks_the_next_run_and_logs_the_stop() -> None:
    def _hit_captcha(brake: Any) -> None:
        brake.observe(
            url="https://www.linkedin.com/checkpoint/challenge",
            title="Ficticio",
        )

    harness = Harness(
        offers=FakeOfferSource(
            (_offer("1"),),
            events=[],
            before_return=_hit_captcha,
        ),
    )

    with pytest.raises(RiskDetectedError):
        harness.execute()

    assert harness.blocker.block_calls == ["captcha"]
    assert [entry.result for entry in harness.log.entries] == ["stopped_by_risk"]


def test_saves_the_shortlist_under_today_after_marking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixed_scores(monkeypatch, {"1": 90, "2": 50})
    events: list[str] = []
    harness = Harness(
        events=events,
        offers=FakeOfferSource((_offer("1"), _offer("2")), events=events),
        states=FakeOfferStateStore(frozenset(), events=events),
        archive=FakeShortlistArchive(events=events),
    )

    shortlist = harness.execute()

    assert harness.archive.saved == [(_TODAY, shortlist)]
    assert [offer.linkedin_id for offer in shortlist.offers] == ["1"]
    assert events == ["collect", "mark:1", "mark:2", "save"]


def test_empty_shortlist_is_not_saved(monkeypatch: pytest.MonkeyPatch) -> None:
    _fixed_scores(monkeypatch, {"1": 10})
    harness = Harness(offers=FakeOfferSource((_offer("1"),), events=[]))

    shortlist = harness.execute()

    assert shortlist.offers == ()
    assert harness.archive.saved == []
