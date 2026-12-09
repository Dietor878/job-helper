"""Pruebas de ChromeSession con Playwright doble y sin Chrome real.

`ChromeSession` ya no arranca Chrome: conecta con el que la persona abrió con el
script de `open_chrome` y lee su puerto de `data/chrome-port`. Todo es doble: el
lanzador de procesos, Playwright y el fichero de puerto en `tmp_path`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from job_helper.application.browser_session import BrowserSession, BrowserSessionError
from job_helper.infrastructure.browser import chrome_session
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.browser.open_chrome import DEFAULT_PORT


class LauncherDouble:
    """Registra los lanzamientos; ningún test debe llegar a lanzar un proceso."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, arguments: list[str]) -> Any:
        self.calls.append(arguments)
        raise AssertionError("ChromeSession no debe lanzar procesos al conectar")


class PageDouble:
    def __init__(self, webdriver: bool) -> None:
        self.webdriver = webdriver
        self.evaluate_calls: list[str] = []
        self.brought_to_front = 0

    def bring_to_front(self) -> None:
        self.brought_to_front += 1

    def evaluate(self, script: str) -> bool:
        self.evaluate_calls.append(script)
        return self.webdriver


class ContextDouble:
    def __init__(self, *, webdriver: bool, cookies: list[dict[str, Any]]) -> None:
        self.pages = [PageDouble(webdriver)]
        self._cookies = cookies
        self.new_page_calls = 0
        self.created_pages: list[PageDouble] = []

    def cookies(self) -> list[dict[str, Any]]:
        return self._cookies

    def new_page(self) -> PageDouble:
        self.new_page_calls += 1
        page = PageDouble(webdriver=False)
        self.created_pages.append(page)
        return page


class BrowserDouble:
    def __init__(self, context: ContextDouble, close_error: BaseException | None):
        self.contexts = [context]
        self.close_calls = 0
        self._close_error = close_error

    def close(self) -> None:
        self.close_calls += 1
        if self._close_error is not None:
            raise self._close_error


class ChromiumDouble:
    def __init__(self, browser: BrowserDouble, connection_error: BaseException | None):
        self.browser = browser
        self.connection_error = connection_error
        self.connect_calls: list[str] = []

    def connect_over_cdp(self, endpoint_url: str) -> BrowserDouble:
        self.connect_calls.append(endpoint_url)
        if self.connection_error is not None:
            raise self.connection_error
        return self.browser


class PlaywrightDouble:
    def __init__(
        self,
        *,
        webdriver: bool = False,
        cookies: list[dict[str, Any]] | None = None,
        connection_error: BaseException | None = None,
        close_error: BaseException | None = None,
    ) -> None:
        if cookies is None:
            cookies = [{"name": "li_at"}]
        self.context = ContextDouble(webdriver=webdriver, cookies=cookies)
        self.browser = BrowserDouble(self.context, close_error)
        self.chromium = ChromiumDouble(self.browser, connection_error)
        self.stop_calls = 0

    def stop(self) -> None:
        self.stop_calls += 1


def _make_session(
    tmp_path: Path,
    *,
    playwright: PlaywrightDouble | None = None,
    launcher: LauncherDouble | None = None,
) -> tuple[ChromeSession, PlaywrightDouble, LauncherDouble]:
    if playwright is None:
        playwright = PlaywrightDouble()
    if launcher is None:
        launcher = LauncherDouble()
    session = ChromeSession(
        profile_dir=tmp_path / "chrome-profile",
        port_file=tmp_path / "data" / "chrome-port",
        launcher=launcher,
        playwright_factory=lambda: playwright,
    )
    return session, playwright, launcher


def _write_port(tmp_path: Path, text: str) -> Path:
    port_file = tmp_path / "data" / "chrome-port"
    port_file.parent.mkdir(parents=True, exist_ok=True)
    port_file.write_text(text, encoding="utf-8")
    return port_file


@pytest.fixture(autouse=True)
def fake_chrome_executable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chrome_session, "chrome_executable", lambda: "chrome")


