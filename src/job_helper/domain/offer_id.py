"""ID de una oferta de LinkedIn escrito por la persona.

El ID es el número de `/jobs/view/<id>`. Solo se aceptan cifras: el ID nombra
ficheros en `data/offer-snapshots/` y carpetas en `data/applications/`, así
que no puede llevar separadores de ruta.
"""

from __future__ import annotations

import re
from typing import Final

from job_helper.shared.errors import fail

_LINKEDIN_ID: Final = re.compile(r"[0-9]{1,20}")


def parse_offer_id(text: str) -> str:
    """Devuelve el ID sin espacios alrededor o falla si no son solo cifras."""
    candidate = text.strip() if isinstance(text, str) else ""
    if _LINKEDIN_ID.fullmatch(candidate) is None:
        fail("offer.linkedin_id", "invalid_offer_id")
    return candidate
