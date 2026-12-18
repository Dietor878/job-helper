"""Plantillas locales de perfil y criterios en la raíz del repositorio."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
PROFILE_EXAMPLE = ROOT / "profile.example.md"
CRITERIA_EXAMPLE = ROOT / "criteria.example.yaml"
COVER_LETTER_EXAMPLE = ROOT / "cover-letter.example.md"
CV_EXAMPLE = ROOT / "cv.example.md"

TRUST_SIGNALS = [
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
]

PROFILE_HEADERS = [
    "Resumen",
    "Experiencia",
    "Stack",
    "Dominado",
    "En aprendizaje",
    "Idiomas",
    "Qué busco",
    "Qué no quiero",
    "Ejemplos de ofertas ideales",
    "Ejemplos de ofertas que descartaría",
]

PROFILE_BODY_PHRASES = [
    "Ada Martín es una desarrolladora backend de ejemplo y busca trabajo remoto.",
    "Tres años en Ejemplo Software S.L. manteniendo APIs HTTP.",
    "Python y PostgreSQL.",
    "Go.",
    "Español nativo e inglés B2.",
    "Un puesto de backend, remoto, en un equipo de producto.",
    "Guardias, presencial a diario y prácticas.",
    "Backend Python remoto, con salario publicado y empresa con página verificada.",
    "Prácticas presenciales sin salario publicadas por una agencia.",
]

CRITERIA_LITERAL_PHRASES = [
    "Una coincidencia descarta la oferta antes de llegar al modelo.",
    "Si la oferta no publica salario, ese criterio no penaliza.",
    "página verificada",
    "número de empleados",
    "antigüedad de la empresa",
    "agencia de selección o consultora",
    "republicación",
    "euros al año",
]

_KEY_LINE = re.compile(r"^(\s*)([a-z][a-z0-9_]*):\s*")


def _markdown_headers(text: str) -> list[str]:
    headers: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^#{2,3}\s+(.+?)\s*$", line)
        if match:
            headers.append(match.group(1))
    return headers


@pytest.fixture
def ignore_repo(tmp_path: Path) -> Path:
    """Repositorio vacío con el `.gitignore` del proyecto.

    Así la prueba no depende de que la carpeta del proyecto sea un repositorio git.
    """
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    shutil.copy(ROOT / ".gitignore", tmp_path / ".gitignore")
    return tmp_path


def _git_check_ignore(repo: Path, relative_path: str) -> int:
    return subprocess.run(
        ["git", "check-ignore", "-q", relative_path],
        cwd=repo,
        check=False,
    ).returncode


def _lines_before_snake_case_keys_have_comments(text: str) -> None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = _KEY_LINE.match(line)
        if not match:
            continue
        if index == 0:
            raise AssertionError(f"Clave sin comentario previo: {line}")
        previous = lines[index - 1].strip()
        if not previous.startswith("#"):
            raise AssertionError(
                f"La línea anterior a «{line.strip()}» no es comentario: «{previous}»"
            )


def test_profile_example_has_all_sections() -> None:
    text = PROFILE_EXAMPLE.read_text(encoding="utf-8")
    assert _markdown_headers(text) == PROFILE_HEADERS
    for phrase in PROFILE_BODY_PHRASES:
        assert phrase in text


def test_criteria_example_matches_contract() -> None:
    raw = CRITERIA_EXAMPLE.read_text(encoding="utf-8")
    for phrase in CRITERIA_LITERAL_PHRASES:
        assert phrase in raw
    _lines_before_snake_case_keys_have_comments(raw)

    data = yaml.safe_load(raw)
    assert len(data["searches"]) == 2
    search = data["searches"][0]
    assert search["modality"] == "remote"
    assert "modalities" not in search
    assert search["posted_within"] == "f_TPR=r86400"
    second = data["searches"][1]
    assert second["modality"] == ["remote", "hybrid"]
    assert "modalities" not in second
    assert data["accepted_languages"] == ["español", "inglés"]

    limits = data["limits"]
    assert limits["max_searches"] == 3
    assert limits["max_offers_opened"] == 30
    assert limits["max_profiles_visited"] == 3
    assert limits["fit_threshold"] == 70

    rubric = data["rubric"]
    assert rubric == {
        "stack_fit": 30,
        "seniority": 15,
        "modality_and_location": 15,
        "salary": 15,
        "company_trust": 15,
        "company_size": 10,
    }
    assert sum(rubric.values()) == 100

    exclusions = data["exclusions"]
    assert exclusions["required_languages"] == []
    for key in (
        "title_words",
        "description_words",
        "technologies",
        "seniority",
        "companies",
        "sectors",
        "contract_types",
    ):
        assert exclusions[key], f"La lista de exclusión «{key}» está vacía"

    assert data["preferences"]["modality"] == "remote"
    assert data["preferences"]["desired_seniority"] == "mid"
    assert data["preferences"]["company_trust_signals"] == TRUST_SIGNALS
    assert data["rules"]["company_trust_signals"] == TRUST_SIGNALS
    assert data["rules"]["missing_salary_does_not_penalize"] is True


def test_real_profile_and_criteria_are_ignored(ignore_repo: Path) -> None:
    assert _git_check_ignore(ignore_repo, "profile.md") == 0
    assert _git_check_ignore(ignore_repo, "criteria.yaml") == 0
    assert _git_check_ignore(ignore_repo, "cover-letter.md") == 0
    assert _git_check_ignore(ignore_repo, "cv.md") == 0


def test_example_templates_are_not_ignored(ignore_repo: Path) -> None:
    assert _git_check_ignore(ignore_repo, "profile.example.md") == 1
    assert _git_check_ignore(ignore_repo, "criteria.example.yaml") == 1
    assert _git_check_ignore(ignore_repo, "cover-letter.example.md") == 1
    assert _git_check_ignore(ignore_repo, "cv.example.md") == 1


def test_gitignore_lists_the_real_letter_and_cv() -> None:
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert "cover-letter.md" in lines
    assert "cv.md" in lines


def test_letter_and_cv_examples_are_fictitious_and_explain_the_copy() -> None:
    for path, copy in (
        (COVER_LETTER_EXAMPLE, "cover-letter.md"),
        (CV_EXAMPLE, "cv.md"),
    ):
        text = path.read_text(encoding="utf-8")
        assert text.startswith("<!--")
        assert f"Cópia{'la' if copy.startswith('cover') else 'lo'} como {copy}" in text
        assert "Ada Martín" in text
        assert "example.invalid" in text
        assert "Ejemplo Software S.L." in text
