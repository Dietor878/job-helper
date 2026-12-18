"""Snapshots de ofertas en `data/offer-snapshots/<id>.json`.

Cada snapshot es la oferta tal como la leyó el último listado, en JSON y sin el
contacto de contratación. Sirve para reabrir las ofertas `pendiente` y para
generar la carta y el CV. Se conserva hasta que la persona lo borra a mano.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from job_helper.application.offer_archive import (
    ArchivedOffer,
    OfferArchiveContent,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.infrastructure.storage.private_file import (
    is_safe_name,
    write_private_text,
)


class OfferSnapshotLoadError(Exception):
    """El snapshot existe pero no se puede leer. No incluye su contenido."""


class JsonOfferSnapshotStore:
    """Satisface `OfferSnapshotStore` y `OfferArchive` con un JSON por oferta."""

    def __init__(self, directory: str | Path = "data/offer-snapshots") -> None:
        self._directory = Path(directory)

    def save(self, offer: JobOffer) -> None:
        """Escribe o reemplaza el snapshot, sin `hiring_contact`.

        Un ID que no sirve como nombre de fichero no se guarda: la oferta sigue
        en la shortlist, pero no se podrá reabrir ni generar su carta.
        """
        if not is_safe_name(offer.linkedin_id):
            return
        payload = offer.model_dump(mode="json", exclude={"hiring_contact"})
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        write_private_text(self._path(offer.linkedin_id), text)

    def load(self, linkedin_id: str) -> JobOffer | None:
        """Devuelve la oferta guardada o `None` si no hay snapshot de ese ID."""
        if not is_safe_name(linkedin_id):
            return None
        path = self._path(linkedin_id)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return JobOffer.model_validate(data)
        except (OSError, UnicodeDecodeError, ValueError, ValidationError) as cause:
            raise OfferSnapshotLoadError(
                "No se pudo leer el snapshot de la oferta: el fichero está dañado. "
                "Bórralo y vuelve a listar."
            ) from cause

    def load_all(self) -> OfferArchiveContent:
        """Devuelve todos los snapshots; los dañados solo se cuentan.

        `read_at` es la fecha de modificación del fichero: el listado lo escribe
        al leer la oferta y nadie más lo toca.
        """
        offers: list[ArchivedOffer] = []
        unreadable = 0
        for path in sorted(self._directory.glob("*.json")):
            try:
                offer = self.load(path.stem)
                modified = path.stat().st_mtime
            except (OfferSnapshotLoadError, OSError):
                unreadable += 1
                continue
            if offer is None or offer.linkedin_id != path.stem:
                unreadable += 1
                continue
            read_at = datetime.fromtimestamp(modified, timezone.utc)
            offers.append(ArchivedOffer(offer=offer, read_at=read_at))
        return OfferArchiveContent(offers=tuple(offers), unreadable=unreadable)

    def _path(self, linkedin_id: str) -> Path:
        return self._directory / f"{linkedin_id}.json"
