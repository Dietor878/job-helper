"""Puerto de escritura de la carta y el CV generados para una oferta."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from job_helper.domain.application_document import DocumentKind


@runtime_checkable
class ApplicationDocumentStore(Protocol):
    """Guarda el documento de una oferta y devuelve su ruta.

    Si ya existe un documento del mismo tipo para la oferta, lo reemplaza.
    """

    def save(self, linkedin_id: str, kind: DocumentKind, text: str) -> Path: ...
