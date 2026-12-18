"""Pruebas de las plantillas `cover-letter.md` y `cv.md`."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.domain.application_document import DocumentKind
from job_helper.infrastructure.storage.document_templates import (
    TEMPLATE_FILES,
    FileDocumentTemplateSource,
    TemplateLoadError,
    example_name,
)


def test_file_names() -> None:
    assert TEMPLATE_FILES == {
        DocumentKind.COVER_LETTER: "cover-letter.md",
        DocumentKind.CV: "cv.md",
    }
    assert example_name("cover-letter.md") == "cover-letter.example.md"
    assert example_name("cv.md") == "cv.example.md"


@pytest.mark.parametrize("kind", list(DocumentKind))
def test_loads_each_template(tmp_path: Path, kind: DocumentKind) -> None:
    (tmp_path / TEMPLATE_FILES[kind]).write_text("Plantilla ñ\n", encoding="utf-8")

    assert FileDocumentTemplateSource(tmp_path).load(kind) == "Plantilla ñ\n"


@pytest.mark.parametrize("kind", list(DocumentKind))
def test_missing_template_names_the_example(tmp_path: Path, kind: DocumentKind) -> None:
    with pytest.raises(TemplateLoadError) as caught:
        FileDocumentTemplateSource(tmp_path).load(kind)

    name = TEMPLATE_FILES[kind]
    assert str(caught.value) == (
        f"Falta {name} en la raíz del proyecto. Copia {example_name(name)} "
        f"como {name} y ajústalo."
    )


def test_empty_template_fails(tmp_path: Path) -> None:
    (tmp_path / "cv.md").write_text("  \n", encoding="utf-8")

    with pytest.raises(TemplateLoadError, match="cv.md está vacío"):
        FileDocumentTemplateSource(tmp_path).load(DocumentKind.CV)
