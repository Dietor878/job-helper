"""Criterios de búsqueda, preferencias y filtrado del dominio."""

from __future__ import annotations

from typing import Self

from pydantic import NonNegativeInt, model_validator

from job_helper.domain.modality import Modality
from job_helper.domain.model import DomainModel
from job_helper.domain.seniority import Seniority
from job_helper.shared.errors import fail


class Search(DomainModel):
    roles: tuple[str, ...]
    locations: tuple[str, ...]
    modalities: tuple[Modality, ...]
    posted_within: str
    experience_levels: tuple[str, ...] = ()


class Limits(DomainModel):
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    fit_threshold: int


class SalaryPreference(DomainModel):
    minimum: int
    desired: int


class CompanySize(DomainModel):
    minimum: int
    maximum: int


class Preferences(DomainModel):
    locations: tuple[str, ...]
    salary: SalaryPreference
    modality: Modality
    desired_seniority: Seniority
    company_size: tuple[CompanySize, ...]
    company_trust_signals: tuple[str, ...]


class Exclusions(DomainModel):
    title_words: tuple[str, ...]
    description_words: tuple[str, ...]
    technologies: tuple[str, ...]
    required_languages: tuple[str, ...]
    seniority: tuple[str, ...]
    companies: tuple[str, ...]
    sectors: tuple[str, ...]
    contract_types: tuple[str, ...]
    # Años de experiencia exigidos por encima de los que se descarta; `None` no filtra.
    max_experience_years: NonNegativeInt | None = None


class Rubric(DomainModel):
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int

    @model_validator(mode="after")
    def weights_sum_is_hundred(self) -> Self:
        total = (
            self.stack_fit
            + self.seniority
            + self.modality_and_location
            + self.salary
            + self.company_trust
            + self.company_size
        )
        if total != 100:
            fail("rubric", "weights_sum")
        return self


class Rules(DomainModel):
    missing_salary_does_not_penalize: bool
    company_trust_signals: tuple[str, ...]


class Criteria(DomainModel):
    searches: tuple[Search, ...]
    limits: Limits
    preferences: Preferences
    exclusions: Exclusions
    rubric: Rubric
    rules: Rules
    accepted_languages: tuple[str, ...]
