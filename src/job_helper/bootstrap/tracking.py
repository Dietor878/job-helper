"""Composición del seguimiento de candidaturas y de las listas guardadas.

Entradas para el notebook que no abren Chrome ni LinkedIn: solo leen y escriben
en `data_dir`. Los errores conocidos llegan como `DailyShortlistError` con su
mensaje; cualquier otro se sustituye por un texto genérico fijo.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar

from job_helper.application.list_applications import (
    ListApplicationsCommand,
    list_applications,
)
from job_helper.application.list_saved_shortlists import (
    ListSavedShortlistsCommand,
    list_saved_shortlists,
)
from job_helper.application.track_offer import TrackOfferCommand, track_offer
from job_helper.bootstrap.list_daily_shortlist import DailyShortlistError
from job_helper.domain.application_tracking import TrackedApplication
from job_helper.domain.shortlist import SavedShortlist
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore
from job_helper.infrastructure.storage.shortlist_archive import (
    JsonShortlistArchive,
    ShortlistArchiveError,
)
from job_helper.shared.errors import DomainError

_GENERIC_MESSAGE = (
    "No se pudo completar la operación por un error técnico. "
    "Revisa la carpeta data y vuelve a intentarlo."
)

_T = TypeVar("_T")


def track_offer_state(*, data_dir: Path, offer: str, state: str) -> str:
    """Marca el estado de seguimiento de una oferta y devuelve su ID de LinkedIn."""
    root = data_dir.expanduser().resolve()

    def run() -> str:
        with _state_store(root) as store:
            return track_offer(tracking=store)(
                TrackOfferCommand(offer=offer, state=state)
            )

    return _safely(run)


def list_tracked_applications(*, data_dir: Path) -> tuple[TrackedApplication, ...]:
    """Devuelve las candidaturas, de la marcada más recientemente a la más antigua."""
    root = data_dir.expanduser().resolve()

    def run() -> tuple[TrackedApplication, ...]:
        with _state_store(root) as store:
            return list_applications(
                tracking=store,
                archive=JsonShortlistArchive(root / "shortlists"),
            )(ListApplicationsCommand())

    return _safely(run)


def list_saved_daily_shortlists(
    *,
    data_dir: Path,
    days: int | None = 7,
) -> tuple[SavedShortlist, ...]:
    """Devuelve las listas guardadas de los últimos `days` días con lista."""
    root = data_dir.expanduser().resolve()

    def run() -> tuple[SavedShortlist, ...]:
        return list_saved_shortlists(
            archive=JsonShortlistArchive(root / "shortlists"),
        )(ListSavedShortlistsCommand(days=days))

    return _safely(run)


@contextmanager
def _state_store(root: Path) -> Iterator[SqliteOfferStateStore]:
    store = SqliteOfferStateStore(root / "offer-state.sqlite")
    try:
        yield store
    finally:
        store.close()


def _safely(run: Callable[[], _T]) -> _T:
    try:
        return run()
    except (DomainError, ShortlistArchiveError) as error:
        raise DailyShortlistError(str(error)) from error
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
