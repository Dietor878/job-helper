"""Caso de uso: listas diarias guardadas, de la más reciente a la más antigua."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.shortlist_archive import ShortlistArchive
from job_helper.domain.shortlist import SavedShortlist


@dataclass(frozen=True, slots=True)
class ListSavedShortlistsCommand:
    """`days` limita el resultado a las últimas listas; `None` las devuelve todas."""

    days: int | None = 7


def list_saved_shortlists(
    *,
    archive: ShortlistArchive,
) -> Callable[[ListSavedShortlistsCommand], tuple[SavedShortlist, ...]]:
    def execute(command: ListSavedShortlistsCommand) -> tuple[SavedShortlist, ...]:
        saved = archive.load_all()
        if command.days is None:
            return saved
        return saved[: max(command.days, 0)]

    return execute
