"""Puerto de lectura del archivo de ofertas: todos los snapshots guardados."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

from job_helper.domain.job_offer import JobOffer


@dataclass(frozen=True, slots=True)
class ArchivedOffer:
    offer: JobOffer
    read_at: datetime


@dataclass(frozen=True, slots=True)
class OfferArchiveContent:
    """`unreadable` cuenta los snapshots dañados, que no se devuelven."""

    offers: tuple[ArchivedOffer, ...]
    unreadable: int


@runtime_checkable
class OfferArchive(Protocol):
    def load_all(self) -> OfferArchiveContent: ...
