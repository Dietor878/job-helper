"""Pruebas de exclude_offer y ExclusionDecision (escenarios 6–13, 15–17)."""

from collections.abc import Callable

from job_helper.domain.criteria import Criteria, Exclusions
from job_helper.domain.exclusion import ExclusionDecision, exclude_offer
from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality


def _assert_kept(decision: ExclusionDecision) -> None:
    assert decision == ExclusionDecision(discarded=False, rule="")


def _assert_discarded(decision: ExclusionDecision, rule: str) -> None:
    assert decision == ExclusionDecision(discarded=True, rule=rule)


def test_baseline_offer_is_kept(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    _assert_kept(exclude_offer(offer(), criteria()))


def test_title_words_match_whole_word(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    base = criteria()

    _assert_kept(
        exclude_offer(
            offer(title="Internal tools"),
            criteria(exclusions=exclusions(title_words=("intern",))),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(title="Intern"),
            criteria(exclusions=exclusions(title_words=("intern",))),
        ),
        "title_words",
    )
    _assert_discarded(
        exclude_offer(
            offer(title="Prácticas de verano"),
            criteria(exclusions=exclusions(title_words=("prácticas",))),
        ),
        "title_words",
    )
    _assert_discarded(
        exclude_offer(
            offer(title="PRACTICAS"),
            criteria(exclusions=exclusions(title_words=("prácticas",))),
        ),
        "title_words",
    )
    _assert_kept(
        exclude_offer(
            offer(title="Desarrollador backend"),
            base,
        )
    )


def test_description_words_ignore_the_title(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    _assert_discarded(
        exclude_offer(
            offer(description="Puesto sin remunerar durante el primer mes."),
            criteria(exclusions=exclusions(description_words=("sin remunerar",))),
        ),
        "description_words",
    )
    _assert_kept(
        exclude_offer(
            offer(
                title="sin remunerar",
                description="APIs HTTP en Python.",
            ),
            criteria(exclusions=exclusions(description_words=("sin remunerar",))),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(description=None),
            criteria(exclusions=exclusions(description_words=("sin remunerar",))),
        )
    )


def test_experience_years_above_the_maximum_discard(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    capped = criteria(exclusions=exclusions(max_experience_years=2))

    _assert_discarded(
        exclude_offer(
            offer(description="Requisitos: 5 años de experiencia en Python."),
            capped,
        ),
        "experience_years",
    )
    _assert_kept(
        exclude_offer(
            offer(description="Requisitos: 2 años de experiencia en Python."),
            capped,
        )
    )
    _assert_kept(exclude_offer(offer(description="APIs HTTP en Python."), capped))
    _assert_kept(exclude_offer(offer(description=None), capped))
    _assert_kept(
        exclude_offer(
            offer(description="Requisitos: 5 años de experiencia en Python."),
            criteria(),
        )
    )


def test_technologies_match_title_and_description(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    _assert_kept(
        exclude_offer(
            offer(description="experiencia con PHPUnit"),
            criteria(exclusions=exclusions(technologies=("PHP",))),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(description="experiencia con PHP"),
            criteria(exclusions=exclusions(technologies=("PHP",))),
        ),
        "technologies",
    )
    _assert_discarded(
        exclude_offer(
            offer(title="experiencia en .NET", description="APIs HTTP en Python."),
            criteria(exclusions=exclusions(technologies=(".NET",))),
        ),
        "technologies",
    )
    _assert_kept(
        exclude_offer(
            offer(title="ASP.NET", description="APIs HTTP en Python."),
            criteria(exclusions=exclusions(technologies=(".NET",))),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(title="Desarrollador COBOL", description="APIs HTTP en Python."),
            criteria(exclusions=exclusions(technologies=("cobol",))),
        ),
        "technologies",
    )
    _assert_discarded(
        exclude_offer(
            offer(
                title="Desarrollador backend",
                description="Se usa COBOL a diario.",
            ),
            criteria(exclusions=exclusions(technologies=("cobol",))),
        ),
        "technologies",
    )


def test_seniority_company_sector_and_contract(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    _assert_discarded(
        exclude_offer(
            offer(seniority="Director"),
            criteria(exclusions=exclusions(seniority=("director",))),
        ),
        "seniority",
    )
    _assert_kept(
        exclude_offer(
            offer(seniority="Subdirector"),
            criteria(exclusions=exclusions(seniority=("director",))),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(seniority=None),
            criteria(exclusions=exclusions(seniority=("director",))),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(company="ejemplo seleccion s.a."),
            criteria(exclusions=exclusions(companies=("Ejemplo Selección S.A.",))),
        ),
        "companies",
    )
    _assert_discarded(
        exclude_offer(
            offer(sector="Juego de azar"),
            criteria(exclusions=exclusions(sectors=("juego de azar",))),
        ),
        "sectors",
    )
    _assert_kept(
        exclude_offer(
            offer(sector=None),
            criteria(exclusions=exclusions(sectors=("juego de azar",))),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(contract_type="Autónomo"),
            criteria(exclusions=exclusions(contract_types=("autónomo",))),
        ),
        "contract_types",
    )
    _assert_kept(
        exclude_offer(
            offer(contract_type=None),
            criteria(exclusions=exclusions(contract_types=("autónomo",))),
        )
    )


def test_first_matching_rule_wins(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    _assert_discarded(
        exclude_offer(
            offer(title="prácticas cobol"),
            criteria(
                exclusions=exclusions(
                    title_words=("prácticas",),
                    technologies=("cobol",),
                )
            ),
        ),
        "title_words",
    )


def test_unaccepted_language_discards(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    default_accepted = ("español", "inglés", "alemán")

    _assert_discarded(
        exclude_offer(
            offer(description="experiencia en el mercado francés"),
            criteria(accepted_languages=default_accepted),
        ),
        "language",
    )
    _assert_discarded(
        exclude_offer(
            offer(description="italiano nativo"),
            criteria(accepted_languages=default_accepted),
        ),
        "language",
    )
    _assert_kept(
        exclude_offer(
            offer(description="de Madrid"),
            criteria(accepted_languages=default_accepted),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(description="empresa francesa"),
            criteria(accepted_languages=default_accepted),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(description="french market"),
            criteria(accepted_languages=default_accepted),
        ),
        "language",
    )
    _assert_discarded(
        exclude_offer(
            offer(description="español e italiano"),
            criteria(accepted_languages=default_accepted),
        ),
        "language",
    )
    _assert_discarded(
        exclude_offer(
            offer(
                title="mercado francés",
                description="APIs HTTP en Python.",
            ),
            criteria(accepted_languages=default_accepted),
        ),
        "language",
    )
    _assert_kept(
        exclude_offer(
            offer(description=None, title="Desarrollador backend"),
            criteria(accepted_languages=default_accepted),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(description="German daily"),
            criteria(accepted_languages=("español", "inglés")),
        ),
        "language",
    )


def test_accepted_language_names_are_kept(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    _assert_kept(
        exclude_offer(
            offer(description="English and Spanish"),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(description="Se requiere alemán"),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(description="se habla castellano"),
            criteria(accepted_languages=("castellano",)),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(description="mercado francés"),
            criteria(
                accepted_languages=("español", "inglés", "alemán", "francés"),
            ),
        )
    )


def test_modality_filter(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    _assert_discarded(
        exclude_offer(
            offer(modality=Modality.ONSITE, location="Barcelona"),
            criteria(),
        ),
        "modality",
    )
    _assert_discarded(
        exclude_offer(
            offer(modality=Modality.HYBRID, location="Barcelona"),
            criteria(),
        ),
        "modality",
    )
    _assert_kept(
        exclude_offer(
            offer(modality=Modality.HYBRID, location="Madrid"),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(modality=Modality.ONSITE, location="Madrid"),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(modality=Modality.REMOTE, location="Barcelona"),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(modality=Modality.UNKNOWN, location="Barcelona"),
            criteria(),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(modality=Modality.ONSITE, location=None),
            criteria(),
        ),
        "modality",
    )
    _assert_kept(
        exclude_offer(
            offer(modality=Modality.ONSITE, location="madrid"),
            criteria(),
        )
    )
    _assert_discarded(
        exclude_offer(
            offer(modality=Modality.ONSITE, location="Madridejos"),
            criteria(),
        ),
        "modality",
    )
    _assert_kept(
        exclude_offer(
            offer(modality=Modality.ONSITE, location="Madrid, España"),
            criteria(),
        )
    )


def test_salary_filter(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    _assert_discarded(
        exclude_offer(
            offer(
                salary=AnnualSalary(minimum=30000, maximum=35999),
            ),
            criteria(),
        ),
        "salary",
    )
    _assert_kept(
        exclude_offer(
            offer(
                salary=AnnualSalary(minimum=36000, maximum=36000),
            ),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(
                salary=AnnualSalary(minimum=None, maximum=50000),
            ),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(
                salary=AnnualSalary(minimum=40000, maximum=None),
            ),
            criteria(),
        )
    )
    _assert_kept(
        exclude_offer(
            offer(salary=None),
            criteria(),
        )
    )


def test_required_languages_are_not_applied(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    _assert_kept(
        exclude_offer(
            offer(description="Se requiere alemán"),
            criteria(
                exclusions=exclusions(required_languages=("alemán",)),
            ),
        )
    )
