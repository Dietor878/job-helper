"""Pruebas del notebook `notebooks/daily_shortlist.ipynb` (issue #28, TASK-05).

El notebook se prueba de dos formas: su JSON y sus imports se leen como texto y
con `ast`, y sus celdas de código se ejecutan con un `job_helper.bootstrap`
falso. Así no se abre Chrome ni LinkedIn, y la salida se compara
con lo que el notebook imprime.
"""

from __future__ import annotations

import ast
import importlib
import json
import sys
import types
from datetime import date
from pathlib import Path
from typing import Any

import pytest

import job_helper
from job_helper.application.browser_session import BrowserSessionError
from job_helper.domain.application_tracking import TrackedApplication
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.shortlist import SavedShortlist, ScoredOffer, Shortlist

REPO_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = REPO_ROOT / "notebooks" / "daily_shortlist.ipynb"
GENERIC_MESSAGE = (
    "No se pudo listar las ofertas por un error técnico. "
    "Revisa la configuración local y vuelve a intentarlo."
)
SECRET = "secreto-ficticio-28-en-error-tecnico"
SUBSCORE_LABELS = (
    "Encaje del stack",
    "Nivel de seniority",
    "Modalidad y ubicación",
    "Salario",
    "Confianza de la empresa",
    "Tamaño de empresa",
)

real_bootstrap = importlib.import_module("job_helper.bootstrap.list_daily_shortlist")


def _load_notebook() -> dict[str, Any]:
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))


def _code_cells() -> list[dict[str, Any]]:
    return [cell for cell in _load_notebook()["cells"] if cell["cell_type"] == "code"]


def _source(cell: dict[str, Any]) -> str:
    return "".join(cell["source"])


def _offer(position: int, total: int) -> ScoredOffer:
    fit = FitScore(
        stack_fit=80,
        seniority=70,
        modality_and_location=60,
        salary=50,
        company_trust=40,
        company_size=30,
        total=total,
    )
    return ScoredOffer(
        linkedin_id=f"id-{position}",
        title=f"Oferta {position}",
        company=f"Empresa {position}",
        modality=Modality.REMOTE,
        url=f"https://www.linkedin.test/jobs/{position}",
        location="Madrid" if position % 2 else None,
        company_trust_signals=("verified_page", "company_age"),
        company_size=(10, 50),
        fit=fit,
    )