def test_chrome_session_satisface_el_puerto_browser_session(tmp_path: Path) -> None:
    session, _, _ = _make_session(tmp_path)
    port_methods = {
        name
        for name, member in vars(BrowserSession).items()
        if callable(member) and not name.startswith("_")
    }

    assert port_methods == {"connect", "first_login", "close"}
    assert not hasattr(BrowserSession, "start")
    assert not hasattr(BrowserSession, "connect_over_cdp")
    assert isinstance(session, BrowserSession)


def test_chrome_session_no_tiene_start(tmp_path: Path) -> None:
    session, _, _ = _make_session(tmp_path)

    assert not hasattr(ChromeSession, "start")
    assert not hasattr(session, "start")


def test_connect_lee_el_puerto_de_data_chrome_port(tmp_path: Path) -> None:
    _write_port(tmp_path, "9333\n")
    session, playwright, launcher = _make_session(tmp_path)

    session.connect()

    assert playwright.chromium.connect_calls == ["http://127.0.0.1:9333"]
    assert launcher.calls == []
    assert playwright.context.pages[0].evaluate_calls
    assert any(
        "navigator.webdriver" in script
        for script in playwright.context.pages[0].evaluate_calls
    )
    session.close()


@pytest.mark.parametrize(
    "content",
    [None, "", "no-es-un-puerto\n", "80\n", "70000\n"],
    ids=["sin_fichero", "vacio", "no_numerico", "fuera_de_rango_bajo", "alto"],
)
def test_connect_cae_a_9222_si_falta_o_no_es_valido(
    tmp_path: Path,
    content: str | None,
) -> None:
    if content is not None:
        _write_port(tmp_path, content)
    session, playwright, _ = _make_session(tmp_path)

    session.connect()

    assert playwright.chromium.connect_calls == [f"http://127.0.0.1:{DEFAULT_PORT}"]
    session.close()


def test_connect_fallido_da_hint_de_abrir_chrome_con_el_script(
    tmp_path: Path,
) -> None:
    _write_port(tmp_path, "9222\n")
    cause = RuntimeError("detalle-interno-cdp-li_at")
    playwright = PlaywrightDouble(connection_error=cause)
    session, _, _ = _make_session(tmp_path, playwright=playwright)

    with pytest.raises(BrowserSessionError) as exc_info:
        session.connect()

    error = exc_info.value
    assert error.__cause__ is cause
    assert "job_helper.infrastructure.browser.open_chrome" in error.hint
    assert "data/chrome-port" in error.hint
    message = str(error)
    assert "detalle-interno-cdp" not in message
    assert "li_at" not in message
    assert str(tmp_path) not in message


def test_connect_sin_li_at_pide_primer_login(tmp_path: Path) -> None:
    playwright = PlaywrightDouble(cookies=[])
    session, _, _ = _make_session(tmp_path, playwright=playwright)

    with pytest.raises(BrowserSessionError) as exc_info:
        session.connect()

    assert "primer login" in str(exc_info.value)
    assert "li_at" not in str(exc_info.value)


def test_connect_acepta_li_at_presente_aunque_caducada(tmp_path: Path) -> None:
    playwright = PlaywrightDouble(cookies=[{"name": "li_at", "expires": 1}])
    session, _, _ = _make_session(tmp_path, playwright=playwright)

    session.connect()

    assert playwright.chromium.connect_calls == [f"http://127.0.0.1:{DEFAULT_PORT}"]
    session.close()


def test_connect_con_webdriver_activo_da_error_sin_hint(tmp_path: Path) -> None:
    playwright = PlaywrightDouble(webdriver=True)
    session, _, _ = _make_session(tmp_path, playwright=playwright)

    with pytest.raises(BrowserSessionError) as exc_info:
        session.connect()

    assert "modo automatización" in str(exc_info.value)
    assert exc_info.value.hint == ""


def test_close_borra_el_puerto_y_no_lanza_chrome(tmp_path: Path) -> None:
    port_file = _write_port(tmp_path, "9222\n")
    session, playwright, launcher = _make_session(tmp_path)
    session.connect()

    session.close()

    assert playwright.browser.close_calls == 1
    assert playwright.stop_calls == 1
    assert launcher.calls == []
    assert not port_file.exists()


