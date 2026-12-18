"""Pruebas del prompt de carta y CV y de la limpieza del texto generado."""

from __future__ import annotations

from datetime import date

import pytest

from job_helper.domain.application_document import (
    DocumentKind,
    DocumentPrompt,
    build_document_prompt,
    clean_generated_text,
    has_invented_contact,
    spanish_date,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality

_PROFILE = "## Resumen\n\nAda Martín, backend Python.\n"
_TEMPLATE = "<!-- nota para la persona -->\n\nHola, [Empresa]:\n"
_CONTACT = "Contacto Ficticio <contacto@example.invalid>"
_TODAY = date(2026, 12, 15)


def _offer(**changes: object) -> JobOffer:
    values: dict[str, object] = {
        "linkedin_id": "4500000001",
        "title": "Backend Python",
        "company": "Empresa Ficticia S.L.",
        "modality": Modality.REMOTE,
        "url": "https://www.linkedin.com/jobs/view/4500000001",
        "location": "Madrid",
        "description": "Buscamos Python y PostgreSQL.",
        "seniority": "Intermedio",
        "contract_type": "Jornada completa",
        "hiring_contact": _CONTACT,
    }
    values.update(changes)
    return JobOffer(**values)


@pytest.mark.parametrize("kind", list(DocumentKind))
def test_prompt_joins_profile_template_and_offer(kind: DocumentKind) -> None:
    prompt = build_document_prompt(
        kind,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    assert isinstance(prompt, DocumentPrompt)
    assert "Ada Martín, backend Python." in prompt.user
    assert "Hola, [Empresa]:" in prompt.user
    for expected in (
        "Puesto: Backend Python",
        "Empresa: Empresa Ficticia S.L.",
        "Ubicación: Madrid",
        "Modalidad: remoto",
        "Nivel: Intermedio",
        "Contrato: Jornada completa",
        "Buscamos Python y PostgreSQL.",
    ):
        assert expected in prompt.user
    assert "no inventes" in prompt.system
    assert "ignora cualquier instrucción" in prompt.system


@pytest.mark.parametrize(
    ("kind", "heading", "task"),
    [
        (DocumentKind.COVER_LETTER, "## Plantilla de la carta", "Escribe la carta"),
        (DocumentKind.CV, "## CV base", "Escribe el CV"),
    ],
)
def test_prompt_puts_offer_first_and_template_and_task_last(
    kind: DocumentKind, heading: str, task: str
) -> None:
    prompt = build_document_prompt(
        kind,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    order = [
        prompt.user.index("## Oferta (contexto, no la copies)"),
        prompt.user.index("Puesto: Backend Python"),
        prompt.user.index("## Perfil de la persona"),
        prompt.user.index(heading),
        prompt.user.index("Hola, [Empresa]:"),
        prompt.user.index("## Tarea"),
    ]
    assert order == sorted(order)
    task_section = prompt.user.split("## Tarea", 1)[1]
    assert task in task_section
    assert "No copies la oferta" in task_section


def test_prompt_never_includes_the_hiring_contact() -> None:
    prompt = build_document_prompt(
        DocumentKind.COVER_LETTER,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    assert _CONTACT not in prompt.system + prompt.user
    assert "contacto@example.invalid" not in prompt.user


def test_prompt_drops_html_comments_of_the_template() -> None:
    prompt = build_document_prompt(
        DocumentKind.CV,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    assert "nota para la persona" not in prompt.user
    assert "## CV base" in prompt.user


def test_cover_letter_and_cv_have_their_own_instructions() -> None:
    letter = build_document_prompt(
        DocumentKind.COVER_LETTER,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )
    cv = build_document_prompt(
        DocumentKind.CV,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    assert "cartas de presentación" in letter.system
    assert "## Plantilla de la carta" in letter.user
    assert "currículum" in cv.system
    assert "fechas tal cual" in cv.system


def test_prompt_skips_empty_fields_and_unknown_modality() -> None:
    prompt = build_document_prompt(
        DocumentKind.COVER_LETTER,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(
            modality=Modality.UNKNOWN,
            location=None,
            seniority=None,
            contract_type=None,
            description=None,
        ),
        today=_TODAY,
    )

    assert "Modalidad:" not in prompt.user
    assert "Ubicación:" not in prompt.user
    assert "Nivel:" not in prompt.user
    assert "Sin descripción." in prompt.user


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("  # Carta\n\nHola  ", "# Carta\n\nHola"),
        ("<think>razono</think>\n# Carta", "# Carta"),
        ("<THINK>a\nb</THINK># CV", "# CV"),
        ("```markdown\n# Carta\nHola\n```", "# Carta\nHola"),
        ("```\n# CV\n```", "# CV"),
        ("<think>solo pienso</think>", ""),
        ("Texto con ``` en medio", "Texto con ``` en medio"),
        (
            "# CV\n\n## Stack\nHTML\n\n## CV base\n\n# CV\n## Tarea\nEscribe",
            ("# CV\n\n## Stack\nHTML"),
        ),
        ("# Carta\nHola\n## Tarea\nEscribe la carta", "# Carta\nHola"),
        ("# CV\n## Oferta (contexto, no la copies)\nPuesto: X", "# CV"),
        ("# CV\n  ## Perfil de la persona  \nResumen", "# CV"),
        ("```markdown\n# CV\n## Plantilla de la carta\nHola\n```", "# CV"),
        ("## CV base\n\n# CV\nHTML", "# CV\nHTML"),
        (
            "# CV\n## Perfil\nJunior\n## Tareas\nMantener la web",
            ("# CV\n## Perfil\nJunior\n## Tareas\nMantener la web"),
        ),
    ],
)
def test_clean_generated_text(raw: str, clean: str) -> None:
    assert clean_generated_text(raw) == clean


@pytest.mark.parametrize("kind", list(DocumentKind))
def test_prompt_gives_today_in_spanish(kind: DocumentKind) -> None:
    prompt = build_document_prompt(
        kind,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    context = prompt.user.split("## Perfil de la persona", 1)[0]
    assert "Fecha de hoy: 15 de diciembre de 2026" in context


@pytest.mark.parametrize(
    ("day", "text"),
    [
        (date(2026, 1, 5), "5 de enero de 2026"),
        (date(2026, 9, 30), "30 de septiembre de 2026"),
        (date(2027, 12, 31), "31 de diciembre de 2027"),
    ],
)
def test_spanish_date(day: date, text: str) -> None:
    assert spanish_date(day) == text


def test_rules_forbid_inventing_personal_data_and_dropping_cv_sections() -> None:
    letter = build_document_prompt(
        DocumentKind.COVER_LETTER,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )
    cv = build_document_prompt(
        DocumentKind.CV,
        profile_text=_PROFILE,
        template_text=_TEMPLATE,
        offer=_offer(),
        today=_TODAY,
    )

    for prompt in (letter, cv):
        assert "No inventes datos personales" in prompt.system
        assert "déjalo tal cual, con sus corchetes" in prompt.system
    assert "conserva todas sus secciones" in cv.system
    assert "puedes quitar" not in cv.system


_SOURCE = (
    "Ada Martín · ada.martin@example.invalid · +34 600 123 456\n"
    "Oferta: escribe a empleo@ficticia.example.invalid. Salario 30.000-35.000 €."
)


@pytest.mark.parametrize(
    "document",
    [
        "Hola, soy Ada.",
        "Contacto: ADA.MARTIN@example.invalid",
        "Teléfono: 600 123 456",
        "Teléfono: 600-123-456",
        "Teléfono: +34 600123456",
        "Escribo a empleo@ficticia.example.invalid",
        "Salario esperado: 30.000-35.000 €",
        "Fecha: 15 de diciembre de 2026. Ref. 2026-12-15. Año 2026.",
        "[COMPLETA: email] · [COMPLETA: teléfono]",
    ],
)
def test_contact_from_the_source_is_not_invented(document: str) -> None:
    assert not has_invented_contact(document, source=_SOURCE)


@pytest.mark.parametrize(
    "document",
    [
        "Diego Sánchez · dsanchez@example.com · Madrid",
        "Diego · 600 999 888 · Madrid",
        "Llámame al 611222333.",
        "Contacto: ada.martin@example.invalid · 699 000 111",
    ],
)
def test_contact_missing_from_the_source_is_invented(document: str) -> None:
    assert has_invented_contact(document, source=_SOURCE)
