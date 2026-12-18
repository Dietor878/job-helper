"""Escritura de ficheros locales con permisos 0600 y sin seguir enlaces.

Windows no tiene `O_NOFOLLOW`: allí se abre sin esa protección.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Final

_SAFE_NAME: Final = re.compile(r"[A-Za-z0-9_-]{1,64}")


def is_safe_name(name: str) -> bool:
    """Dice si `name` sirve como nombre de fichero o carpeta, sin separadores."""
    return _SAFE_NAME.fullmatch(name) is not None


def write_private_text(path: Path, text: str) -> None:
    """Reemplaza el contenido de `path` por `text` en UTF-8."""
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
