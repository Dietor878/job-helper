"""Raíz de composición: crea las dependencias concretas de cada caso de uso.

Las entradas del notebook son `check_local_files`, `first_login`,
`list_daily_shortlist`, `mark_offer`, `generate_cover_letter` y
`generate_personalized_cv`. Para scripts, `build_daily_shortlist_service`,
`build_generate_document_service` y `build_purge_old_offers_service` reciben la
configuración por parámetro.
"""

from job_helper.bootstrap.application_documents import (
    build_generate_document_service,
    generate_cover_letter,
    generate_personalized_cv,
)
from job_helper.bootstrap.daily_shortlist import build_daily_shortlist_service
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.list_daily_shortlist import (
    check_local_files,
    first_login,
    list_daily_shortlist,
)
from job_helper.bootstrap.offer_decisions import mark_offer
from job_helper.bootstrap.purge_old_offers import build_purge_old_offers_service
from job_helper.bootstrap.shortlist_view import ShortlistItem, ShortlistView

__all__ = [
    "DailyShortlistError",
    "ShortlistItem",
    "ShortlistView",
    "build_daily_shortlist_service",
    "build_generate_document_service",
    "build_purge_old_offers_service",
    "check_local_files",
    "first_login",
    "generate_cover_letter",
    "generate_personalized_cv",
    "list_daily_shortlist",
    "mark_offer",
]