class FakeBootstrap:
    """Doble de `job_helper.bootstrap`: registra llamadas y lanza errores."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.result: Shortlist = Shortlist(offers=())
        self.error: BaseException | None = None
        self.first_login_calls: list[object] = []
        self.first_login_error: BaseException | None = None
        self.saved: tuple[SavedShortlist, ...] = ()
        self.applications: tuple[TrackedApplication, ...] = ()
        self.track_calls: list[dict[str, Any]] = []
        self.tracking_error: BaseException | None = None

    def list_saved_daily_shortlists(self, **kwargs: Any) -> tuple[SavedShortlist, ...]:
        if self.tracking_error is not None:
            raise self.tracking_error
        return self.saved

    def track_offer_state(self, **kwargs: Any) -> str:
        self.track_calls.append(kwargs)
        if self.tracking_error is not None:
            raise self.tracking_error
        return "4496177439"

    def list_tracked_applications(
        self, **kwargs: Any
    ) -> tuple[TrackedApplication, ...]:
        if self.tracking_error is not None:
            raise self.tracking_error
        return self.applications

    def list_daily_shortlist(self, **kwargs: Any) -> Shortlist:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.result

    def first_login(self) -> None:
        self.first_login_calls.append(object())
        if self.first_login_error is not None:
            raise self.first_login_error

    def as_module(self) -> types.ModuleType:
        module = types.ModuleType("job_helper.bootstrap")
        module.list_daily_shortlist = self.list_daily_shortlist  # type: ignore[attr-defined]
        module.first_login = self.first_login  # type: ignore[attr-defined]
        module.list_saved_daily_shortlists = self.list_saved_daily_shortlists  # type: ignore[attr-defined]
        module.track_offer_state = self.track_offer_state  # type: ignore[attr-defined]
        module.list_tracked_applications = self.list_tracked_applications  # type: ignore[attr-defined]
        module.DailyShortlistError = real_bootstrap.DailyShortlistError  # type: ignore[attr-defined]
        return module


@pytest.fixture
def fake_bootstrap(monkeypatch: pytest.MonkeyPatch) -> FakeBootstrap:
    fake = FakeBootstrap()
    module = fake.as_module()
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", module)
    monkeypatch.setattr(job_helper, "bootstrap", module, raising=False)
    return fake


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Raíz ficticia con `pyproject.toml`, `profile.md` y `criteria.yaml`."""
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "profile.md").write_text("perfil ficticio\n", encoding="utf-8")
    (tmp_path / "criteria.yaml").write_text("criterios: ficticios\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _run_cells(
    *indexes: int,
    capsys: pytest.CaptureFixture[str],
    namespace: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    """Ejecuta las celdas de código indicadas, en orden, en un solo espacio."""
    cells = _code_cells()
    if namespace is None:
        namespace = {"__name__": "__notebook_daily_shortlist__"}
    capsys.readouterr()
    for index in indexes:
        exec(compile(_source(cells[index]), f"celda-{index}", "exec"), namespace)
    return namespace, capsys.readouterr().out


def _validate_and_run(
    *,
    capsys: pytest.CaptureFixture[str],
) -> tuple[dict[str, Any], str]:
    """Ejecuta preparación, shortlist y resultados; quita la línea de validación."""
    namespace, out = _run_cells(0, 2, 3, capsys=capsys)
    return namespace, out.replace("Ficheros locales listos.\n", "")


def test_muestra_hasta_cinco_ofertas_con_subpuntuaciones(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Escenario 1: hasta cinco ofertas, con subpuntuaciones, total y señales."""
    fake_bootstrap.result = Shortlist(
        offers=tuple(_offer(position, 90 - position) for position in range(1, 6)),
    )

    _, out = _validate_and_run(capsys=capsys)

    assert len(fake_bootstrap.calls) == 1
    for position in range(1, 6):
        assert f"{position}. Oferta {position} — Empresa {position}" in out
    assert out.count("Total:") == 5
    for label in SUBSCORE_LABELS:
        assert out.count(f"{label}:") == 5
    assert "Señales de confianza: verified_page, company_age" in out
    assert "URL: https://www.linkedin.test/jobs/1" in out
    assert out.index("Oferta 1 ") < out.index("Oferta 5 ")
    assert "Traceback" not in out


def test_sesion_cerrada_muestra_mensaje_sin_traza(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Escenario 2 y CB-03: el mensaje de `BrowserSessionError` llega sin traza."""
    message = str(
        BrowserSessionError(
            message="No hay sesión de LinkedIn iniciada.",
            hint="Inicia sesión en la ventana de Chrome y vuelve a ejecutar.",
        )
    )
    fake_bootstrap.error = real_bootstrap.DailyShortlistError(message)

    _, out = _validate_and_run(capsys=capsys)

    assert out.strip() == message
    assert "Traceback" not in out
    assert "BrowserSessionError" not in out


def test_validacion_nombra_fichero_ausente(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Escenario 4: si falta `profile.md`, lo nombra y no ejecuta la shortlist."""
    (project / "profile.md").unlink()

    namespace, out = _validate_and_run(capsys=capsys)

    assert "profile.md" in out
    assert "criteria.yaml" not in out
    assert namespace["READY"] is False
    assert fake_bootstrap.calls == []


def test_validacion_sin_pyproject_no_ejecuta_la_shortlist(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CB-01: sin `pyproject.toml`, se avisa y no se ejecuta la shortlist."""
    (project / "pyproject.toml").unlink()

    namespace, out = _validate_and_run(capsys=capsys)

    assert "pyproject.toml" in out
    assert namespace["READY"] is False
    assert fake_bootstrap.calls == []


def test_error_tecnico_no_muestra_detalles(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Escenario 5 y CB-05: un error técnico con secreto sale con texto genérico."""
    fake_bootstrap.error = RuntimeError(f"fallo con {SECRET} en la clave")

    _, out = _validate_and_run(capsys=capsys)

    assert out.strip() == GENERIC_MESSAGE
    assert SECRET not in out
    assert "Traceback" not in out
    assert "RuntimeError" not in out


def test_shortlist_vacia_avisa_sin_error(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Escenario 6 y CB-06: sin ofertas sobre el umbral se avisa, sin error."""
    fake_bootstrap.result = Shortlist(offers=())

    _, out = _validate_and_run(capsys=capsys)

    assert out.strip() == "No hay ofertas que superen el umbral de encaje."
    assert "Traceback" not in out
    assert "error" not in out.lower()


def test_llamada_unica_con_las_rutas_del_proyecto_y_sin_entorno(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """RF-04: una sola llamada, solo con las rutas de la raíz del proyecto."""
    _validate_and_run(capsys=capsys)

    assert len(fake_bootstrap.calls) == 1
    call = fake_bootstrap.calls[0]
    assert set(call) == {"profile_path", "criteria_path", "data_dir"}
    assert call["profile_path"] == project / "profile.md"
    assert call["criteria_path"] == project / "criteria.yaml"
    assert call["data_dir"] == project / "data"


def test_importar_y_validar_no_llama_a_linkedin(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """RF-08: importar y validar no llaman a LinkedIn."""
    _run_cells(0, capsys=capsys)

    assert fake_bootstrap.calls == []


def test_notebook_solo_importa_bootstrap_y_no_tiene_salidas() -> None:
    """Escenario 7 y RF-02: imports acotados y sin salidas en el notebook."""
    notebook = _load_notebook()
    imported_from_job_helper: set[str] = set()

    for cell in _code_cells():
        for node in ast.walk(ast.parse(_source(cell))):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name == "os", alias.name
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = {alias.name for alias in node.names}
                if module == "job_helper":
                    assert names == {"bootstrap"}, names
                    imported_from_job_helper |= names
                else:
                    assert (module, names) == ("pathlib", {"Path"}), (module, names)

    assert imported_from_job_helper == {"bootstrap"}

    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == [], "la celda tiene salidas guardadas"
            assert cell["execution_count"] is None, "la celda tiene número de ejecución"


def test_notebook_no_importa_capas_internas() -> None:
    """RF-02: ninguna celda de código importa dominio, aplicación ni infraestructura.

    Solo se miran las celdas de código: una celda de texto puede nombrar un
    módulo, por ejemplo el script de `open_chrome` que hay que ejecutar a mano.
    """
    notebook = _load_notebook()
    code = "\n".join(
        "".join(cell["source"])
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
    )

    for forbidden in (
        "job_helper.domain",
        "job_helper.application",
        "job_helper.infrastructure",
    ):
        assert forbidden not in code


def test_notebook_tiene_las_celdas_previstas() -> None:
    """Orden: preparación, login, ejecución, resultados, listas guardadas,
    seguimiento y solución de problemas."""
    cells = _load_notebook()["cells"]

    assert [cell["cell_type"] for cell in cells] == [
        "markdown",
        "markdown",
        "code",
        "markdown",
        "code",
        "markdown",
        "code",
        "markdown",
        "code",
        "markdown",
        "code",
        "markdown",
        "code",
        "code",
        "markdown",
    ]
    assert "list_daily_shortlist(" in _source(cells[6])
    assert "list_saved_daily_shortlists(" in _source(cells[10])
    assert "track_offer_state(" in _source(cells[12])
    assert "list_tracked_applications(" in _source(cells[13])
    assert _source(cells[6]).count("list_daily_shortlist(") == 1
    assert _source(cells[4]).count("bootstrap.first_login()") == 1


def test_notebook_documenta_los_pasos_del_login_y_los_errores() -> None:
    """El texto del notebook explica el login a mano y el campo obligatorio."""
    markdown = "".join(
        _source(cell)
        for cell in _load_notebook()["cells"]
        if cell["cell_type"] == "markdown"
    ).lower()

    for expected in (
        "no termina hasta que cierres chrome",
        "mission control",
        "linkedin.com",
        "cierra chrome por completo",
        "desired_seniority",
        "data/run-block",
    ):
        assert expected in markdown


def test_celda_de_primer_login_se_ejecuta_a_parte(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """El primer login lo inicia la persona al ejecutar su celda, con un clic."""
    namespace, _ = _run_cells(0, 2, 3, capsys=capsys)
    assert fake_bootstrap.first_login_calls == []

    _, out = _run_cells(1, capsys=capsys, namespace=namespace)

    assert len(fake_bootstrap.first_login_calls) == 1
    assert "Inicia sesión en LinkedIn y cierra Chrome para continuar." in out


def test_celda_de_primer_login_muestra_mensajes_sin_traza(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Errores conocidos y técnicos del primer login se muestran sin traza."""
    namespace, _ = _run_cells(0, capsys=capsys)
    message = "No se pudo arrancar el navegador."
    fake_bootstrap.first_login_error = real_bootstrap.DailyShortlistError(message)
    _, out = _run_cells(1, capsys=capsys, namespace=namespace)
    assert message in out

    fake_bootstrap.first_login_error = RuntimeError(f"fallo con {SECRET}")
    _, out = _run_cells(1, capsys=capsys, namespace=namespace)
    assert SECRET not in out
    assert "Traceback" not in out
    assert "No se pudo abrir el navegador para iniciar sesión." in out


# Celdas de código: 0 preparación, 1 login, 2 listado, 3 resultado, 4 listas
# guardadas, 5 marcar una oferta y 6 candidaturas.


def test_listas_guardadas_muestran_dia_nota_y_enlace(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_bootstrap.saved = (
        SavedShortlist(day=date(2026, 12, 9), offers=(_offer(1, 72),)),
    )

    _, out = _run_cells(0, 4, capsys=capsys)

    assert "2026-12-09 · 1 ofertas" in out
    assert "72 · Oferta 1 — Empresa 1" in out
    assert "https://www.linkedin.test/jobs/1" in out


def test_sin_listas_guardadas_lo_dice(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, out = _run_cells(0, 4, capsys=capsys)

    assert "Todavía no hay listas guardadas." in out


def test_marcar_sin_oferta_pide_el_enlace_y_no_escribe(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, out = _run_cells(0, 5, capsys=capsys)

    assert "Escribe en OFERTA" in out
    assert fake_bootstrap.track_calls == []


def test_marcar_una_oferta_llama_al_seguimiento(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cells = _code_cells()
    source = _source(cells[5]).replace(
        'OFERTA = ""', 'OFERTA = "https://www.linkedin.com/jobs/view/4496177439/"'
    )
    namespace, _ = _run_cells(0, capsys=capsys)
    exec(compile(source, "celda-5", "exec"), namespace)
    out = capsys.readouterr().out

    assert "Oferta 4496177439 marcada como «aplicado»." in out
    (call,) = fake_bootstrap.track_calls
    assert call["state"] == "aplicado"
    assert call["data_dir"] == project / "data"


def test_errores_del_seguimiento_muestran_solo_el_mensaje(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_bootstrap.tracking_error = real_bootstrap.DailyShortlistError(
        "Mensaje seguro de prueba."
    )

    _, out = _run_cells(0, 4, 6, capsys=capsys)

    assert out.count("Mensaje seguro de prueba.") == 2
    assert "Traceback" not in out


def test_candidaturas_muestran_estado_titulo_y_enlace(
    project: Path,
    fake_bootstrap: FakeBootstrap,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_bootstrap.applications = (
        TrackedApplication(
            linkedin_id="1",
            state=OfferState.ENTREVISTA,
            marked_at="2026-12-09T10:00:00Z",
            url="https://www.linkedin.com/jobs/view/1",
            title="Junior AI Engineer",
            company="Menhir AI",
        ),
        TrackedApplication(
            linkedin_id="2",
            state=OfferState.INTERESA,
            marked_at="2026-12-08T10:00:00Z",
            url="https://www.linkedin.com/jobs/view/2",
        ),
    )

    _, out = _run_cells(0, 6, capsys=capsys)

    assert "[entrevista] Junior AI Engineer — Menhir AI" in out
    assert "Marcada: 2026-12-09" in out
    assert "[interesa] Oferta 2" in out
