"""Pruebas de score_offer: cada subpuntuación, redondeo, CB-07, CB-08 y no exclusión.

Datos ficticios. Las cifras esperadas salen de las fórmulas de la spec
(RF-03 y RF-04) con aritmética exacta.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from job_helper.domain.criteria import Criteria, Preferences, Rubric, Rules
from job_helper.domain.fit_score import score_offer
from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.profile_terms import ProfileTerms
from job_helper.domain.seniority import Seniority

CriteriaFactory = Callable[..., Criteria]
OfferFactory = Callable[..., JobOffer]

_PROFILE = ProfileTerms(dominated=("python", "sql"), learning=("go",))
_ALL_SIGNALS = (
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
)


def _with_preferences(criteria: CriteriaFactory, **changes: object) -> Criteria:
    base: Preferences = criteria().preferences
    return criteria(preferences=base.model_copy(update=changes))


def _with_rubric(criteria: CriteriaFactory, **weights: int) -> Criteria:
    values = {
        "stack_fit": 30,
        "seniority": 15,
        "modality_and_location": 15,
        "salary": 15,
        "company_trust": 15,
        "company_size": 10,
    }
    values.update(weights)
    return criteria(rubric=Rubric(**values))


def _with_rules(criteria: CriteriaFactory, *, missing_salary: bool) -> Criteria:
    base: Rules = criteria().rules
    return criteria(
        rules=base.model_copy(
            update={"missing_salary_does_not_penalize": missing_salary}
        )
    )


# --- stack_fit -------------------------------------------------------------


def test_stack_fit_weights_dominated_and_learning_terms(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    # Pesos: python 1, sql 1, go 0,7; total 2,7.
    cases = {
        "Python y Go": 63,  # 1,7 / 2,7 = 62,96 → 63
        "Go": 26,  # 0,7 / 2,7 = 25,93 → 26
        "Python SQL": 74,  # 2 / 2,7 = 74,07 → 74
        "Java": 0,
        "Python, SQL y Go": 100,
    }
    for description, expected in cases.items():
        score = score_offer(
            offer(description=description, seniority="Mid"),
            _PROFILE,
            criteria(),
        )
        assert score.stack_fit == expected, description


def test_stack_fit_compares_whole_words_case_insensitively(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    score = score_offer(
        offer(description="Trabajo con GOPHER y PYTHONIC", seniority="Mid"),
        _PROFILE,
        criteria(),
    )

    assert score.stack_fit == 0


def test_stack_fit_reads_the_title_too(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    score = score_offer(
        offer(title="Python developer", description=None),
        _PROFILE,
        criteria(),
    )

    assert score.stack_fit == 37  # 1 / 2,7 = 37,04 → 37


def test_stack_fit_rounds_half_up(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    # Ocho términos dominados de peso 1: 1 de 8 da 12,5 → 13; 2 de 8 da 25;
    # 3 de 8 da 37,5 → 38. Seniority 0 y resto a 0: el total es stack × 50 / 100.
    profile = ProfileTerms(
        dominated=(
            "rust",
            "elixir",
            "ruby",
            "perl",
            "cobol",
            "fortran",
            "lua",
            "haskell",
        ),
    )
    no_other_points = _with_rubric(
        criteria,
        stack_fit=50,
        seniority=50,
        modality_and_location=0,
        salary=0,
        company_trust=0,
        company_size=0,
    )

    one = score_offer(
        offer(description="rust", seniority="Senior"), profile, no_other_points
    )
    two = score_offer(
        offer(description="rust elixir", seniority="Senior"), profile, no_other_points
    )
    three = score_offer(
        offer(description="rust elixir ruby", seniority="Senior"),
        profile,
        no_other_points,
    )

    assert one.stack_fit == 13
    assert two.stack_fit == 25
    assert three.stack_fit == 38
    # Total 6,5 → 7: la mitad sube, no se redondea a par.
    assert one.total == 7


# --- seniority -------------------------------------------------------------


@pytest.mark.parametrize(
    ("seniority_text", "title", "desired", "expected"),
    [
        ("Mid", "Desarrollador backend", Seniority.MID, 100),
        ("Senior", "Desarrollador backend", Seniority.MID, 0),
        (None, "Desarrollador Junior", Seniority.JUNIOR, 100),
        (None, "Desarrollador Jr", Seniority.JUNIOR, 100),
        (None, "Sr. Desarrollador", Seniority.SENIOR, 100),
        (None, "Desarrollador backend", Seniority.MID, 50),
        (None, "Midway developer", Seniority.MID, 50),
        ("Junior y senior", "Desarrollador backend", Seniority.JUNIOR, 100),
        ("Junior y senior", "Desarrollador backend", Seniority.SENIOR, 100),
        ("Junior y senior", "Desarrollador backend", Seniority.MID, 0),
        ("Asociado", "Senior developer", Seniority.SENIOR, 50),
    ],
)
def test_seniority_is_100_50_or_0(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    seniority_text: str | None,
    title: str,
    desired: Seniority,
    expected: int,
) -> None:
    configured = _with_preferences(criteria, desired_seniority=desired)

    score = score_offer(
        offer(title=title, seniority=seniority_text),
        _PROFILE,
        configured,
    )

    assert score.seniority == expected


# --- modality_and_location -------------------------------------------------


@pytest.mark.parametrize(
    ("modality", "location", "expected"),
    [
        (Modality.REMOTE, "Madrid", 100),
        (Modality.HYBRID, "Madrid", 75),
        (Modality.ONSITE, "Madrid", 50),
        (Modality.UNKNOWN, "Madrid", 75),
        (Modality.REMOTE, "Barcelona", 50),
        (Modality.ONSITE, "Barcelona", 0),
        (Modality.REMOTE, "Madrid, Comunidad de Madrid", 100),
        (Modality.REMOTE, "Madridejos", 50),
    ],
)
def test_modality_and_location_halves(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    modality: Modality,
    location: str,
    expected: int,
) -> None:
    score = score_offer(
        offer(modality=modality, location=location),
        _PROFILE,
        criteria(),
    )

    assert score.modality_and_location == expected


@pytest.mark.parametrize(
    ("preferred", "modality", "expected"),
    [
        # Mitad de modalidad según la distancia a la preferida, más 100 de Madrid.
        (Modality.HYBRID, Modality.HYBRID, 100),  # (100 + 100) / 2
        (Modality.HYBRID, Modality.ONSITE, 75),  # (50 + 100) / 2
        (Modality.HYBRID, Modality.REMOTE, 75),  # (50 + 100) / 2
        (Modality.HYBRID, Modality.UNKNOWN, 75),  # (50 + 100) / 2
        (Modality.ONSITE, Modality.ONSITE, 100),  # (100 + 100) / 2
        (Modality.ONSITE, Modality.HYBRID, 75),  # (50 + 100) / 2
        (Modality.ONSITE, Modality.REMOTE, 50),  # (0 + 100) / 2
    ],
)
def test_modality_half_follows_preferred_modality(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    preferred: Modality,
    modality: Modality,
    expected: int,
) -> None:
    configured = _with_preferences(criteria, modality=preferred)

    score = score_offer(
        offer(modality=modality, location="Madrid"),
        _PROFILE,
        configured,
    )

    assert score.modality_and_location == expected


# --- CB-08: ubicación ausente ----------------------------------------------


@pytest.mark.parametrize(
    ("modality", "expected"),
    [
        (Modality.REMOTE, 50),  # (100 + 0) / 2
        (Modality.ONSITE, 0),  # (0 + 0) / 2
        (Modality.UNKNOWN, 25),  # (50 + 0) / 2
    ],
)
def test_missing_location_gives_zero_location_half(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    modality: Modality,
    expected: int,
) -> None:
    score = score_offer(
        offer(modality=modality, location=None),
        _PROFILE,
        criteria(),
    )

    assert score.modality_and_location == expected


def test_no_preferred_locations_gives_zero_location_half(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    configured = _with_preferences(criteria, locations=())

    score = score_offer(offer(modality=Modality.REMOTE), _PROFILE, configured)

    assert score.modality_and_location == 50


# --- salary ----------------------------------------------------------------


@pytest.mark.parametrize("salary", [None, AnnualSalary(minimum=None, maximum=None)])
def test_missing_salary_follows_the_rule(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    salary: AnnualSalary | None,
) -> None:
    current = offer(salary=salary)

    lenient = score_offer(current, _PROFILE, _with_rules(criteria, missing_salary=True))
    strict = score_offer(current, _PROFILE, _with_rules(criteria, missing_salary=False))

    assert lenient.salary == 100
    assert strict.salary == 0


@pytest.mark.parametrize(
    ("minimum", "maximum", "expected"),
    [
        (30000, 50000, 100),  # usa maximum
        (60000, None, 100),  # sin maximum, usa minimum
        (None, 40000, 29),  # 4000 / 14000 = 28,57 → 29
        (30000, None, 0),  # usa minimum, por debajo de 36000
    ],
)
def test_salary_uses_maximum_then_minimum(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    minimum: int | None,
    maximum: int | None,
    expected: int,
) -> None:
    score = score_offer(
        offer(salary=AnnualSalary(minimum=minimum, maximum=maximum)),
        _PROFILE,
        criteria(),
    )

    assert score.salary == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (35999, 0),
        (36000, 0),  # mínimo de preferencia: 0
        (43000, 50),  # punto medio de 36000 a 50000
        (50000, 100),  # deseado: 100
        (60000, 100),
    ],
)
def test_salary_linear_interpolation_between_minimum_and_desired(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    value: int,
    expected: int,
) -> None:
    score = score_offer(
        offer(salary=AnnualSalary(minimum=value, maximum=value)),
        _PROFILE,
        criteria(),
    )

    assert score.salary == expected


# --- company_trust ---------------------------------------------------------


@pytest.mark.parametrize(
    ("signals", "expected"),
    [
        (("verified_page", "repost"), 40),  # 2 de 5
        (_ALL_SIGNALS, 100),
        ((), 0),
    ],
)
def test_company_trust_is_share_of_configured_signals(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    signals: tuple[str, ...],
    expected: int,
) -> None:
    score = score_offer(
        offer(company_trust_signals=signals),
        _PROFILE,
        criteria(),
    )

    assert score.company_trust == expected


def test_company_trust_ignores_signals_not_configured(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    configured = _with_preferences(
        criteria,
        company_trust_signals=("verified_page", "employee_count"),
    )

    score = score_offer(
        offer(company_trust_signals=("verified_page", "repost")),
        _PROFILE,
        configured,
    )

    assert score.company_trust == 50  # 1 de 2 configuradas


def test_company_trust_rounds_two_of_three_signals_to_67(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    # Decisión de la ronda 4: 2 de 3 señales dan 66,67, que redondea a 67.
    configured = _with_preferences(
        criteria,
        company_trust_signals=("verified_page", "employee_count", "company_age"),
    )

    score = score_offer(
        offer(company_trust_signals=("verified_page", "employee_count")),
        _PROFILE,
        configured,
    )

    assert score.company_trust == 67


def test_company_trust_is_zero_when_no_signals_configured(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    configured = _with_preferences(criteria, company_trust_signals=())

    score = score_offer(
        offer(company_trust_signals=_ALL_SIGNALS),
        _PROFILE,
        configured,
    )

    assert score.company_trust == 0


# --- company_size ----------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        ((20, 30), 100),  # dentro del rango 11–50
        ((100, 100), 100),  # número puntual dentro de 51–200
        ((11, 50), 100),  # bordes incluidos
        ((51, 200), 100),
        ((5, 10), 0),  # por debajo de todos los rangos
        ((40, 60), 0),  # cruza el límite de un rango
        ((11, 200), 0),  # abarca dos rangos
        (None, 0),  # sin tamaño
    ],
)
def test_company_size_needs_a_range_that_contains_it(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    size: tuple[int, int] | None,
    expected: int,
) -> None:
    score = score_offer(
        offer(company_size=size),
        _PROFILE,
        criteria(),
    )

    assert score.company_size == expected


# --- redondeo del total ----------------------------------------------------


def test_total_is_an_integer_rounded_half_up(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    # Stack 25 (2 de 8 términos) con peso 50 y seniority 0 con peso 50:
    # total = 25 × 50 / 100 = 12,5 → 13. Sin coma flotante, la mitad sube.
    profile = ProfileTerms(
        dominated=(
            "rust",
            "elixir",
            "ruby",
            "perl",
            "cobol",
            "fortran",
            "lua",
            "haskell",
        ),
    )
    configured = _with_rubric(
        criteria,
        stack_fit=50,
        seniority=50,
        modality_and_location=0,
        salary=0,
        company_trust=0,
        company_size=0,
    )

    score = score_offer(
        offer(description="rust elixir", seniority="Senior"),
        profile,
        configured,
    )

    assert score.stack_fit == 25
    assert score.total == 13
    assert isinstance(score.total, int)


def test_total_combines_subscores_with_rubric_weights(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    # Pesos por defecto 30/15/15/15/15/10. Stack 100, seniority 100,
    # modalidad y ubicación 100, salario 100, confianza 40, tamaño 0:
    # (3000 + 1500 + 1500 + 1500 + 600 + 0) / 100 = 81.
    score = score_offer(
        offer(
            description="Python, SQL y Go",
            seniority="Mid",
            modality=Modality.REMOTE,
            location="Madrid",
            salary=AnnualSalary(minimum=60000, maximum=None),
            company_trust_signals=("verified_page", "repost"),
            company_size=None,
        ),
        _PROFILE,
        criteria(),
    )

    assert score.total == 81


# --- señales y tamaño no excluyen ------------------------------------------


def test_trust_and_size_lower_total_but_never_exclude(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    # Resto de criterios al máximo: stack 100, seniority 100, ubicación 100,
    # salario 100. Sin confianza ni tamaño, el total baja solo su peso: 75.
    without_signals = score_offer(
        offer(
            description="Python, SQL y Go",
            seniority="Mid",
            modality=Modality.REMOTE,
            location="Madrid",
            salary=AnnualSalary(minimum=60000, maximum=None),
            company_trust_signals=(),
            company_size=(500, 600),
        ),
        _PROFILE,
        criteria(),
    )
    with_signals = score_offer(
        offer(
            description="Python, SQL y Go",
            seniority="Mid",
            modality=Modality.REMOTE,
            location="Madrid",
            salary=AnnualSalary(minimum=60000, maximum=None),
            company_trust_signals=_ALL_SIGNALS,
            company_size=(20, 30),
        ),
        _PROFILE,
        criteria(),
    )

    assert without_signals.company_trust == 0
    assert without_signals.company_size == 0
    assert without_signals.total == 75  # 30 + 15 + 15 + 15
    assert with_signals.total == 100
    assert without_signals.total >= 70  # el umbral de la spec no lo excluye


def test_empty_trust_and_size_still_return_a_score(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    configured = _with_preferences(criteria, company_trust_signals=())

    score = score_offer(
        offer(company_trust_signals=(), company_size=None),
        _PROFILE,
        configured,
    )

    assert score.company_trust == 0
    assert score.company_size == 0
    assert 0 <= score.total <= 100


# --- CB-07: perfil sin términos --------------------------------------------


def test_empty_profile_terms_give_zero_stack_and_keep_other_scores(
    offer: OfferFactory,
    criteria: CriteriaFactory,
) -> None:
    current = offer(
        description="APIs en Python",
        seniority="Mid",
        modality=Modality.REMOTE,
        location="Madrid",
        salary=AnnualSalary(minimum=60000, maximum=None),
    )

    score = score_offer(current, ProfileTerms(), criteria())

    assert score.stack_fit == 0
    assert score.seniority == 100
    assert score.modality_and_location == 100
    assert score.salary == 100
    # Sin el stack, el total sale de los demás pesos: 15 + 15 + 15.
    assert score.total == 45
