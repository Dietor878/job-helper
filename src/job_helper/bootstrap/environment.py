"""Configuración de las entradas del notebook: `.env` de la raíz y entorno.

Las entradas sin argumentos (`list_daily_shortlist()`, `generate_cover_letter()`…)
leen aquí la configuración y la pasan ya construida a las raíces de composición,
que no leen el entorno. Una variable del entorno del proceso gana a la del `.env`.
Nada se exporta al entorno.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from job_helper.infrastructure.storage.env_file import read_env_file


def project_environ(
    root: Path,
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Une el `.env` de `root` con `environ` (por defecto, el entorno del proceso)."""
    values = read_env_file(root / ".env")
    values.update(os.environ if environ is None else environ)
    return values
