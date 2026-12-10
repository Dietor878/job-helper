"""Estado de las ofertas en SQLite, sobre el `SqliteStore` de LangGraph."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langgraph.store.sqlite import SqliteStore

from job_helper.domain.application_tracking import TrackedState
from job_helper.domain.offer_state import OfferState

_NAMESPACE = ("offer_state",)
_PAGE_SIZE = 100


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SqliteOfferStateStore:
    """Satisface los puertos `OfferStateStore` y `OfferTracking` de forma estructural.

    El estado vive en `data/offer-state.sqlite`. Cada escritura guarda el
    estado y la fecha de marcado en ISO 8601 UTC, generada por el adaptador
    con el reloj inyectado (la hora actual por defecto). `load_known_ids`
    recorre todas las páginas del store.
    """

    def __init__(
        self,
        path: str | Path = "data/offer-state.sqlite",
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._clock = clock if clock is not None else _utc_now
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            file_path,
            check_same_thread=False,
            isolation_level=None,
        )
        self._store = SqliteStore(self._conn)
        self._store.setup()

    def load_known_ids(self) -> frozenset[str]:
        """Devuelve los IDs de LinkedIn de todos los estados guardados."""
        return frozenset(item.key for item in self._all_items())

    def load_tracked(self) -> tuple[TrackedState, ...]:
        """Devuelve las ofertas con estado de seguimiento, sin las `visto`.

        Un registro con un estado o una fecha que no se reconocen se omite.
        """
        tracked: list[TrackedState] = []
        for item in self._all_items():
            value = item.value if isinstance(item.value, dict) else {}
            marked_at = value.get("marked_at")
            try:
                state = OfferState(value.get("state"))
            except ValueError:
                continue
            if state is OfferState.VISTO or not isinstance(marked_at, str):
                continue
            tracked.append(
                TrackedState(linkedin_id=item.key, state=state, marked_at=marked_at)
            )
        return tuple(tracked)

    def _all_items(self) -> list[Any]:
        items: list[Any] = []
        offset = 0
        while True:
            page = self._store.search(_NAMESPACE, limit=_PAGE_SIZE, offset=offset)
            items.extend(page)
            if len(page) < _PAGE_SIZE:
                return items
            offset += _PAGE_SIZE

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        """Guarda el estado y la fecha de marcado. Gana la última escritura.

        Un valor que no es de `OfferState` lanza `ValueError` sin escribir. El
        mensaje no nombra la oferta.
        """
        try:
            state = OfferState(state)
        except ValueError:
            raise ValueError("El estado no es de OfferState.") from None
        marked_at = (
            self._clock().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        self._store.put(
            _NAMESPACE,
            linkedin_id,
            {"state": state.value, "marked_at": marked_at},
        )

    def mark_rejected(self, linkedin_id: str) -> None:
        """Marca la oferta como `rechazado`; atajo de `mark_state`."""
        self.mark_state(linkedin_id, OfferState.RECHAZADO)

    def mark_applied(self, linkedin_id: str) -> None:
        """Marca la oferta como `aplicado`; atajo de `mark_state`."""
        self.mark_state(linkedin_id, OfferState.APLICADO)

    def close(self) -> None:
        """Cierra la conexión con el fichero de estado. Es idempotente."""
        self._conn.close()
