"""Plantillas locales de carta y CV: `cover-letter.md` y `cv.md` en la raíz.

Las plantillas versionadas son `cover-letter.example.md` y `cv.example.md`, con
datos ficticios. La persona las copia sin `.example` y las ajusta; esas copias
no se versionan.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from job_helper.domain.application_document import DocumentKind

TEMPLATE_FILES: Final[dict[DocumentKind, str]] = {
    DocumentKind.COVER_LETTER: "cover-letter.md",
    DocumentKind.CV: "cv.md",
}


class TemplateLoadError(Exception):
    """Falta la plantilla o no se puede leer. Nombra el fichero, no su contenido."""


def example_name(file_name: str) -> str:
    """`cv.md` → `cv.example.md`."""
    stem, _, suffix = file_name.rpartition(".")
    return f"{stem}.example.{suffix}"


class FileDocumentTemplateSource:
    """Satisface el puerto `DocumentTemplateSource` leyendo la raíz del proyecto."""

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)

    def load(self, kind: DocumentKind) -> str:
        name = TEMPLATE_FILES[kind]
        path = self._root / name
        if not path.is_file():
            raise TemplateLoadError(
                f"Falta {name} en la raíz del proyecto. Copia {example_name(name)} "
                f"como {name} y ajústalo."
            )
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as cause:
            raise TemplateLoadError(f"No se pudo leer {name}.") from cause
        if not text.strip():
            raise TemplateLoadError(f"{name} está vacío.")
        return text
