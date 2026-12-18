"""Punto de entrada: `python -m job_helper` abre el menú de consola.

Antes de importar nada pesado comprueba la longitud de la ruta en Windows: con
la carpeta en una ruta larga, `.venv` supera el límite de 260 caracteres y los
paquetes nativos, como `pydantic_core`, no cargan. Mejor un mensaje claro que un
`ImportError`.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from pathlib import Path

# Ruta relativa más larga dentro de `.venv` (ficheros de JupyterLab), con margen.
VENV_PATH_BUDGET = 165
WINDOWS_MAX_PATH = 259

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _long_paths_enabled() -> bool:
    """Dice si Windows tiene activadas las rutas largas (LongPathsEnabled)."""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem"
        ) as key:
            value, _ = winreg.QueryValueEx(key, "LongPathsEnabled")
    except (ImportError, OSError):
        return False
    return value == 1


def path_too_long(
    root: Path,
    *,
    platform: str = sys.platform,
    long_paths_enabled: Callable[[], bool] = _long_paths_enabled,
) -> bool:
    """Dice si la carpeta deja `.venv` por encima del límite de rutas de Windows."""
    if platform != "win32":
        return False
    if len(str(root)) + VENV_PATH_BUDGET <= WINDOWS_MAX_PATH:
        return False
    return not long_paths_enabled()


def main(argv: Sequence[str] | None = None) -> int:
    if path_too_long(PROJECT_ROOT):
        print(
            "La carpeta de job-helper tiene una ruta demasiado larga para Windows "
            f"({len(str(PROJECT_ROOT))} caracteres; el máximo es "
            f"{WINDOWS_MAX_PATH - VENV_PATH_BUDGET}).\n"
            "Mueve la carpeta a una ruta corta, por ejemplo "
            "C:\\Users\\<usuario>\\job-helper, borra su carpeta .venv "
            "y vuelve a abrir job-helper.cmd."
        )
        return 1
    from job_helper.bootstrap.cli import main as cli_main

    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
