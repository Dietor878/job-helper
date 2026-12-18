"""Puerto del modelo de lenguaje que redacta la carta y el CV."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.application_document import DocumentPrompt


@runtime_checkable
class TextGenerator(Protocol):
    """Devuelve el texto que el modelo genera para el prompt.

    Un fallo de conexión o de formato lanza error técnico sin el prompt.
    """

    def generate(self, prompt: DocumentPrompt) -> str: ...
