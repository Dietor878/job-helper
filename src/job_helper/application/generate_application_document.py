"""Caso de uso: carta de presentación o CV personalizado para una oferta.

Lee el snapshot de la oferta, la plantilla de la persona y su perfil, pide el
texto al modelo y lo guarda. No envía nada: la persona revisa el documento
antes de usarlo. El ID se valida antes de leer ningún fichero. Si el modelo
escribe un email o un teléfono que no recibió, el documento no se guarda.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from job_helper.application.application_document_store import (
    ApplicationDocumentStore,
)
from job_helper.application.document_template_source import DocumentTemplateSource
from job_helper.application.offer_snapshot_store import OfferSnapshotStore
from job_helper.application.profile_source import ProfileSource
from job_helper.application.text_generator import TextGenerator
from job_helper.domain.application_document import (
    DocumentKind,
    build_document_prompt,
    clean_generated_text,
    has_invented_contact,
)
from job_helper.domain.offer_id import parse_offer_id
from job_helper.shared.errors import fail


@dataclass(frozen=True, slots=True)
class GenerateApplicationDocumentCommand:
    offer_id: str
    kind: DocumentKind


def generate_application_document(
    *,
    profile: ProfileSource,
    snapshots: OfferSnapshotStore,
    templates: DocumentTemplateSource,
    generator: TextGenerator,
    documents: ApplicationDocumentStore,
    today: Callable[[], date],
) -> Callable[[GenerateApplicationDocumentCommand], Path]:
    def execute(command: GenerateApplicationDocumentCommand) -> Path:
        linkedin_id = parse_offer_id(command.offer_id)
        offer = snapshots.load(linkedin_id)
        if offer is None:
            fail("offer.snapshot", "snapshot_not_found")
        template_text = templates.load(command.kind)
        profile_text = profile.load()

        prompt = build_document_prompt(
            command.kind,
            profile_text=profile_text,
            template_text=template_text,
            offer=offer,
            today=today(),
        )
        text = clean_generated_text(generator.generate(prompt))
        if not text:
            fail("document.text", "empty_generation")
        if has_invented_contact(text, source=prompt.system + "\n" + prompt.user):
            fail("document.text", "invented_contact")
        return documents.save(linkedin_id, command.kind, text + "\n")

    return execute
