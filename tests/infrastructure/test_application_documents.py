"""Pruebas de `FileApplicationDocumentStore` en un directorio temporal."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.domain.application_document import DocumentKind
from job_helper.infrastructure.storage.application_documents import (
    FileApplicationDocumentStore,
)


@pytest.mark.parametrize(
    ("kind", "name"),
    [(DocumentKind.COVER_LETTER, "cover-letter.md"), (DocumentKind.CV, "cv.md")],
)
def test_saves_under_the_offer_folder(
    tmp_path: Path, kind: DocumentKind, name: str
) -> None:
    store = FileApplicationDocumentStore(tmp_path / "applications")

    path = store.save("4500000001", kind, "# Documento ñ\n")

    assert path == (tmp_path / "applications" / "4500000001" / name).resolve()
    assert path.read_text(encoding="utf-8") == "# Documento ñ\n"


def test_new_generation_replaces_the_file(tmp_path: Path) -> None:
    store = FileApplicationDocumentStore(tmp_path)
    store.save("4500000001", DocumentKind.CV, "primera versión, más larga\n")

    path = store.save("4500000001", DocumentKind.CV, "segunda\n")

    assert path.read_text(encoding="utf-8") == "segunda\n"


@pytest.mark.parametrize("linkedin_id", ["../fuera", "a/b", ""])
def test_unsafe_id_is_rejected(tmp_path: Path, linkedin_id: str) -> None:
    with pytest.raises(ValueError):
        FileApplicationDocumentStore(tmp_path / "apps").save(
            linkedin_id, DocumentKind.CV, "texto"
        )

    assert not (tmp_path / "apps").exists()
