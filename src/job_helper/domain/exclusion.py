"""Filtro de exclusión de ofertas según criterios."""

from __future__ import annotations

from job_helper.domain.criteria import Criteria
from job_helper.domain.experience import required_experience_years
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.languages import mentions_unaccepted_language
from job_helper.domain.modality import Modality
from job_helper.domain.model import DomainModel
from job_helper.domain.text_match import contains_term

_KEEP = ""


class ExclusionDecision(DomainModel):
    discarded: bool
    rule: str


def _first_term_match(terms: tuple[str, ...], text: str) -> bool:
    return any(contains_term(text, term) for term in terms)


def exclude_offer(offer: JobOffer, criteria: Criteria) -> ExclusionDecision:
    exclusions = criteria.exclusions

    if _first_term_match(exclusions.title_words, offer.title):
        return ExclusionDecision(discarded=True, rule="title_words")

    description = offer.description
    if description and _first_term_match(exclusions.description_words, description):
        return ExclusionDecision(discarded=True, rule="description_words")

    max_years = exclusions.max_experience_years
    if description and max_years is not None:
        years = required_experience_years(description)
        if years is not None and years > max_years:
            return ExclusionDecision(discarded=True, rule="experience_years")

    for term in exclusions.technologies:
        if contains_term(offer.title, term):
            return ExclusionDecision(discarded=True, rule="technologies")
        if description and contains_term(description, term):
            return ExclusionDecision(discarded=True, rule="technologies")

    if offer.seniority and _first_term_match(exclusions.seniority, offer.seniority):
        return ExclusionDecision(discarded=True, rule="seniority")

    if _first_term_match(exclusions.companies, offer.company):
        return ExclusionDecision(discarded=True, rule="companies")

    if offer.sector and _first_term_match(exclusions.sectors, offer.sector):
        return ExclusionDecision(discarded=True, rule="sectors")

    if offer.contract_type and _first_term_match(
        exclusions.contract_types, offer.contract_type
    ):
        return ExclusionDecision(discarded=True, rule="contract_types")

    if mentions_unaccepted_language(offer.title, criteria.accepted_languages):
        return ExclusionDecision(discarded=True, rule="language")
    if description and mentions_unaccepted_language(
        description, criteria.accepted_languages
    ):
        return ExclusionDecision(discarded=True, rule="language")

    if offer.modality in (Modality.ONSITE, Modality.HYBRID):
        location = offer.location or ""
        if not any(
            contains_term(location, city) for city in criteria.preferences.locations
        ):
            return ExclusionDecision(discarded=True, rule="modality")

    salary = offer.salary
    if (
        salary is not None
        and salary.maximum is not None
        and salary.maximum < criteria.preferences.salary.minimum
    ):
        return ExclusionDecision(discarded=True, rule="salary")

    return ExclusionDecision(discarded=False, rule=_KEEP)
