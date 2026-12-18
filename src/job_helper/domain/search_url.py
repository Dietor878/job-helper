"""Pasos puros de búsqueda de LinkedIn: consulta, ubicación, fecha y experiencia.

La recolección no construye URLs con parámetros. Abre la página base y escribe
la consulta en la caja de búsqueda; la ubicación, la fecha y el nivel de
experiencia se eligen en los filtros. Los ids de ubicación sirven para validar
la opción elegida, nunca para montar una URL.
"""

from __future__ import annotations

from typing import Final

from pydantic import Field

from job_helper.domain.criteria import Criteria
from job_helper.domain.modality import Modality
from job_helper.domain.model import DomainModel
from job_helper.shared.errors import fail

LINKEDIN_JOBS_SEARCH_URL: Final = "https://www.linkedin.com/jobs/search/"

F_TPR_PREFIX: Final = "f_TPR="

GEO_IDS: Final[dict[str, str]] = {
    "Unión Europea": "91000000",
    "España": "105646813",
    "Polonia": "105072130",
    "Madrid": "100994331",
    "Madrid y alrededores": "90009790",
}

MODALITY_TEXT: Final[dict[Modality, str]] = {
    Modality.REMOTE: "remote",
    Modality.HYBRID: "hybrid",
    Modality.ONSITE: "on-site",
}

DATE_LABELS: Final[dict[str, str]] = {
    "r86400": "Últimas 24 horas",
    "r604800": "Última semana",
    "r2592000": "Último mes",
}

# Casillas de «Nivel de experiencia» en «Todos los filtros», con el texto de la
# interfaz en español de LinkedIn (comprobado en el panel el 2026-12-14). En
# inglés son Entry level, Associate, Mid-Senior level, Director y Executive.
# «Prácticas» no es un nivel: está en «Tipo de empleo».
EXPERIENCE_LABELS: Final[tuple[str, ...]] = (
    "Nivel básico",
    "Administrador",
    "Sénior",
    "Director",
    "Ejecutivo",
)

_ROLES_JOINER: Final = " OR "
_MODALITY_JOINER: Final = " or "


class SearchSteps(DomainModel):
    """Una navegación a la página base y sus interacciones de filtro.

    `query` se escribe en la caja de búsqueda, `location` es el nombre que se
    elige en el filtro de ubicación (o `None`), `posted_within` es el código de
    fecha de `DATE_LABELS` (o cadena vacía) y `experience_levels` son las
    casillas de `EXPERIENCE_LABELS` que se marcan (vacío no filtra por nivel).
    """

    query: str
    location: str | None = Field(default=None)
    posted_within: str
    experience_levels: tuple[str, ...] = ()


def build_search_steps(criteria: Criteria) -> tuple[SearchSteps, ...]:
    """Convierte cada `Search` en un paso, en orden, sin duplicados exactos.

    Como el original (una URL por `Search`), cada `Search` da un solo paso. La caja
    de ubicación admite una sola: una `Search` con más de una ubicación no vacía
    falla con validación y hay que separarla en búsquedas distintas. Sin roles, o
    con una ubicación fuera de `GEO_IDS`, también falla antes de navegar. No usa
    `limits`.
    """
    steps: list[SearchSteps] = []
    seen: set[SearchSteps] = set()
    for search in criteria.searches:
        query = _query(search.roles, search.modalities)
        posted_within = _posted_within_code(search.posted_within)
        step = SearchSteps(
            query=query,
            location=_location(search.locations),
            posted_within=posted_within,
            experience_levels=_experience_levels(search.experience_levels),
        )
        if step in seen:
            continue
        seen.add(step)
        steps.append(step)
    return tuple(steps)


def _query(roles: tuple[str, ...], modalities: tuple[Modality, ...]) -> str:
    clean_roles = tuple(role.strip() for role in roles if role.strip())
    if not clean_roles:
        fail("search.roles", "no_roles")

    roles_text = _ROLES_JOINER.join(clean_roles)
    present = set(modalities)
    modality_text = _MODALITY_JOINER.join(
        text for modality, text in MODALITY_TEXT.items() if modality in present
    )
    return f"{roles_text} {modality_text}" if modality_text else roles_text


def _location(locations: tuple[str, ...]) -> str | None:
    names = tuple(location.strip() for location in locations if location.strip())
    if len(names) > 1:
        fail("search.location", "several_locations")
    for name in names:
        if name not in GEO_IDS:
            fail("search.location", "unknown_location")
    return names[0] if names else None


def _experience_levels(levels: tuple[str, ...]) -> tuple[str, ...]:
    """Quita espacios y repetidos, conserva el orden y valida cada nivel."""
    picked: list[str] = []
    for level in levels:
        name = level.strip()
        if not name or name in picked:
            continue
        if name not in EXPERIENCE_LABELS:
            fail("search.experience_levels", "unknown_experience_level")
        picked.append(name)
    return tuple(picked)


def _posted_within_code(posted_within: str) -> str:
    raw = posted_within.strip()
    while raw.startswith(F_TPR_PREFIX):
        raw = raw[len(F_TPR_PREFIX) :].strip()
    if not raw:
        return ""
    if raw not in DATE_LABELS:
        fail("search.posted_within", "invalid_posted_within")
    return raw
