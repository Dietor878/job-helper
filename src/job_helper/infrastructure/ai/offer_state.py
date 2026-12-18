"""Estado de las ofertas en SQLite, sobre el `SqliteStore` de LangGraph."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from langgraph.store.sqlite import SqliteStore

from job_helper.domain.offer_state import OfferState

_NAMESPACE = ("offer_state",)
_PAGE_SIZE = 100


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SqliteOfferStateStore:
    """Satisface `OfferStateStore` y `OfferStateReader` de forma estructural.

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
        return frozenset(self._load(None))

    def load_pending_ids(self) -> frozenset[str]:
        """Devuelve los IDs de LinkedIn de las ofertas en `pendiente`."""
        return frozenset(self._load({"state": OfferState.PENDIENTE.value}))

    def load_states(self) -> dict[str, OfferState]:
        """Devuelve el estado guardado de cada ID de LinkedIn."""
        return {key: OfferState(state) for key, state in self._load(None).items()}

    def _load(self, value_filter: dict[str, str] | None) -> dict[str, str]:
        """Recorre todas las páginas del store, con o sin filtro por estado."""
        known: dict[str, str] = {}
        offset = 0
        while True:
            page = self._store.search(
                _NAMESPACE,
                filter=value_filter,
                limit=_PAGE_SIZE,
                offset=offset,
            )
            known.update((item.key, item.value["state"]) for item in page)
            if len(page) < _PAGE_SIZE:
                return known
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
