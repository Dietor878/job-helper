"""Caso de uso: lista de candidaturas con los datos de las listas guardadas."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.offer_tracking import OfferTracking
from job_helper.application.shortlist_archive import ShortlistArchive
from job_helper.domain.application_tracking import (
    TrackedApplication,
    build_applications,
)


@dataclass(frozen=True, slots=True)
class ListApplicationsCommand:
    """Sin campos: lista todas las ofertas con estado de seguimiento."""


def list_applications(
    *,
    tracking: OfferTracking,
    archive: ShortlistArchive,
) -> Callable[[ListApplicationsCommand], tuple[TrackedApplication, ...]]:
    def execute(command: ListApplicationsCommand) -> tuple[TrackedApplication, ...]:
        return build_applications(tracking.load_tracked(), archive.load_all())

    return execute