def test_close_borra_el_puerto_aunque_falle_el_cierre_de_la_conexion(
    tmp_path: Path,
) -> None:
    port_file = _write_port(tmp_path, "9222\n")
    playwright = PlaywrightDouble(close_error=RuntimeError("cierre-fallido"))
    session, _, launcher = _make_session(tmp_path, playwright=playwright)
    session.connect()

    with pytest.raises(RuntimeError, match="cierre-fallido"):
        session.close()

    assert not port_file.exists()
    assert launcher.calls == []


def test_close_con_browser_close_fallido_suelta_playwright_y_borra_el_puerto(
    tmp_path: Path,
) -> None:
    port_file = _write_port(tmp_path, "9222\n")
    close_error = RuntimeError("cierre-cdp-fallido")
    playwright = PlaywrightDouble(close_error=close_error)
    session, _, launcher = _make_session(tmp_path, playwright=playwright)
    session.connect()

    with pytest.raises(RuntimeError) as exc_info:
        session.close()

    assert exc_info.value is close_error
    assert playwright.browser.close_calls == 1
    assert playwright.stop_calls == 1
    assert not port_file.exists()
    assert session._browser is None
    assert session._playwright is None
    assert session._context is None
    assert launcher.calls == []


def test_close_es_idempotente(tmp_path: Path) -> None:
    session, _, _ = _make_session(tmp_path)
    session.connect()

    session.close()
    session.close()


def test_keep_open_no_borra_el_puerto_ni_cierra_la_conexion(tmp_path: Path) -> None:
    port_file = _write_port(tmp_path, "9222\n")
    session, playwright, launcher = _make_session(tmp_path)
    session.connect()

    session.keep_open()

    assert playwright.stop_calls == 1
    assert playwright.browser.close_calls == 0
    assert launcher.calls == []
    assert port_file.read_text(encoding="utf-8") == "9222\n"
    with pytest.raises(BrowserSessionError):
        session.new_page()


def test_keep_open_sin_sesion_no_falla(tmp_path: Path) -> None:
    port_file = _write_port(tmp_path, "9222\n")
    session, _, _ = _make_session(tmp_path)

    session.keep_open()
    session.keep_open()

    assert port_file.exists()


def test_new_page_devuelve_la_pagina_de_playwright(tmp_path: Path) -> None:
    session, playwright, _ = _make_session(tmp_path)
    session.connect()

    page = session.new_page()

    assert playwright.context.new_page_calls == 1
    assert page is playwright.context.created_pages[0]
    assert page is not playwright.context.pages[0]
    assert page.brought_to_front == 1
    session.close()


def test_new_page_sin_sesion_conectada_da_browser_session_error(
    tmp_path: Path,
) -> None:
    session, _, _ = _make_session(tmp_path)

    with pytest.raises(BrowserSessionError):
        session.new_page()

    session.connect()
    session.close()

    with pytest.raises(BrowserSessionError):
        session.new_page()


def test_first_login_abre_chrome_visible_sin_puerto_ni_playwright(
    tmp_path: Path,
) -> None:
    calls: list[list[str]] = []

    class ProcessDouble:
        wait_calls = 0

        def wait(self) -> int:
            self.wait_calls += 1
            return 0

    process = ProcessDouble()

    def launcher(arguments: list[str]) -> ProcessDouble:
        calls.append(arguments)
        return process

    def unexpected_factory() -> None:
        raise AssertionError("El primer login no debe usar Playwright")

    session = ChromeSession(
        profile_dir=tmp_path / "chrome-profile",
        port_file=tmp_path / "data" / "chrome-port",
        launcher=launcher,
        playwright_factory=unexpected_factory,
    )

    session.first_login()

    assert calls == [["chrome", f"--user-data-dir={tmp_path / 'chrome-profile'}"]]
    assert not any("remote-debugging" in argument for argument in calls[0])
    assert process.wait_calls == 1
