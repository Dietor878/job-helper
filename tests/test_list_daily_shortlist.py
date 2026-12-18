"""Pruebas de la composición `list_daily_shortlist` (issue #28, TASK-05).

Todo es doble: `ChromeSession`, `build_daily_shortlist_service` y el caso de uso
no abren navegador ni red. `AiSettings` es el real, porque valida sin red, y el
entorno se pasa por parámetro. Como `job_helper.bootstrap` exporta la función
`list_daily_shortlist` con el mismo nombre que su módulo, el módulo se obtiene
con `importlib` para poder sustituir sus dependencias.
"""

from __future__ import annotations

import asyncio
import importlib
import threading
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.run_brake import RiskDetectedError, RunBlockedError
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.risk_signal import RiskSignal
from job_helper.domain.shortlist import PassSummary, ScoredOffer, Shortlist
from job_helper.infrastructure.ai.semantic_memory import AiSettingsError
from job_helper.infrastructure.browser.open_chrome import OpenChromeError
from job_helper.shared.errors import DomainError, Kind

list_module = importlib.import_module("job_helper.bootstrap.list_daily_shortlist")
list_daily_shortlist = list_module.list_daily_shortlist
first_login = list_module.first_login
DailyShortlistError = list_module.DailyShortlistError

FAKE_BASE_URL = "https://api.opencode.test/v1"
FAKE_KEY = "clave-ficticia-no-real-28"
SECRET_IN_ERROR = "secreto-ficticio-28-en-mensaje-tecnico"
PAGE = object()


def _scored(linkedin_id: str) -> ScoredOffer:
    return ScoredOffer(
        linkedin_id=linkedin_id,
        title="Oferta ficticia",
        company="Empresa Ficticia S.L.",
        modality=Modality.REMOTE,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid",
        company_trust_signals=("verified_page",),
        company_size=(11, 50),
        fit=FitScore(
            stack_fit=80,
            seniority=100,
            modality_and_location=100,
            salary=100,
            company_trust=100,
            company_size=100,
            total=93,
        ),
    )


def _environ() -> dict[str, str]:
    return {
        "OPENCODE_BASE_URL": FAKE_BASE_URL,
        "OPENCODE_API_KEY": FAKE_KEY,
    }


def _paths(tmp_path: Path) -> dict[str, Path]:
    return {
        "profile_path": tmp_path / "profile.md",
        "criteria_path": tmp_path / "criteria.yaml",
        "data_dir": tmp_path / "data",
    }


class FakeChromeSession:
    """Doble de `ChromeSession`: registra las llamadas y puede fallar al conectar."""

    instances: list[FakeChromeSession] = []
    fail_on: str | None = None
    error: BaseException | None = None

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.thread_id: int | None = None
        self.loop_running: bool | None = None
        FakeChromeSession.instances.append(self)

    def connect(self) -> None:
        self.calls.append("connect")
        self.thread_id = threading.get_ident()
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self.loop_running = False
        else:
            self.loop_running = True
        if FakeChromeSession.fail_on == "connect":
            raise FakeChromeSession.error or RuntimeError("fallo")

    def new_page(self) -> object:
        self.calls.append("new_page")
        if FakeChromeSession.fail_on == "new_page":
            raise FakeChromeSession.error or RuntimeError("fallo")
        return PAGE

    def first_login(self) -> None:
        self.calls.append("first_login")
        if FakeChromeSession.fail_on == "first_login":
            raise FakeChromeSession.error or RuntimeError("fallo")

    def close(self) -> None:
        self.calls.append("close")

    def keep_open(self) -> None:
        self.calls.append("keep_open")


class FakeService:
    """Doble del caso de uso: devuelve una shortlist o lanza un error."""

    def __init__(
        self, result: Shortlist | None = None, error: BaseException | None = None
    ):
        self.result = result if result is not None else Shortlist(offers=())
        self.error = error
        self.commands: list[object] = []

    def __call__(self, command: object) -> Shortlist:
        self.commands.append(command)
        if self.error is not None:
            raise self.error
        return self.result


