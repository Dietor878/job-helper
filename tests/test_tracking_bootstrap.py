"""Pruebas de la composición del seguimiento y de las listas guardadas.

Usan ficheros reales en un directorio temporal; no abren Chrome ni LinkedIn.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from job_helper import bootstrap
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.storage.shortlist_archive import JsonShortlistArchive


def _scored(linkedin_id: str, total: int) -> ScoredOffer:
    return ScoredOffer(
        linkedin_id=linkedin_id,
        title="Junior AI Engineer",
        company="Ejemplo Software S.L.",
        modality=Modality.HYBRID,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid (Híbrido)",
        company_trust_signals=(),
        company_size=(11, 50),
        fit=FitScore(
            stack_fit=total,
            seniority=total,
            modality_and_location=total,
            salary=total,
            company_trust=total,
            company_size=total,
            total=total,
        ),
    )


def test_marked_offer_appears_with_data_from_the_saved_list(tmp_path: Path) -> None:
    data = tmp_path / "data"
    JsonShortlistArchive(data / "shortlists").save(
        date(2026, 12, 9), Shortlist(offers=(_scored("4496177439", 72),))
    )

    linkedin_id = bootstrap.track_offer_state(
        data_dir=data,
        offer="https://www.linkedin.com/jobs/view/4496177439/?trk=x",
        state="aplicado",
    )
    (application,) = bootstrap.list_tracked_applications(data_dir=data)

    assert linkedin_id == "4496177439"
    assert application.state is OfferState.APLICADO
    assert application.title == "Junior AI Engineer"
    assert application.total == 72


def test_saved_lists_come_newest_first(tmp_path: Path) -> None:
    archive = JsonShortlistArchive(tmp_path / "shortlists")
    for day in (7, 9, 8):
        archive.save(date(2026, 12, day), Shortlist(offers=(_scored(str(day), 70),)))

    saved = bootstrap.list_saved_daily_shortlists(data_dir=tmp_path, days=2)

    assert [item.day.day for item in saved] == [9, 8]


def test_invalid_state_is_a_safe_message_and_writes_nothing(tmp_path: Path) -> None:
    with pytest.raises(bootstrap.DailyShortlistError) as error:
        bootstrap.track_offer_state(
            data_dir=tmp_path, offer="4496177439", state="contratado"
        )

    assert "interesa, aplicado, entrevista" in error.value.message
    assert bootstrap.list_tracked_applications(data_dir=tmp_path) == ()


def test_damaged_saved_list_is_reported_by_file_name(tmp_path: Path) -> None:
    folder = tmp_path / "shortlists"
    folder.mkdir()
    (folder / "2026-12-09.json").write_text("{roto", encoding="utf-8")

    with pytest.raises(bootstrap.DailyShortlistError) as error:
        bootstrap.list_saved_daily_shortlists(data_dir=tmp_path)

    assert "2026-12-09.json" in error.value.message
    assert "{roto" not in error.value.message
