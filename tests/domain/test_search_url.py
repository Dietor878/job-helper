"""Pruebas de los pasos de búsqueda (escenarios 1 y 2, CB-01 a CB-05, TASK-03).

`build_search_steps` no construye URLs con parámetros: cada `Search` da un paso
con la consulta escrita, la ubicación elegida en el filtro y el código de fecha.
Las pruebas comprueban que ninguna URL que el código construye lleva
`keywords`, `geoId`, `f_TPR` ni `f_WT`.
"""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import parse_qs, urlsplit

import pytest

from job_helper.domain import search_url
from job_helper.domain.criteria import (
    CompanySize,
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rubric,
    Rules,
    SalaryPreference,
    Search,
)
from job_helper.domain.modality import Modality
from job_helper.domain.search_url import (
    DATE_LABELS,
    EXPERIENCE_LABELS,
    GEO_IDS,
    LINKEDIN_JOBS_SEARCH_URL,
    MODALITY_TEXT,
    SearchSteps,
    build_search_steps,
)
from job_helper.domain.seniority import Seniority
from job_helper.shared.errors import DomainError, Kind

_FORBIDDEN_QUERY_KEYS = {"keywords", "geoId", "f_TPR", "f_WT"}


def _search(**kwargs: object) -> Search:
    """`Search` de partida; admite sustituir campos por palabra clave."""
    defaults: dict[str, object] = {
        "roles": ("desarrollador backend",),
        "locations": ("Madrid",),
        "modalities": (Modality.REMOTE,),
        "posted_within": "",
    }
    defaults.update(kwargs)
    return Search(**defaults)  # type: ignore[arg-type]


def _criteria_with(criteria: Callable[..., Criteria], *searches: Search) -> Criteria:
    return criteria(searches=searches)


def _steps_for(search: Search) -> tuple[SearchSteps, ...]:
    """Pasos de un criterio mínimo con una sola `Search`."""
    return build_search_steps(_criteria_for_steps(search))


def _criteria_for_steps(search: Search) -> Criteria:
    """Criterio mínimo para `build_search_steps`: solo importan `searches`."""
    return Criteria(
        searches=(search,),
        limits=Limits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36000, desired=50000),
            modality=Modality.REMOTE,
            desired_seniority=Seniority.MID,
            company_size=(CompanySize(minimum=11, maximum=50),),
            company_trust_signals=(),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
        ),
        rubric=Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=Rules(missing_salary_does_not_penalize=True, company_trust_signals=()),
        accepted_languages=("español",),
    )


