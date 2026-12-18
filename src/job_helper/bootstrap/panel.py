"""Composición del panel local: datos de la página y trabajos en segundo plano.

`load_panel` devuelve, en un diccionario listo para JSON, las ofertas guardadas
con su nota, su estado y los documentos ya generados. `read_document` devuelve
el texto de una carta o un CV. `PanelJobs` ejecuta de uno en uno los trabajos
largos: buscar, iniciar sesión y generar un documento. El servidor HTTP está en
`bootstrap/panel_server.py`.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Final

from job_helper.application.review_offers import (
    ReviewedOffer,
    ReviewOffersCommand,
    review_offers,
)
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.shortlist_view import SIGNAL_LABELS
from job_helper.domain.application_document import DocumentKind
from job_helper.domain.modality import Modality
from job_helper.domain.offer_id import parse_offer_id
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore
from job_helper.infrastructure.storage.criteria import (
    CriteriaLoadError,
    FileCriteriaSource,
)
from job_helper.infrastructure.storage.offer_snapshots import JsonOfferSnapshotStore
from job_helper.infrastructure.storage.profile import (
    FileProfileSource,
    ProfileLoadError,
)
from job_helper.shared.errors import DomainError

_GENERIC_MESSAGE: Final = (
    "No se pudieron leer las ofertas guardadas por un error técnico. "
    "Revisa la carpeta data/ y vuelve a intentarlo."
)
_JOB_GENERIC_MESSAGE: Final = "El trabajo terminó por un error técnico."

_MODALITY_LABELS: Final[dict[Modality, str]] = {
    Modality.REMOTE: "Remoto",
    Modality.HYBRID: "Híbrido",
    Modality.ONSITE: "Presencial",
    Modality.UNKNOWN: "Sin dato",
}


def load_panel(root: Path) -> dict[str, Any]:
    """Lee `profile.md`, `criteria.yaml` y `data/` de `root` para la página."""
    data_dir = root / "data"
    try:
        store = SqliteOfferStateStore(data_dir / "offer-state.sqlite")
        try:
            review = review_offers(
                profile=FileProfileSource(root / "profile.md"),
                criteria=FileCriteriaSource(root / "criteria.yaml"),
                archive=JsonOfferSnapshotStore(data_dir / "offer-snapshots"),
                states=store,
            )(ReviewOffersCommand())
        finally:
            store.close()
        offers = [_offer(item, data_dir) for item in review.offers]
    except (DomainError, CriteriaLoadError, ProfileLoadError) as error:
        raise DailyShortlistError(str(error)) from error
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
    last = max((item.read_at for item in review.offers), default=None)
    return {
        "umbral": review.fit_threshold,
        "fecha": last.isoformat() if last else None,
        "danadas": review.unreadable,
        "bloqueo": (data_dir / "run-block").exists(),
        "ofertas": offers,
    }


def read_document(root: Path, offer_id: str, kind: str) -> str | None:
    """Devuelve el documento generado o `None` si no existe.

    Un id o un tipo no válidos salen como `DailyShortlistError`: ninguno llega
    a formar parte de una ruta.
    """
    try:
        path = _document_path(root / "data", parse_offer_id(offer_id), _kind(kind))
        return path.read_text(encoding="utf-8") if path.is_file() else None
    except DomainError as error:
        raise DailyShortlistError(str(error)) from error
    except (OSError, UnicodeDecodeError) as error:
        raise DailyShortlistError("No se pudo leer el documento.") from error


def _kind(text: str) -> DocumentKind:
    try:
        return DocumentKind(text)
    except ValueError:
        raise DailyShortlistError("El tipo de documento no es válido.") from None


def _document_path(data_dir: Path, offer_id: str, kind: DocumentKind) -> Path:
    return data_dir / "applications" / offer_id / f"{kind.value}.md"


def _offer(item: ReviewedOffer, data_dir: Path) -> dict[str, Any]:
    offer, fit = item.offer, item.fit
    return {
        "id": offer.linkedin_id,
        "titulo": offer.title,
        "empresa": offer.company,
        "ubicacion": offer.location,
        "url": offer.url,
        "modalidad": _MODALITY_LABELS[offer.modality],
        "empleados": _employees(offer.company_size),
        "senales": [SIGNAL_LABELS.get(s, s) for s in offer.company_trust_signals],
        "nota": fit.total,
        "stack": fit.stack_fit,
        "nivel": fit.seniority,
        "modalidad_ubicacion": fit.modality_and_location,
        "salario": fit.salary,
        "confianza": fit.company_trust,
        "tamano": fit.company_size,
        "en_lista": item.above_threshold,
        "estado": item.state.value,
        "leida": item.read_at.isoformat(),
        "documentos": [
            kind.value
            for kind in DocumentKind
            if _document_path(data_dir, offer.linkedin_id, kind).is_file()
        ],
    }


def _employees(size: tuple[int, int] | None) -> str | None:
    if size is None:
        return None
    low, high = size
    return str(low) if low == high else f"{low}–{high}"


@dataclass(frozen=True, slots=True)
class JobStatus:
    """`state` es `idle`, `running`, `done` o `error`."""

    number: int = 0
    state: str = "idle"
    kind: str | None = None
    offer_id: str | None = None
    message: str = ""


class PanelJobs:
    """Un trabajo cada vez, en un hilo propio.

    Dos búsquedas a la vez compartirían el Chrome dedicado y sumarían visitas a
    LinkedIn por encima de los límites, así que `start` rechaza la segunda.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status = JobStatus()

    def status(self) -> dict[str, Any]:
        with self._lock:
            return asdict(self._status)

    def start(
        self,
        kind: str,
        work: Callable[[], str],
        *,
        offer_id: str | None = None,
    ) -> bool:
        """Arranca `work`, que devuelve el mensaje final; `False` si hay otro."""
        with self._lock:
            if self._status.state == "running":
                return False
            number = self._status.number + 1
            self._status = JobStatus(number, "running", kind, offer_id)
        threading.Thread(
            target=self._run, args=(number, kind, work, offer_id), daemon=True
        ).start()
        return True

    def _run(
        self, number: int, kind: str, work: Callable[[], str], offer_id: str | None
    ) -> None:
        state = "error"
        try:
            message = work()
            state = "done"
        except DailyShortlistError as error:
            message = error.message
        except Exception:
            message = _JOB_GENERIC_MESSAGE
        with self._lock:
            self._status = JobStatus(number, state, kind, offer_id, message)
