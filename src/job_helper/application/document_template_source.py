"""Puerto de lectura de las plantillas de carta y CV de la persona."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.application_document import DocumentKind


@runtime_checkable
class DocumentTemplateSource(Protocol):
    """Devuelve el texto de la plantilla. Un fallo de lectura lanza error técnico."""

    def load(self, kind: DocumentKind) -> str: ...
