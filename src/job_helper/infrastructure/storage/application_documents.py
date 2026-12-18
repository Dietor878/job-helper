"""Carta y CV generados, en `data/applications/<id>/`.

`cover-letter.md` y `cv.md` dentro de la carpeta de la oferta. Una nueva
generación reemplaza el fichero anterior del mismo tipo.
"""

from __future__ import annotations

from pathlib import Path

from job_helper.domain.application_document import DocumentKind
from job_helper.infrastructure.storage.private_file import (
    is_safe_name,
    write_private_text,
)


class FileApplicationDocumentStore:
    """Satisface el puerto `ApplicationDocumentStore` con ficheros Markdown."""

    def __init__(self, directory: str | Path = "data/applications") -> None:
        self._directory = Path(directory)

    def save(self, linkedin_id: str, kind: DocumentKind, text: str) -> Path:
        if not is_safe_name(linkedin_id):
            raise ValueError("El id de la oferta no sirve como nombre de carpeta.")
        path = (self._directory / linkedin_id / f"{kind.value}.md").resolve()
        write_private_text(path, text)
        return path
