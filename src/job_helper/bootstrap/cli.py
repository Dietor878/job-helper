"""Menú de consola de job-helper: buscar, iniciar sesión, acceso directo y panel.

Es lo que abre `job-helper.cmd` con doble clic en Windows, y también
`uv run python -m job_helper` en cualquier sistema. Usa las mismas piezas que el
notebook: `ensure_chrome`, `first_login` y `list_daily_shortlist`. No teclea
credenciales ni cierra Chrome: la ventana la cierra la persona.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.list_daily_shortlist import (
    first_login,
    list_daily_shortlist,
)
from job_helper.bootstrap.panel_server import serve_panel
from job_helper.bootstrap.shortlist_view import ShortlistView
from job_helper.infrastructure.browser.open_chrome import (
    OpenChromeError,
    chrome_is_open,
    ensure_chrome,
)
from job_helper.shared.project_paths import PROJECT_ROOT

Output = Callable[[str], None]

LAUNCHER_NAME = "job-helper.cmd"
SHORTCUT_NAME = "job-helper.lnk"

_REQUIRED_FILES = ("profile.md", "criteria.yaml")
_LOGIN_OPTION_TIP = " En el menú de job-helper es la opción 2."

_MENU = """
=== job-helper ===
1. Buscar ofertas
2. Iniciar sesión en LinkedIn (solo la primera vez)
3. Crear acceso directo en el Escritorio
4. Abrir el panel en el navegador
5. Salir
"""

# Crea el acceso directo con WScript.Shell. Las rutas llegan por variables de
# entorno, no dentro del texto del script, para no tener que escaparlas.
_SHORTCUT_SCRIPT = (
    "$link = $env:JOB_HELPER_LINK; "
    "if (-not $link) { $link = Join-Path ([Environment]::GetFolderPath('Desktop')) "
    f"'{SHORTCUT_NAME}' }}; "
    "$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link); "
    "$shortcut.TargetPath = $env:JOB_HELPER_TARGET; "
    "$shortcut.WorkingDirectory = $env:JOB_HELPER_DIR; "
    "$shortcut.Description = 'Buscar ofertas con job-helper'; "
    "$shortcut.Save(); "
    "Write-Output $link"
)


def format_shortlist(view: ShortlistView) -> str:
    """Texto de la shortlist, con las mismas líneas que el notebook."""
    lines: list[str] = [view.summary]
    if not view.items:
        lines.append(view.message or "")
        return "\n".join(lines)
    lines.append("")
    for position, item in enumerate(view.items, start=1):
        lines.append(f"{position}. {item.title} — {item.company}")
        lines.append(f"   Id: {item.id}")
        if item.location:
            lines.append(f"   Ubicación: {item.location}")
        lines.append(f"   URL: {item.url}")
        lines.append(f"   Total: {item.total}")
        lines.append(f"   Subnotas: {item.notes}")
        signals = ", ".join(item.signals) or "ninguna"
        lines.append(f"   Señales: {signals}")
        lines.append("")
    return "\n".join(lines).rstrip("\n")


def search(
    *,
    root: Path = PROJECT_ROOT,
    environ: Mapping[str, str] | None = None,
    out: Output = print,
) -> int:
    """Abre o reutiliza el Chrome de job-helper, lista las ofertas y las muestra."""
    missing = [name for name in _REQUIRED_FILES if not (root / name).is_file()]
    if missing:
        out("Falta en la carpeta de job-helper: " + ", ".join(missing))
        return 1

    out("Abriendo Chrome con el perfil de job-helper...")
    try:
        ensure_chrome()
    except OpenChromeError as error:
        out(str(error))
        return 1

    out("Buscando ofertas en LinkedIn. Puede tardar varios minutos; no cierres Chrome.")
    try:
        view = list_daily_shortlist(
            environ=environ,
            profile_path=root / "profile.md",
            criteria_path=root / "criteria.yaml",
            data_dir=root / "data",
        )
    except DailyShortlistError as error:
        message = error.message
        if "primer login" in message:
            message += _LOGIN_OPTION_TIP
        out(message)
        return 1

    out("")
    out(format_shortlist(view))
    out("")
    out("Puedes cerrar Chrome cuando termines.")
    return 0


def login(*, out: Output = print) -> int:
    """Abre Chrome para iniciar sesión en LinkedIn a mano y espera a que se cierre."""
    if chrome_is_open():
        out(
            "La ventana de Chrome de job-helper sigue abierta. "
            "Ciérrala por completo y vuelve a elegir esta opción."
        )
        return 1
    out("Se abre Chrome con el perfil de job-helper.")
    out("1. Ve a linkedin.com e inicia sesión. job-helper no escribe tus datos.")
    out("2. Cuando hayas entrado, cierra Chrome por completo.")
    out("Esperando a que cierres Chrome...")
    try:
        first_login()
    except DailyShortlistError as error:
        out(error.message)
        return 1
    out("Sesión guardada. Ya puedes buscar ofertas.")
    return 0


def create_shortcut(
    *,
    root: Path = PROJECT_ROOT,
    out: Output = print,
    platform: str = sys.platform,
    runner: Callable[..., Any] = subprocess.run,
    link_path: Path | None = None,
) -> int:
    """Crea en el Escritorio un acceso directo a `job-helper.cmd` (solo Windows)."""
    if platform != "win32":
        out("El acceso directo solo se crea en Windows.")
        return 1
    env = {
        **os.environ,
        "JOB_HELPER_TARGET": str(root / LAUNCHER_NAME),
        "JOB_HELPER_DIR": str(root),
    }
    if link_path is not None:
        env["JOB_HELPER_LINK"] = str(link_path)
    result = runner(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SHORTCUT_SCRIPT],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        out("No se pudo crear el acceso directo.")
        return 1
    created = (result.stdout or "").strip() or SHORTCUT_NAME
    out(f"Acceso directo creado: {created}")
    return 0


def menu(*, ask: Callable[[str], str] = input, out: Output = print) -> int:
    """Muestra el menú hasta que la persona elige salir."""
    actions: dict[str, Callable[[], int]] = {
        "1": lambda: search(out=out),
        "2": lambda: login(out=out),
        "3": lambda: create_shortcut(out=out),
        "4": lambda: serve_panel(out=out),
    }
    while True:
        out(_MENU)
        try:
            choice = ask("Elige una opción [1-5]: ").strip()
        except EOFError:
            return 0
        if choice == "5":
            return 0
        action = actions.get(choice)
        if action is None:
            out("Opción no válida. Escribe un número del 1 al 5.")
            continue
        action()


def main(argv: Sequence[str] | None = None) -> int:
    """Sin argumentos abre el menú; con una orden la ejecuta y termina."""
    parser = argparse.ArgumentParser(
        prog="job-helper",
        description="Busca ofertas de LinkedIn que encajan con tu perfil.",
    )
    parser.add_argument(
        "orden",
        nargs="?",
        choices=("buscar", "login", "acceso-directo", "panel"),
        help="sin orden, abre el menú",
    )
    args = parser.parse_args(argv)
    commands: dict[str, Callable[[], int]] = {
        "buscar": search,
        "login": login,
        "acceso-directo": create_shortcut,
        "panel": serve_panel,
    }
    try:
        if args.orden is None:
            return menu()
        return commands[args.orden]()
    except KeyboardInterrupt:
        print("\nCancelado.")
        return 1
