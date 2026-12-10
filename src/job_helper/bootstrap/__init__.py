"""Raíz de composición: crea las dependencias concretas de cada caso de uso."""

from job_helper.bootstrap.daily_shortlist import build_daily_shortlist_service
from job_helper.bootstrap.list_daily_shortlist import (
    DailyShortlistError,
    first_login,
    list_daily_shortlist,
)
from job_helper.bootstrap.tracking import (
    list_saved_daily_shortlists,
    list_tracked_applications,
    track_offer_state,
)

__all__ = [
    "DailyShortlistError",
    "build_daily_shortlist_service",
    "first_login",
    "list_daily_shortlist",
    "list_saved_daily_shortlists",
    "list_tracked_applications",
    "track_offer_state",
]
