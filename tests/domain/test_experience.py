"""Pruebas de required_experience_years."""

import pytest

from job_helper.domain.experience import required_experience_years


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Requisitos: 5 años de experiencia en Java.", 5),
        ("Buscamos 3+ años de experiencia con React", 3),
        ("Se valora +4 años desarrollando APIs", 4),
        ("Experiencia mínima de 2 años en Python.", 2),
        ("Experiencia: 3 años", 3),
        ("Al menos 4 años programando en Go.", 4),
        ("Mínimo 3 años trabajando con microservicios", 3),
        ("Entre 3 y 5 años de experiencia", 3),
        ("3-5 años de experiencia en backend", 3),
        ("De 1 a 2 años de experiencia", 1),
        ("3 o más años de experiencia", 3),
        ("Tres años de experiencia en Node", 3),
        ("Un año de experiencia en desarrollo web", 1),
        ("At least 5 years of experience with Python.", 5),
        ("5+ years experience in backend development", 5),
        ("3 years' experience with TypeScript", 3),
        ("Minimum of 4 years building web apps", 4),
        ("Five years of experience required", 5),
        ("5 or more years of experience", 5),
        ("EXPERIENCIA MÍNIMA: 6 AÑOS", 6),
    ],
)
def test_detects_required_years(text: str, expected: int) -> None:
    assert required_experience_years(text) == expected


def test_returns_the_highest_requirement() -> None:
    text = "1 año de experiencia en React y 5 años de experiencia en Java."
    assert required_experience_years(text) == 5


@pytest.mark.parametrize(
    "text",
    [
        "APIs HTTP en Python.",
        "",
        "Sin experiencia previa. Te formamos.",
        "Contrato de 2 años con posibilidad de renovación.",
        "Plan de carrera: en 2 años podrás liderar un equipo.",
        "Somos una empresa con 8 años de experiencia en el sector.",
        "Con más de 20 años de experiencia en consultoría tecnológica.",
        "Llevamos 5 años de experiencia ayudando a startups.",
        "Experiencia de 1,5 años en Angular",
        "Valorable experiencia en Docker. Proyecto de 3 años.",
        "Trabajarás con desarrolladores senior durante 2 años",
        "Experiencia en 2023 con 100 años de historia",
    ],
)
def test_ignores_mentions_that_are_not_requirements(text: str) -> None:
    assert required_experience_years(text) is None