class FakeChrome:
    """Doble de `ensure_chrome` y `chrome_is_open`: no toca el Chrome real."""

    def __init__(self) -> None:
        self.ensure_calls = 0
        self.ensure_error: BaseException | None = None
        self.open = False

    def ensure(self) -> int:
        self.ensure_calls += 1
        if self.ensure_error is not None:
            raise self.ensure_error
        return 9222

    def is_open(self) -> bool:
        return self.open


@pytest.fixture(autouse=True)
def fake_chrome(monkeypatch: pytest.MonkeyPatch) -> FakeChrome:
    FakeChromeSession.instances = []
    FakeChromeSession.fail_on = None
    FakeChromeSession.error = None
    chrome = FakeChrome()
    monkeypatch.setattr(list_module, "ChromeSession", FakeChromeSession)
    monkeypatch.setattr(list_module, "ensure_chrome", chrome.ensure)
    monkeypatch.setattr(list_module, "chrome_is_open", chrome.is_open)
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    monkeypatch.delenv("OPENCODE_BASE_URL", raising=False)
    return chrome


@pytest.fixture
def service_calls(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Sustituye la fábrica del caso de uso y registra sus argumentos."""
    recorded: dict[str, Any] = {"kwargs": None, "service": FakeService()}

    def fake_build(**kwargs: Any) -> FakeService:
        recorded["kwargs"] = kwargs
        return recorded["service"]

    monkeypatch.setattr(list_module, "build_daily_shortlist_service", fake_build)
    return recorded


def test_falta_variable_opencode_no_abre_chrome(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 3: sin `OPENCODE_API_KEY` el error la nombra y Chrome no se abre."""
    monkeypatch.setenv("OPENCODE_API_KEY", FAKE_KEY)
    environ = {"OPENCODE_BASE_URL": FAKE_BASE_URL}

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert "OPENCODE_API_KEY" in caught.value.message
    assert FakeChromeSession.instances == []
    assert service_calls["kwargs"] is None


def test_sin_opencode_lista_sin_memoria(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Sin variables de OpenCode no hay error: el servicio recibe `ai=None`."""
    shortlist = Shortlist(offers=())
    service_calls["service"] = FakeService(result=shortlist)

    result = list_daily_shortlist(environ={}, **_paths(tmp_path))

    assert result.items == ()
    assert result.message == "No hay ofertas que superen el umbral de encaje."
    assert service_calls["kwargs"]["ai"] is None
    assert FakeChromeSession.instances[0].calls == [
        "connect",
        "new_page",
        "close",
    ]


def test_base_url_invalida_no_abre_chrome(tmp_path: Path) -> None:
    """CB-02: una URL que no es http o https se nombra y Chrome no se abre."""
    environ = {
        "OPENCODE_BASE_URL": "ftp://no-valido.test",
        "OPENCODE_API_KEY": FAKE_KEY,
    }

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert "OPENCODE_BASE_URL" in caught.value.message
    assert FakeChromeSession.instances == []


def test_cierra_sesion_en_error_y_usa_environ_recibido(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 8: cierra la sesión y usa el `environ` recibido."""
    # `os.environ` no tiene la configuración: si la función la leyera, fallaría antes.
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    monkeypatch.delenv("OPENCODE_BASE_URL", raising=False)
    FakeChromeSession.fail_on = "connect"
    FakeChromeSession.error = BrowserSessionError(message="Chrome no respondió.")

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "close"]
    assert caught.value.message == "Chrome no respondió."
    assert service_calls["kwargs"] is None
    assert str(caught.value) == "Chrome no respondió."


def test_fallo_de_chrome_cierra_lo_abierto(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """CB-03: si la conexión CDP falla, la sesión se cierra."""
    FakeChromeSession.fail_on = "connect"
    FakeChromeSession.error = BrowserSessionError(
        message="No se pudo conectar con Chrome.",
        hint="Vuelve a intentarlo.",
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert FakeChromeSession.instances[0].calls[-1] == "close"
    assert caught.value.message == str(FakeChromeSession.error)


def test_run_blocked_muestra_su_mensaje(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """CB-04: `RunBlockedError` sale con su mensaje y cierra la sesión."""
    service_calls["service"] = FakeService(
        error=RunBlockedError("La ejecución anterior quedó bloqueada.")
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message == "La ejecución anterior quedó bloqueada."
    assert FakeChromeSession.instances[0].calls[-1] == "close"


def test_risk_detected_muestra_su_mensaje(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """CB-04: un `RiskDetectedError` sale con el texto de su señal, sin traza."""
    signal = next(iter(RiskSignal))
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message.startswith(str(RiskDetectedError(signal)))
    assert "Traceback" not in caught.value.message


@pytest.mark.parametrize("signal", list(RiskSignal))
def test_risk_detected_deja_chrome_abierto(
    tmp_path: Path,
    service_calls: dict[str, Any],
    signal: RiskSignal,
) -> None:
    """Escenario 1 y CB-03: cualquier señal de riesgo deja Chrome abierto."""
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "new_page", "keep_open"]
    assert "close" not in session.calls


@pytest.mark.parametrize(
    "error",
    [
        RunBlockedError("La ejecución anterior quedó bloqueada."),
        DomainError(
            kind=Kind.CONFLICT,
            code="offer.state",
            message="El estado de la oferta no se pudo guardar.",
            entity="offer",
            field="state",
        ),
        RuntimeError(f"fallo con {SECRET_IN_ERROR}"),
    ],
    ids=["bloqueo_previo", "dominio", "tecnico"],
)
def test_otros_errores_cierran_chrome(
    tmp_path: Path,
    service_calls: dict[str, Any],
    error: BaseException,
) -> None:
    """Escenario 2: cualquier error que no es una señal de riesgo cierra Chrome."""
    service_calls["service"] = FakeService(error=error)

    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "new_page", "close"]
    assert "keep_open" not in session.calls


def test_fallo_de_chrome_al_conectar_cierra_sin_keep_open(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 2: un fallo de Chrome al conectar cierra la sesión."""
    FakeChromeSession.fail_on = "connect"
    FakeChromeSession.error = BrowserSessionError(message="Chrome no respondió.")

    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "close"]


def test_aviso_de_riesgo_incluye_instrucciones_de_recuperacion(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 3: el aviso dice qué hacer tras una señal de riesgo."""
    signal = RiskSignal.CAPTCHA
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    message = caught.value.message
    assert message.startswith(str(RiskDetectedError(signal)))
    assert message.count(str(RiskDetectedError(signal))) == 1
    assert "invisible" in message
    assert "iframe" in message
    assert "ventana de Chrome que sigue abierta" in message
    assert "cierra Chrome" in message
    assert "data/run-block" in message
    assert "vuelve a ejecutar la celda" in message


@pytest.mark.parametrize(
    "signal",
    [RiskSignal.UNUSUAL_ACTIVITY, RiskSignal.SESSION_CLOSED],
)
def test_actividad_inusual_y_sesion_cerrada_dejan_chrome_abierto(
    tmp_path: Path,
    service_calls: dict[str, Any],
    signal: RiskSignal,
) -> None:
    """CB-03: las otras dos señales también dejan Chrome abierto y añaden el aviso."""
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls[-1] == "keep_open"
    assert str(RiskDetectedError(signal)) in caught.value.message
    assert "data/run-block" in caught.value.message
    assert "vuelve a ejecutar la celda" in caught.value.message


def test_error_tecnico_sale_con_texto_generico_sin_causa(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 5 y CB-05: un error técnico no copia su mensaje."""
    service_calls["service"] = FakeService(
        error=RuntimeError(f"fallo con {SECRET_IN_ERROR} y {FAKE_KEY}")
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    message = caught.value.message
    assert message == (
        "No se pudo listar las ofertas por un error técnico. "
        "Revisa la configuración local y vuelve a intentarlo."
    )
    assert SECRET_IN_ERROR not in message
    assert FAKE_KEY not in message
    assert FakeChromeSession.instances[0].calls[-1] == "close"


def test_error_de_dominio_conocido_conserva_su_mensaje(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Un `DomainError` ya lleva mensaje propio: se muestra tal cual."""
    error = DomainError(
        kind=Kind.CONFLICT,
        code="offer.state",
        message="El estado de la oferta no se pudo guardar.",
        entity="offer",
        field="state",
    )
    service_calls["service"] = FakeService(error=error)

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message == "El estado de la oferta no se pudo guardar."


def test_devuelve_shortlist_y_cierra_sesion(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Camino feliz: el caso de uso recibe la página y la sesión se cierra al final."""
    shortlist = Shortlist(offers=(_scored("4500000001"),))
    service_calls["service"] = FakeService(result=shortlist)

    result = list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert [item.id for item in result.items] == ["4500000001"]
    assert result.message is None
    assert FakeChromeSession.instances[0].calls == [
        "connect",
        "new_page",
        "close",
    ]
    kwargs = service_calls["kwargs"]
    assert kwargs["page"] is PAGE
    assert kwargs["ai"].base_url == FAKE_BASE_URL
    assert kwargs["ai"].api_key == FAKE_KEY
    assert kwargs["data_dir"] == _paths(tmp_path)["data_dir"]
    assert kwargs["profile_path"] == _paths(tmp_path)["profile_path"]
    assert kwargs["criteria_path"] == _paths(tmp_path)["criteria_path"]
    assert len(service_calls["service"].commands) == 1


def test_ajustes_con_error_conocido_salen_con_su_mensaje(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un `AiSettingsError` es conocido: sale con su mensaje y sin abrir Chrome."""

    def fail_from_env(_environ: Any) -> None:
        raise AiSettingsError("Falta la variable OPENCODE_API_KEY.")

    monkeypatch.setattr(
        list_module.AiSettings, "from_env_optional", staticmethod(fail_from_env)
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ={}, **_paths(tmp_path))

    assert caught.value.message == "Falta la variable OPENCODE_API_KEY."
    assert FakeChromeSession.instances == []


def test_chrome_no_arranca_dentro_del_loop_de_asyncio(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """En Jupyter hay un loop activo: Chrome debe trabajar en otro hilo sin él."""

    async def from_notebook() -> Shortlist:
        return list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    asyncio.run(from_notebook())

    session = FakeChromeSession.instances[0]
    assert session.thread_id != threading.get_ident()
    assert session.loop_running is False
    assert session.calls == ["connect", "new_page", "close"]


def test_first_login_abre_chrome_con_el_perfil_dedicado() -> None:
    """El primer login abre Chrome y espera, sin caso de uso ni conexión CDP."""
    message = first_login()

    assert FakeChromeSession.instances[0].calls == ["first_login"]
    assert "ya puedes listar ofertas" in message


def test_first_login_con_chrome_abierto_pide_cerrarlo(fake_chrome: FakeChrome) -> None:
    """Con el Chrome dedicado abierto no se lanza otro: se pide cerrarlo."""
    fake_chrome.open = True

    with pytest.raises(DailyShortlistError) as caught:
        first_login()

    assert "sigue abierta" in caught.value.message
    assert FakeChromeSession.instances == []


def test_first_login_muestra_el_mensaje_conocido() -> None:
    """Un `BrowserSessionError` del primer login sale con su mensaje."""
    message = "No se pudo arrancar el navegador."
    FakeChromeSession.fail_on = "first_login"
    FakeChromeSession.error = BrowserSessionError(message=message)

    with pytest.raises(DailyShortlistError) as caught:
        first_login()

    assert caught.value.message == message


def test_first_login_no_muestra_detalles_tecnicos() -> None:
    """Un error técnico con un secreto sale con el texto genérico fijo."""
    FakeChromeSession.fail_on = "first_login"
    FakeChromeSession.error = RuntimeError(SECRET_IN_ERROR)

    with pytest.raises(DailyShortlistError) as caught:
        first_login()

    assert caught.value.message == list_module._GENERIC_MESSAGE
    assert SECRET_IN_ERROR not in caught.value.message


# --- Chrome dedicado, valores por defecto y vista ----------------------------


def test_abre_chrome_dedicado_antes_de_conectar(
    tmp_path: Path,
    fake_chrome: FakeChrome,
    service_calls: dict[str, Any],
) -> None:
    """El listado abre o reutiliza el Chrome dedicado una vez, antes de conectar."""
    list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert fake_chrome.ensure_calls == 1
    assert FakeChromeSession.instances[0].calls[0] == "connect"


def test_ajustes_invalidos_no_abren_chrome_dedicado(
    tmp_path: Path,
    fake_chrome: FakeChrome,
) -> None:
    """Si la configuración falla, no se abre Chrome."""
    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(
            environ={"OPENCODE_BASE_URL": FAKE_BASE_URL}, **_paths(tmp_path)
        )

    assert fake_chrome.ensure_calls == 0


def test_chrome_que_no_arranca_sale_con_su_mensaje(
    tmp_path: Path,
    fake_chrome: FakeChrome,
    service_calls: dict[str, Any],
) -> None:
    """`OpenChromeError` es conocido: su mensaje llega tal cual y no se conecta."""
    fake_chrome.ensure_error = OpenChromeError("Chrome terminó antes de estar listo.")

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message == "Chrome terminó antes de estar listo."
    assert FakeChromeSession.instances == []
    assert service_calls["kwargs"] is None


def test_sin_argumentos_usa_la_raiz_y_el_env_del_proyecto(
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
) -> None:
    """Sin argumentos: rutas de `PROJECT_ROOT` y configuración de `project_environ`."""
    roots: list[Path] = []

    def fake_project_environ(root: Path) -> dict[str, str]:
        roots.append(root)
        return {}

    monkeypatch.setattr(list_module, "project_environ", fake_project_environ)

    list_daily_shortlist()

    root = list_module.PROJECT_ROOT
    assert roots == [root]
    kwargs = service_calls["kwargs"]
    assert kwargs["profile_path"] == root / "profile.md"
    assert kwargs["criteria_path"] == root / "criteria.yaml"
    assert kwargs["data_dir"] == root / "data"
    assert kwargs["ai"] is None


def test_la_vista_lleva_el_resumen_de_la_pasada(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    summary = PassSummary(
        searches=2, offers_opened=7, offers_scored=6, reopened=1, fit_threshold=70
    )
    service_calls["service"] = FakeService(
        result=Shortlist(offers=(_scored("4500000001"),), summary=summary)
    )

    view = list_daily_shortlist(environ={}, **_paths(tmp_path))

    assert view.summary == (
        "Pasada: 2 búsquedas, 7 fichas abiertas, 6 ofertas nuevas, "
        "1 pendiente reabierta; 1 en shortlist (umbral 70)."
    )


# --- check_local_files -------------------------------------------------------


def test_check_local_files_con_los_dos_ficheros(tmp_path: Path) -> None:
    (tmp_path / "profile.md").write_text("perfil", encoding="utf-8")
    (tmp_path / "criteria.yaml").write_text("criterios", encoding="utf-8")

    list_module.check_local_files(tmp_path)


def test_check_local_files_nombra_los_que_faltan(tmp_path: Path) -> None:
    (tmp_path / "criteria.yaml").write_text("criterios", encoding="utf-8")

    with pytest.raises(DailyShortlistError) as caught:
        list_module.check_local_files(tmp_path)

    message = caught.value.message
    assert message.startswith("Falta en la raíz del proyecto: profile.md.")
    assert "profile.example.md como profile.md" in message
    assert "criteria" not in message


def test_check_local_files_sin_ninguno(tmp_path: Path) -> None:
    with pytest.raises(DailyShortlistError) as caught:
        list_module.check_local_files(tmp_path)

    assert "profile.md, criteria.yaml" in caught.value.message
    assert "ajústalos" in caught.value.message
