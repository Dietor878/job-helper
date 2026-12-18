"""Composición de la shortlist diaria y del primer login para el notebook.

`check_local_files` comprueba que `profile.md` y `criteria.yaml` están en la
raíz. `list_daily_shortlist` lee la configuración (el `.env` de la raíz y el
entorno, salvo que llegue `environ`), valida la de OpenCode, que es opcional
(sin ella la memoria queda desactivada), abre el Chrome dedicado si no está
abierto, ejecuta el caso de uso y corta la conexión, también cuando algo falla.
Devuelve la `ShortlistView` que imprime el notebook.
`first_login` abre Chrome con el perfil dedicado para iniciar sesión a mano.
Los errores conocidos llegan como `DailyShortlistError` con su mensaje;
cualquier otro se sustituye por un texto genérico fijo, sin la causa ni valores
internos.
"""

from __future__ import annotations

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.application.run_brake import RiskDetectedError, RunBlockedError
from job_helper.bootstrap.daily_shortlist import build_daily_shortlist_service
from job_helper.bootstrap.environment import project_environ
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.shortlist_view import ShortlistView, build_shortlist_view
from job_helper.domain.shortlist import Shortlist
from job_helper.infrastructure.ai.semantic_memory import AiSettings, AiSettingsError
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.browser.open_chrome import (
    OpenChromeError,
    chrome_is_open,
    ensure_chrome,
)
from job_helper.infrastructure.storage.criteria import CriteriaLoadError
from job_helper.infrastructure.storage.offer_snapshots import OfferSnapshotLoadError
from job_helper.infrastructure.storage.profile import ProfileLoadError
from job_helper.shared.errors import DomainError
from job_helper.shared.project_paths import PROJECT_ROOT

__all__ = [
    "DailyShortlistError",
    "check_local_files",
    "first_login",
    "list_daily_shortlist",
]

REQUIRED_FILES: Final = ("profile.md", "criteria.yaml")

_GENERIC_MESSAGE = (
    "No se pudo listar las ofertas por un error técnico. "
    "Revisa la configuración local y vuelve a intentarlo."
)

_RISK_RECOVERY_TEXT = (
    " La verificación puede ser invisible y servirse en un iframe: "
    "resuélvela en la ventana de Chrome que sigue abierta. "
    "Después cierra Chrome, borra data/run-block y vuelve a ejecutar la celda."
)

_CHROME_STILL_OPEN = (
    "La ventana de Chrome de job-helper sigue abierta. "
    "Ciérrala por completo y vuelve a ejecutar la celda."
)

_LOGIN_DONE = (
    "Chrome cerrado. Si iniciaste sesión en LinkedIn, ya puedes listar ofertas."
)

_KNOWN_ERRORS: tuple[type[Exception], ...] = (
    DomainError,
    RunBlockedError,
    RiskDetectedError,
    ProfileLoadError,
    CriteriaLoadError,
    AiSettingsError,
    BrowserSessionError,
    OpenChromeError,
    OfferSnapshotLoadError,
)


def check_local_files(root: Path | None = None) -> None:
    """Falla con un mensaje que nombra los ficheros que faltan en la raíz."""
    folder = PROJECT_ROOT if root is None else root
    missing = [name for name in REQUIRED_FILES if not (folder / name).is_file()]
    if missing:
        copies = ", ".join(
            f"{name.replace('.', '.example.', 1)} como {name}" for name in missing
        )
        adjust = "ajústalos" if len(missing) > 1 else "ajústalo"
        raise DailyShortlistError(
            "Falta en la raíz del proyecto: "
            + ", ".join(missing)
            + f". Copia {copies} y {adjust}."
        )


def list_daily_shortlist(
    *,
    environ: Mapping[str, str] | None = None,
    profile_path: Path | None = None,
    criteria_path: Path | None = None,
    data_dir: Path | None = None,
) -> ShortlistView:
    """Ejecuta la shortlist diaria con Chrome y devuelve la vista de la lista.

    Sin argumentos usa la raíz del proyecto: `profile.md`, `criteria.yaml`,
    `data/` y la configuración del `.env` unida al entorno. La configuración de
    OpenCode se valida antes de abrir Chrome. Si el Chrome dedicado no responde
    en su puerto, se abre. La sesión se cierra siempre que se abrió, salvo ante
    una señal de riesgo: entonces Chrome queda abierto para que la persona
    resuelva la verificación. Un error conocido sale con su mensaje; uno
    técnico sale con `_GENERIC_MESSAGE`.

    El trabajo con Chrome corre en un hilo propio: la API síncrona de
    Playwright rechaza arrancar si el hilo tiene un loop de asyncio activo,
    como ocurre en el kernel de Jupyter. El hilo no hereda ese loop.
    """
    env = project_environ(PROJECT_ROOT) if environ is None else environ
    try:
        ai = AiSettings.from_env_optional(env)
        ensure_chrome()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(
                _run_with_chrome,
                ai=ai,
                profile_path=profile_path or PROJECT_ROOT / "profile.md",
                criteria_path=criteria_path or PROJECT_ROOT / "criteria.yaml",
                data_dir=data_dir or PROJECT_ROOT / "data",
            )
            shortlist = future.result()
    except RiskDetectedError as error:
        raise DailyShortlistError(str(error) + _RISK_RECOVERY_TEXT) from error
    except _KNOWN_ERRORS as error:
        raise DailyShortlistError(str(error)) from error
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
    return build_shortlist_view(shortlist)


def _run_with_chrome(
    *,
    ai: AiSettings | None,
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
) -> Shortlist:
    """Conecta con Chrome, ejecuta el caso de uso y corta la sesión.

    Ante una señal de riesgo deja Chrome abierto en la página de la señal; en
    cualquier otro caso, corta la conexión.
    """
    session = ChromeSession()
    keep_open = False
    try:
        session.connect()
        page = session.new_page()
        daily = build_daily_shortlist_service(
            page=page,
            profile_path=profile_path,
            criteria_path=criteria_path,
            data_dir=data_dir,
            ai=ai,
        )
        return daily(BuildDailyShortlistCommand())
    except RiskDetectedError:
        keep_open = True
        raise
    finally:
        if keep_open:
            session.keep_open()
        else:
            session.close()


def first_login() -> str:
    """Abre Chrome con el perfil dedicado para iniciar sesión en LinkedIn a mano.

    Si el Chrome dedicado ya está abierto (por ejemplo, el del listado), pide
    cerrarlo: otro Chrome con el mismo perfil se cerraría al momento. Espera a
    que la persona cierre Chrome y devuelve un aviso para mostrar. No usa la
    API síncrona de Playwright, así que puede llamarse desde el kernel de Jupyter.
    """
    try:
        if chrome_is_open():
            raise DailyShortlistError(_CHROME_STILL_OPEN)
        ChromeSession().first_login()
    except DailyShortlistError:
        raise
    except _KNOWN_ERRORS as error:
        raise DailyShortlistError(str(error)) from error
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
    return _LOGIN_DONE
