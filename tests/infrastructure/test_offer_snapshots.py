"""Pruebas de `JsonOfferSnapshotStore` en un directorio temporal."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality
from job_helper.infrastructure.storage.offer_snapshots import (
    JsonOfferSnapshotStore,
    OfferSnapshotLoadError,
)

_CONTACT = "Contacto Ficticio <contacto@example.invalid>"


def _offer(linkedin_id: str = "4500000001") -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Python",
        company="Empresa Ficticia S.L.",
        modality=Modality.HYBRID,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid",
        description="Descripción ficticia.",
        hiring_contact=_CONTACT,
        salary=AnnualSalary(minimum=40000, maximum=50000),
        company_trust_signals=("verified_page",),
        company_size=(11, 50),
    )


def test_save_and_load_round_trip_without_contact(tmp_path: Path) -> None:
    store = JsonOfferSnapshotStore(tmp_path / "offer-snapshots")

    store.save(_offer())
    loaded = store.load("4500000001")

    assert loaded == _offer().model_copy(update={"hiring_contact": None})
    raw = (tmp_path / "offer-snapshots" / "4500000001.json").read_text(encoding="utf-8")
    assert _CONTACT not in raw
    assert "hiring_contact" not in json.loads(raw)


def test_save_replaces_the_previous_snapshot(tmp_path: Path) -> None:
    store = JsonOfferSnapshotStore(tmp_path)
    store.save(_offer())

    store.save(_offer().model_copy(update={"title": "Backend Go"}))

    loaded = store.load("4500000001")
    assert loaded is not None
    assert loaded.title == "Backend Go"


def test_missing_snapshot_is_none(tmp_path: Path) -> None:
    assert JsonOfferSnapshotStore(tmp_path).load("4500000001") is None


@pytest.mark.parametrize("linkedin_id", ["../fuera", "a/b", "", "x" * 65])
def test_unsafe_ids_are_neither_saved_nor_loaded(
    tmp_path: Path, linkedin_id: str
) -> None:
    store = JsonOfferSnapshotStore(tmp_path / "snap")

    store.save(_offer().model_copy(update={"linkedin_id": linkedin_id}))

    assert store.load(linkedin_id) is None
    assert not (tmp_path / "snap").exists()
    assert not (tmp_path / "fuera.json").exists()


def test_damaged_snapshot_raises_without_content(tmp_path: Path) -> None:
    (tmp_path / "4500000001.json").write_text("{no es json", encoding="utf-8")

    with pytest.raises(OfferSnapshotLoadError) as caught:
        JsonOfferSnapshotStore(tmp_path).load("4500000001")

    assert "no es json" not in str(caught.value)
    assert "4500000001" not in str(caught.value)
