"""Composición de la decisión sobre una oferta: `rechazado`, `aplicado` o `pendiente`.

`build_mark_offer_service` recibe el fichero de estado por parámetro.
`mark_offer` es la entrada del notebook: usa `data/offer-state.sqlite` de la
raíz y cierra el fichero al terminar.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from job_helper.application.mark_offer_decision import (
    MarkOfferDecisionCommand,
    mark_offer_decision,
)
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.domain.offer_state import OfferState
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore
from job_helper.shared.errors import DomainError
from job_helper.shared.project_paths import PROJECT_ROOT

_GENERIC_MESSAGE: Final = (
    "No se pudo guardar la decisión por un error técnico. "
    "Revisa la carpeta data/ y vuelve a intentarlo."
)


def build_mark_offer_service(
    store: SqliteOfferStateStore,
) -> Callable[[MarkOfferDecisionCommand], OfferState]:
    """Devuelve el caso de uso `mark_offer_decision` sobre `store`."""
    return mark_offer_decision(states=store)


def mark_offer(
    offer_id: str,
    decision: str,
    *,
    data_dir: Path | None = None,
) -> str:
    """Guarda la decisión y devuelve el estado escrito.

    Un id o una decisión no válidos salen con su mensaje y no escriben nada.
    """
    root = (data_dir or PROJECT_ROOT / "data").expanduser().resolve()
    try:
        store = SqliteOfferStateStore(root / "offer-state.sqlite")
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
    try:
        mark = build_mark_offer_service(store)
        state = mark(MarkOfferDecisionCommand(offer_id=offer_id, decision=decision))
    except DomainError as error:
        raise DailyShortlistError(str(error)) from error
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
    finally:
        store.close()
    return state.value