def _query_params(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


# Constantes y mapas


def test_la_url_base_no_lleva_parametros() -> None:
    assert LINKEDIN_JOBS_SEARCH_URL == "https://www.linkedin.com/jobs/search/"
    assert "?" not in LINKEDIN_JOBS_SEARCH_URL
    assert not hasattr(search_url, "build_search_url")
    assert not hasattr(search_url, "build_search_urls")
    assert not hasattr(search_url, "F_WT_CODES")


def test_el_mapa_de_ubicaciones_tiene_los_ids_verificados() -> None:
    assert GEO_IDS == {
        "Unión Europea": "91000000",
        "España": "105646813",
        "Polonia": "105072130",
        "Madrid": "100994331",
        "Madrid y alrededores": "90009790",
    }


def test_madrid_y_madrid_y_alrededores_tienen_geo_id() -> None:
    assert GEO_IDS["Madrid"] == "100994331"
    assert GEO_IDS["Madrid y alrededores"] == "90009790"


def test_el_texto_de_modalidad_y_las_fechas_son_los_verificados() -> None:
    assert MODALITY_TEXT == {
        Modality.REMOTE: "remote",
        Modality.HYBRID: "hybrid",
        Modality.ONSITE: "on-site",
    }
    assert Modality.UNKNOWN not in MODALITY_TEXT
    assert DATE_LABELS == {
        "r86400": "Últimas 24 horas",
        "r604800": "Última semana",
        "r2592000": "Último mes",
    }


# Escenario 1: la consulta se escribe y no hay parámetros


def test_una_search_da_un_paso_con_consulta_ubicacion_y_fecha() -> None:
    search = _search(
        roles=("desarrollador backend", "ingeniero"),
        locations=("España",),
        modalities=(Modality.REMOTE, Modality.HYBRID),
        posted_within="f_TPR=r86400",
    )

    steps = _steps_for(search)

    assert steps == (
        SearchSteps(
            query="desarrollador backend OR ingeniero remote or hybrid",
            location="España",
            posted_within="r86400",
        ),
    )


def test_modalidad_remota_se_escribe_como_texto() -> None:
    steps = _steps_for(
        _search(roles=("Python developer",), modalities=(Modality.REMOTE,))
    )

    assert steps[0].query == "Python developer remote"


def test_la_consulta_se_construye_sin_urls_ni_parametros() -> None:
    steps = _steps_for(
        _search(
            roles=("R&D", "a=b"),
            locations=("Madrid",),
            modalities=(Modality.REMOTE, Modality.HYBRID, Modality.ONSITE),
            posted_within="r604800",
        )
    )

    assert steps[0].query == "R&D OR a=b remote or hybrid or on-site"
    assert "://" not in steps[0].query
    assert "?" not in steps[0].query


# Escenario 2: la ubicación se valida con el mapa


def test_una_ubicacion_fuera_del_mapa_falla_con_unknown_location() -> None:
    with pytest.raises(DomainError) as exc_info:
        _steps_for(_search(locations=("Barcelona",)))

    assert exc_info.value.code == "search.location.unknown_location"
    assert exc_info.value.kind is Kind.VALIDATION


def test_con_mas_de_una_ubicacion_falla_con_several_locations() -> None:
    with pytest.raises(DomainError) as exc_info:
        _steps_for(_search(locations=("Madrid", "España")))

    assert exc_info.value.code == "search.location.several_locations"
    assert exc_info.value.kind is Kind.VALIDATION


def test_las_ubicaciones_vacias_se_ignoran_y_queda_una() -> None:
    steps = _steps_for(_search(locations=("", "   ", "Madrid", "")))

    assert steps[0].location == "Madrid"


def test_sin_ubicacion_el_paso_no_tiene_ubicacion() -> None:
    steps = _steps_for(_search(locations=()))

    assert steps[0].location is None


# CB-01: sin roles la búsqueda no existe


@pytest.mark.parametrize("roles", [(), ("", "   ")])
def test_sin_roles_falla_con_no_roles_antes_de_navegar(
    roles: tuple[str, ...],
) -> None:
    with pytest.raises(DomainError) as exc_info:
        _steps_for(_search(roles=roles))

    assert exc_info.value.code == "search.roles.no_roles"
    assert exc_info.value.kind is Kind.VALIDATION


# CB-02: sin modalidades, la consulta son solo los roles


def test_sin_modalidades_la_consulta_son_solo_los_roles() -> None:
    steps = _steps_for(_search(roles=("backend", "frontend"), modalities=()))

    assert steps[0].query == "backend OR frontend"


def test_modalidad_unknown_no_entra_en_la_consulta() -> None:
    steps = _steps_for(_search(roles=("backend",), modalities=(Modality.UNKNOWN,)))

    assert steps[0].query == "backend"


def test_modalidades_se_escriben_en_orden_fijo_y_sin_repetidos() -> None:
    steps = _steps_for(
        _search(
            roles=("backend",),
            modalities=(Modality.ONSITE, Modality.REMOTE, Modality.REMOTE),
        )
    )

    assert steps[0].query == "backend remote or on-site"


# CB-03: la ubicación sin id verificado es validación; Madrid tiene entrada


def test_madrid_y_madrid_y_alrededores_son_ubicaciones_validas() -> None:
    for location in ("Madrid", "Madrid y alrededores"):
        steps = _steps_for(_search(locations=(location,)))
        assert steps[0].location == location


# CB-05: posted_within vacío no aplica fecha


@pytest.mark.parametrize("posted_within", ["", "   ", "f_TPR=", "f_TPR=   "])
def test_posted_within_vacio_no_aplica_fecha(posted_within: str) -> None:
    steps = _steps_for(_search(posted_within=posted_within))

    assert steps[0].posted_within == ""


@pytest.mark.parametrize(
    ("posted_within", "expected"),
    [
        ("f_TPR=r86400", "r86400"),
        ("r86400", "r86400"),
        ("f_TPR=r604800", "r604800"),
        ("r2592000", "r2592000"),
        ("f_TPR=f_TPR=r2592000", "r2592000"),
    ],
)
def test_posted_within_quita_el_prefijo_heredado(
    posted_within: str, expected: str
) -> None:
    steps = _steps_for(_search(posted_within=posted_within))

    assert steps[0].posted_within == expected


def test_posted_within_desconocido_falla_con_validacion() -> None:
    with pytest.raises(DomainError) as exc_info:
        _steps_for(_search(posted_within="r999"))

    assert exc_info.value.code == "search.posted_within.invalid_posted_within"


# Nivel de experiencia: casillas de «Todos los filtros»


def test_sin_niveles_de_experiencia_no_filtra_por_nivel() -> None:
    steps = _steps_for(_search())

    assert steps[0].experience_levels == ()


def test_niveles_de_experiencia_en_orden_sin_espacios_ni_repetidos() -> None:
    steps = _steps_for(
        _search(
            experience_levels=(
                " Nivel básico ",
                "Administrador",
                "Nivel básico",
                "  ",
            )
        )
    )

    assert steps[0].experience_levels == ("Nivel básico", "Administrador")


def test_cada_nivel_de_linkedin_es_valido() -> None:
    steps = _steps_for(_search(experience_levels=EXPERIENCE_LABELS))

    assert steps[0].experience_levels == EXPERIENCE_LABELS


@pytest.mark.parametrize(
    "level", ["Junior", "nivel básico", "Sin experiencia", "Prácticas", "entry_level"]
)
def test_nivel_de_experiencia_desconocido_falla_con_validacion(level: str) -> None:
    with pytest.raises(DomainError) as exc_info:
        _steps_for(_search(experience_levels=(level,)))

    assert exc_info.value.code == "search.experience_levels.unknown_experience_level"
    assert exc_info.value.kind is Kind.VALIDATION


# Varias búsquedas: un paso por `Search`, en orden, sin duplicados exactos


def test_un_paso_por_search_en_orden_y_sin_duplicados(
    criteria: Callable[..., Criteria],
) -> None:
    first = _search(roles=("backend",), locations=("Madrid",))
    second = _search(roles=("frontend", "mobile"), locations=("España",))
    third = _search(roles=("datos",), locations=())

    configured = _criteria_with(criteria, first, first, second, third)
    steps = build_search_steps(configured)

    assert [step.query for step in steps] == [
        "backend remote",
        "frontend OR mobile remote",
        "datos remote",
    ]
    assert len(steps) == 3


def test_no_usa_limits_max_searches(criteria: Callable[..., Criteria]) -> None:
    searches = tuple(
        _search(roles=(f"rol {i}",), locations=("Madrid",)) for i in range(5)
    )
    limits = criteria().limits.model_copy(update={"max_searches": 1})

    configured = criteria(searches=searches, limits=limits)

    assert len(build_search_steps(configured)) == 5


def test_sin_searches_no_hay_pasos(criteria: Callable[..., Criteria]) -> None:
    assert build_search_steps(criteria(searches=())) == ()


# Ninguna URL que el código construye lleva keywords, geoId, f_TPR ni f_WT


def test_la_url_que_el_codigo_usa_no_lleva_claves_prohibidas() -> None:
    query = _query_params(LINKEDIN_JOBS_SEARCH_URL)

    assert query == {}
    assert set(query).isdisjoint(_FORBIDDEN_QUERY_KEYS)
