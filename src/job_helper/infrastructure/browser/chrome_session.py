"""Adaptador de Chrome del puerto ``BrowserSession``, por CDP."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from job_helper.application.browser_session import BrowserSessionError
from job_helper.domain.session_policy import (
    LOCAL_BIND_HOST,
    SessionVerdict,
    decide_session,
)
from job_helper.infrastructure.browser.open_chrome import (
    DEFAULT_PORT,
    DEFAULT_PORT_FILE,
    DEFAULT_PROFILE_DIR,
    chrome_executable,
    valid_port,
)

_OPEN_CHROME_HINT = (
    "Abre Chrome a mano con el script "
    "«python -m job_helper.infrastructure.browser.open_chrome» "
    "y escribe su puerto en data/chrome-port."
)


def _read_port(port_file: Path) -> int:
    """Lee el puerto de `port_file`; con fichero ausente o no válido, 9222."""
    try:
        text = port_file.read_text(encoding="utf-8").strip()
        port = int(text)
    except (OSError, ValueError):
        return DEFAULT_PORT
    return port if valid_port(port) else DEFAULT_PORT


def _start_playwright() -> Any:
    """Crea el Playwright síncrono, sin gestor de contexto."""
    return sync_playwright().start()


class ChromeSession:
    """Chrome con perfil dedicado, controlado por CDP.

    Adaptador que satisface el puerto ``BrowserSession`` de la
    aplicación de forma estructural. No arranca Chrome: la persona lo
    abre a mano con el script de ``open_chrome`` y escribe su puerto
    en ``data/chrome-port``. ``connect`` lee ese puerto, con 9222 por
    defecto. El veredicto de sesión lo decide la política del dominio
    y los fallos se entregan como ``BrowserSessionError``. No
    automatiza ninguna acción en LinkedIn.
    """

    def __init__(
        self,
        *,
        profile_dir: str | Path = DEFAULT_PROFILE_DIR,
        port_file: str | Path = DEFAULT_PORT_FILE,
        launcher: Callable[[list[str]], Any] | None = None,
        playwright_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._profile_dir = Path(profile_dir)
        self._port_file = Path(port_file)
        self._launcher = launcher if launcher is not None else subprocess.Popen
        self._playwright_factory = (
            playwright_factory if playwright_factory is not None else _start_playwright
        )
        self._playwright: Any = None
        self._browser: Any = None
        self._context: Any = None

    def connect(self) -> None:
        """Conecta por CDP al Chrome abierto y deja que la política decida.

        Lee el puerto de ``data/chrome-port`` (9222 si falta o no es válido).
        Comprueba el indicador de automatización y los nombres de las
        cookies del contexto con la política del dominio: el modo
        automatización se rechaza sin aviso y la falta de la cookie de
        sesión pide usar el modo «primer login». Cualquier fallo de la
        conexión se convierte en un error técnico con la causa
        conservada, un mensaje sin detalles internos y el hint de abrir
        Chrome con el script.
        """
        port = _read_port(self._port_file)
        try:
            self._playwright = self._playwright_factory()
            self._browser = self._playwright.chromium.connect_over_cdp(
                f"http://{LOCAL_BIND_HOST}:{port}",
            )
            self._context = self._browser.contexts[0]
            webdriver = self._context.pages[0].evaluate("navigator.webdriver")
            cookie_names = (cookie["name"] for cookie in self._context.cookies())
            verdict = decide_session(
                webdriver=webdriver is True,
                cookie_names=cookie_names,
            )
        except Exception as cause:
            raise BrowserSessionError(
                message="No se pudo conectar con el navegador.",
                hint=_OPEN_CHROME_HINT,
            ) from cause
        if verdict is SessionVerdict.AUTOMATION_DETECTED:
            raise BrowserSessionError(
                message="El navegador está en modo automatización."
            )
        if verdict is SessionVerdict.FIRST_LOGIN_REQUIRED:
            raise BrowserSessionError(
                message="No hay sesión de LinkedIn guardada.",
                hint="Inicia sesión a mano con el modo «primer login».",
            )

    def first_login(self) -> None:
        """Abre Chrome visible con el perfil para iniciar sesión a mano.

        No usa Playwright ni lee el puerto. Termina cuando la persona
        cierra Chrome: el código no termina el proceso ni automatiza
        ningún paso del login.
        """
        arguments = [f"--user-data-dir={self._profile_dir}"]
        process = self._launcher([chrome_executable(), *arguments])
        process.wait()

    def close(self) -> None:
        """Corta la conexión CDP, suelta Playwright y borra el puerto.

        No cierra Chrome: la ventana la cierra la persona. Borra
        ``data/chrome-port`` para no reutilizar un puerto obsoleto.
        """
        try:
            if self._browser is not None:
                self._browser.close()
        finally:
            self._browser = None
            self._context = None
            try:
                if self._playwright is not None:
                    self._playwright.stop()
            finally:
                self._playwright = None
                self._port_file.unlink(missing_ok=True)

    def keep_open(self) -> None:
        """Suelta Playwright y deja Chrome abierto.

        No cierra la conexión CDP ni termina el proceso de Chrome: la
        ventana queda en la página donde apareció la señal de riesgo.
        Si Playwright no se detiene, el fallo se traga y la sesión queda
        soltada igual. Es idempotente y no falla sin sesión.
        """
        if self._playwright is not None:
            with suppress(Exception):
                self._playwright.stop()
        self._playwright = None
        self._browser = None
        self._context = None

    def new_page(self) -> Any:
        """Abre una página nueva en la sesión conectada.

        Requiere haber conectado con ``connect`` y no haber cerrado;
        sin sesión conectada lanza ``BrowserSessionError``. Devuelve
        la ``Page`` de Playwright del contexto, ya al frente: Chrome no
        dibuja una pestaña de fondo, y entonces los clics y las esperas
        de visibilidad se quedan colgados. No escribe en la página ni
        hace acciones en LinkedIn.
        """
        if self._context is None:
            raise BrowserSessionError(
                message="No hay sesión de navegador conectada.",
            )
        page = self._context.new_page()
        page.bring_to_front()
        return page
