"""Modalidades de trabajo de una oferta y su lectura desde la ubicación."""

from __future__ import annotations

import re
import unicodedata
from enum import StrEnum
from typing import Final


class Modality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


# LinkedIn añade la modalidad entre paréntesis al final de la ubicación de la
# tarjeta: «Madrid, Comunidad de Madrid, España (Híbrido)» o «Madrid (Remote)».
_TRAILING_PARENTHESIS: Final = re.compile(r"\(([^()]*)\)\s*$")

_MARKERS: Final[dict[str, Modality]] = {
    "hibrido": Modality.HYBRID,
    "hybrid": Modality.HYBRID,
    "presencial": Modality.ONSITE,
    "on-site": Modality.ONSITE,
    "onsite": Modality.ONSITE,
    "en remoto": Modality.REMOTE,
    "remoto": Modality.REMOTE,
    "remote": Modality.REMOTE,
}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(without_accents.casefold().split())


def modality_from_location(location: str | None) -> Modality:
    """Lee la modalidad del paréntesis final de la ubicación de una tarjeta.

    Regla pura: solo mira el último paréntesis, sin tildes ni mayúsculas. Sin
    paréntesis o con un texto que no es una modalidad conocida, `UNKNOWN`.
    """
    if not location:
        return Modality.UNKNOWN
    match = _TRAILING_PARENTHESIS.search(location)
    if match is None:
        return Modality.UNKNOWN
    return _MARKERS.get(_normalize(match.group(1)), Modality.UNKNOWN)
