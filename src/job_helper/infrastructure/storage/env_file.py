"""Lectura del `.env` local, sin exportar nada al entorno del proceso.

Formato admitido: una variable por línea, `NOMBRE=valor`, con `export`
opcional delante y comillas simples o dobles opcionales alrededor del valor.
Las líneas vacías y las que empiezan por `#` se ignoran. Sin dependencias.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

_LINE: Final = re.compile(
    r"\A\s*(?:export\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?P<value>.*?)\s*\Z"
)


def read_env_file(path: str | Path) -> dict[str, str]:
    """Devuelve las variables del fichero; sin fichero, un diccionario vacío."""
    file_path = Path(path)
    if not file_path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in file_path.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _LINE.match(line)
        if match is None:
            continue
        values[match.group("name")] = _unquote(match.group("value"))
    return values


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value
