"""Pruebas del caso de uso `generate_application_document` con dobles."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from job_helper.application.generate_application_document import (
    GenerateApplicationDocumentCommand,
    generate_application_document,
)
from job_helper.domain.application_document import DocumentKind, DocumentPrompt
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.shared.errors import DomainError, Kind

_OFFER = JobOffer(
    linkedin_id="4500000001",
    title="Backend Python",
    company="Empresa Ficticia S.L.",
    modality=Modality.REMOTE,
    url="https://www.linkedin.com/jobs/view/4500000001",
    description="Buscamos Python.",
)


class FakeProfile:
    def __init__(self) -> None:
        self.calls = 0

    def load(self) -> str:
        self.calls += 1
        return "Perfil ficticio de Ada Martín."


class FakeSnapshots:
    def __init__(self, offers: dict[str, JobOffer]) -> None:
        self.offers = offers
        self.loads: list[str] = []

    def save(self, offer: JobOffer) -> None:
        raise AssertionError("La generación no escribe snapshots")

    def load(self, linkedin_id: str) -> JobOffer | None:
        self.loads.append(linkedin_id)
        return self.offers.get(linkedin_id)


class FakeTemplates:
    def __init__(self) -> None:
        self.kinds: list[DocumentKind] = []

    def load(self, kind: DocumentKind) -> str:
        self.kinds.append(kind)
        return f"Plantilla {kind.value}"


class FakeGenerator:
    def __init__(self, answer: str = "```markdown\n# Documento\n```") -> None:
        self.answer = answer
        self.prompts: list[DocumentPrompt] = []

    def generate(self, prompt: DocumentPrompt) -> str:
        self.prompts.append(prompt)
        return self.answer


class FakeDocuments:
    def __init__(self) -> None:
        self.saved: list[tuple[str, DocumentKind, str]] = []

    def save(self, linkedin_id: str, kind: DocumentKind, text: str) -> Path:
        self.saved.append((linkedin_id, kind, text))
        return Path("data") / "applications" / linkedin_id / f"{kind.value}.md"


def _use_case(
    generator: FakeGenerator | None = None,
) -> tuple[object, FakeSnapshots, FakeTemplates, FakeGenerator, FakeDocuments]:
    snapshots = FakeSnapshots({"4500000001": _OFFER})
    templates = FakeTemplates()
    generator = generator or FakeGenerator()
    documents = FakeDocuments()
    use_case = generate_application_document(
        profile=FakeProfile(),
        snapshots=snapshots,
        templates=templates,
        generator=generator,
        documents=documents,
        today=lambda: date(2026, 12, 15),
    )
    return use_case, snapshots, templates, generator, documents


@pytest.mark.parametrize("kind", list(DocumentKind))
def test_generates_and_saves_the_clean_text(kind: DocumentKind) -> None:
    use_case, snapshots, templates, generator, documents = _use_case()

    path = use_case(  # type: ignore[operator]
        GenerateApplicationDocumentCommand(offer_id=" 4500000001", kind=kind)
    )

    assert path == Path("data") / "applications" / "4500000001" / f"{kind.value}.md"
    assert snapshots.loads == ["4500000001"]
    assert templates.kinds == [kind]
    assert "Perfil ficticio de Ada Martín." in generator.prompts[0].user
    assert f"Plantilla {kind.value}" in generator.prompts[0].user
    assert "Buscamos Python." in generator.prompts[0].user
    assert "Fecha de hoy: 15 de diciembre de 2026" in generator.prompts[0].user
    assert documents.saved == [("4500000001", kind, "# Documento\n")]


def test_missing_snapshot_fails_before_calling_the_model() -> None:
    use_case, _, templates, generator, documents = _use_case()

    with pytest.raises(DomainError) as caught:
        use_case(  # type: ignore[operator]
            GenerateApplicationDocumentCommand(
                offer_id="4599999999", kind=DocumentKind.CV
            )
        )

    assert caught.value.kind is Kind.NOT_FOUND
    assert "data/offer-snapshots/" in caught.value.message
    assert templates.kinds == []
    assert generator.prompts == []
    assert documents.saved == []


def test_invalid_id_fails_before_reading_anything() -> None:
    use_case, snapshots, _, generator, _ = _use_case()

    with pytest.raises(DomainError):
        use_case(  # type: ignore[operator]
            GenerateApplicationDocumentCommand(
                offer_id="../../etc", kind=DocumentKind.CV
            )
        )

    assert snapshots.loads == []
    assert generator.prompts == []


def test_empty_answer_is_not_saved() -> None:
    use_case, _, _, _, documents = _use_case(FakeGenerator("<think>nada</think>  "))

    with pytest.raises(DomainError) as caught:
        use_case(  # type: ignore[operator]
            GenerateApplicationDocumentCommand(
                offer_id="4500000001", kind=DocumentKind.COVER_LETTER
            )
        )

    assert caught.value.code == "document.text.empty_generation"
    assert documents.saved == []


@pytest.mark.parametrize("kind", list(DocumentKind))
def test_invented_contact_is_not_saved(kind: DocumentKind) -> None:
    use_case, _, _, _, documents = _use_case(
        FakeGenerator("Ada Martín · ada.inventada@example.com · 600 999 888")
    )

    with pytest.raises(DomainError) as caught:
        use_case(  # type: ignore[operator]
            GenerateApplicationDocumentCommand(offer_id="4500000001", kind=kind)
        )

    assert caught.value.code == "document.text.invented_contact"
    assert "ada.inventada" not in caught.value.message
    assert "600 999 888" not in caught.value.message
    assert documents.saved == []


def test_contact_from_the_profile_is_saved() -> None:
    class ProfileWithContact(FakeProfile):
        def load(self) -> str:
            return "Ada Martín · ada.martin@example.invalid · 600 123 456"

    documents = FakeDocuments()
    use_case = generate_application_document(
        profile=ProfileWithContact(),
        snapshots=FakeSnapshots({"4500000001": _OFFER}),
        templates=FakeTemplates(),
        generator=FakeGenerator("Ada · ada.martin@example.invalid · +34 600 123 456"),
        documents=documents,
        today=lambda: date(2026, 12, 15),
    )

    use_case(
        GenerateApplicationDocumentCommand(
            offer_id="4500000001", kind=DocumentKind.COVER_LETTER
        )
    )

    assert documents.saved == [
        (
            "4500000001",
            DocumentKind.COVER_LETTER,
            "Ada · ada.martin@example.invalid · +34 600 123 456\n",
        )
    ]
