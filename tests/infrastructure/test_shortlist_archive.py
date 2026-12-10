"""Pruebas del archivo JSON de listas diarias en un directorio temporal."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.storage.shortlist_archive import (
    JsonShortlistArchive,
    ShortlistArchiveError,
)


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


_DAY = date(2026, 12, 9)


def test_saved_list_round_trips(tmp_path: Path) -> None:
    archive = JsonShortlistArchive(tmp_path / "shortlists")
    shortlist = Shortlist(offers=(_scored("1", 72), _scored("2", 66)))

    archive.save(_DAY, shortlist)

    (saved,) = archive.load_all()
    assert saved.day == _DAY
    assert saved.offers == shortlist.offers
    assert (tmp_path / "shortlists" / "2026-12-09.json").is_file()
    assert not list((tmp_path / "shortlists").glob("*.tmp"))


def test_two_runs_on_the_same_day_are_merged(tmp_path: Path) -> None:
    archive = JsonShortlistArchive(tmp_path)

    archive.save(_DAY, Shortlist(offers=(_scored("1", 72),)))
    archive.save(_DAY, Shortlist(offers=(_scored("2", 80),)))

    (saved,) = archive.load_all()
    assert [offer.linkedin_id for offer in saved.offers] == ["2", "1"]


def test_load_all_returns_newest_first_and_ignores_other_files(tmp_path: Path) -> None:
    archive = JsonShortlistArchive(tmp_path)
    archive.save(date(2026, 12, 7), Shortlist(offers=(_scored("1", 70),)))
    archive.save(date(2026, 12, 9), Shortlist(offers=(_scored("2", 70),)))
    (tmp_path / "notas.txt").write_text("ajeno", encoding="utf-8")

    assert [saved.day.day for saved in archive.load_all()] == [9, 7]


def test_missing_directory_gives_no_lists(tmp_path: Path) -> None:
    assert JsonShortlistArchive(tmp_path / "no-existe").load_all() == ()


def test_damaged_file_names_the_file_but_not_its_content(tmp_path: Path) -> None:
    (tmp_path / "2026-12-09.json").write_text("contenido-secreto", encoding="utf-8")

    with pytest.raises(ShortlistArchiveError) as error:
        JsonShortlistArchive(tmp_path).load_all()

    assert "2026-12-09.json" in str(error.value)
    assert "contenido-secreto" not in str(error.value)
    assert error.value.__cause__ is not None


def test_hiring_contact_has_no_field_in_the_saved_file(tmp_path: Path) -> None:
    archive = JsonShortlistArchive(tmp_path)
    archive.save(_DAY, Shortlist(offers=(_scored("1", 72),)))

    text = (tmp_path / "2026-12-09.json").read_text(encoding="utf-8")

    assert "hiring_contact" not in text
