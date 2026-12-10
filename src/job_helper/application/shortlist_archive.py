"""Puerto del archivo de listas diarias: una lista guardada por día."""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from job_helper.domain.shortlist import SavedShortlist, Shortlist


@runtime_checkable
class ShortlistArchive(Protocol):
    """Guarda la lista de cada día y devuelve las guardadas.

    `save` combina la lista con la ya guardada ese día, si la hay.
    `load_all` devuelve todas las listas, de la más reciente a la más antigua.
    """

    def save(self, day: date, shortlist: Shortlist) -> None: ...

    def load_all(self) -> tuple[SavedShortlist, ...]: ...
