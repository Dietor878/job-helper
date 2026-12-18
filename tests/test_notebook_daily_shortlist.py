"""Pruebas del notebook `notebooks/daily_shortlist.ipynb`.

El notebook se prueba de dos formas: su JSON y sus imports se leen como texto y
con `ast`, y sus celdas de código se ejecutan con un `job_helper.bootstrap`
falso. Así no se abre Chrome, ni Qdrant, ni LinkedIn, ni el modelo local, y la
salida se compara con lo que el notebook imprime.

Celdas de código, en orden: comprobar ficheros, primer login, listar, ver el
resultado, marcar decisión y generar carta y CV.
"""

from __future__ import annotations

import ast
import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest

import job_helper
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.shortlist_view import ShortlistItem, ShortlistView

REPO_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = REPO_ROOT / "notebooks" / "daily_shortlist.ipynb"
GENERIC_LIST_MESSAGE = (
    "No se pudo listar las ofertas por un error técnico. "
    "Revisa la configuración local y vuelve a intentarlo."
)
SECRET = "secreto-ficticio-en-error-tecnico"

CHECK, LOGIN, LIST, RESULT, DECIDE, DOCUMENTS = range(6)


def _load_notebook() -> dict[str, Any]:
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))


def _code_cells() -> list[dict[str, Any]]:
    return [cell for cell in _load_notebook()["cells"] if cell["cell_type"] == "code"]


def _source(cell: dict[str, Any]) -> str:
    return "".join(cell["source"])


def _item(position: int) -> ShortlistItem:
    return ShortlistItem(
        id=f"450000000{position}",
        title=f"Oferta {position}",
        company=f"Empresa {position}",
        location="Madrid" if position % 2 else None,
        url=f"https://www.linkedin.test/jobs/{position}",
        total=90 - position,
        notes="stack 80 · seniority 70",
        signals=("página verificada", "antigüedad de la empresa"),
    )


def _view(count: int) -> ShortlistView:
    items = tuple(_item(position) for position in range(1, count + 1))
    return ShortlistView(
        items=items,
        summary=f"Pasada: {count} en shortlist.",
        message=None if items else "No hay ofertas que superen el umbral de encaje.",
    )


class FakeBootstrap:
    """Doble de `job_helper.bootstrap`: registra llamadas y lanza errores."""

    def __init__(self) -> None:
        self.check_error: BaseException | None = None
        self.login_calls = 0
        self.login_error: BaseException | None = None
        self.list_calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        self.list_result = _view(0)
        self.list_error: BaseException | None = None
        self.marks: list[tuple[str, str]] = []
        self.mark_error: BaseException | None = None
        self.documents: list[tuple[str, str]] = []
        self.document_error: BaseException | None = None

    def check_local_files(self) -> None:
        if self.check_error is not None:
            raise self.check_error

    def first_login(self) -> str:
        self.login_calls += 1
        if self.login_error is not None:
            raise self.login_error
        return "Chrome cerrado. Si iniciaste sesión en LinkedIn, ya puedes listar."

    def list_daily_shortlist(self, *args: Any, **kwargs: Any) -> ShortlistView:
        self.list_calls.append((args, kwargs))
        if self.list_error is not None:
            raise self.list_error
        return self.list_result

    def mark_offer(self, offer_id: str, decision: str) -> str:
        self.marks.append((offer_id, decision))
        if self.mark_error is not None:
            raise self.mark_error
        return decision

    def generate_cover_letter(self, offer_id: str) -> Path:
        return self._document("carta", offer_id)

    def generate_personalized_cv(self, offer_id: str) -> Path:
        return self._document("cv", offer_id)

    def _document(self, kind: str, offer_id: str) -> Path:
        self.documents.append((kind, offer_id))
        if self.document_error is not None:
            raise self.document_error
        return Path("data") / "applications" / offer_id / f"{kind}.md"

    def as_module(self) -> types.ModuleType:
        module = types.ModuleType("job_helper.bootstrap")
        for name in (
            "check_local_files",
            "first_login",
            "list_daily_shortlist",
            "mark_offer",
            "generate_cover_letter",
            "generate_personalized_cv",
        ):
            setattr(module, name, getattr(self, name))
        module.DailyShortlistError = DailyShortlistError  # type: ignore[attr-defined]
        return module


@pytest.fixture
def fake_bootstrap(monkeypatch: pytest.MonkeyPatch) -> FakeBootstrap:
    fake = FakeBootstrap()
    module = fake.as_module()
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", module)
    monkeypatch.setattr(job_helper, "bootstrap", module, raising=False)
    return fake


def _run(
    *indexes: int,
    capsys: pytest.CaptureFixture[str],
    namespace: dict[str, Any] | None = None,
    replace: dict[str, str] | None = None,
) -> tuple[dict[str, Any], str]:
    """Ejecuta las celdas de código indicadas, en orden, en un solo espacio.

    `replace` cambia texto del código antes de ejecutarlo, como haría la persona
    al editar la celda (por ejemplo, rellenar `decisions`).
    """
    cells = _code_cells()
    if namespace is None:
        namespace = {"__name__": "__notebook_daily_shortlist__"}
    pending = dict(replace or {})
    capsys.readouterr()
    for index in indexes:
        source = _source(cells[index])
        for old, new in (replace or {}).items():
            if old in source:
                source = source.replace(old, new)
                pending.pop(old, None)
        exec(compile(source, f"celda-{index}", "exec"), namespace)
    assert not pending, f"texto no encontrado en las celdas: {list(pending)}"
    return namespace, capsys.readouterr().out


# --- Paso 1 · ficheros -------------------------------------------------------


def test_celda_1_confirma_los_ficheros(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(CHECK, capsys=capsys)

    assert out.strip() == "profile.md y criteria.yaml listos"


def test_celda_1_nombra_el_fichero_que_falta(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    message = "Falta en la raíz del proyecto: profile.md."
    fake_bootstrap.check_error = DailyShortlistError(message)

    _, out = _run(CHECK, capsys=capsys)

    assert out.strip() == message
    assert "Traceback" not in out


# --- Paso 2 · primer login ---------------------------------------------------


def test_primer_login_imprime_el_aviso(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(LOGIN, capsys=capsys)

    assert fake_bootstrap.login_calls == 1
    assert "ya puedes listar" in out


def test_primer_login_muestra_mensajes_sin_traza(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.login_error = DailyShortlistError("Cierra la ventana de Chrome.")
    _, out = _run(LOGIN, capsys=capsys)
    assert out.strip() == "Cierra la ventana de Chrome."

    fake_bootstrap.login_error = RuntimeError(f"fallo con {SECRET}")
    _, out = _run(LOGIN, capsys=capsys)
    assert SECRET not in out
    assert "Traceback" not in out
    assert "No se pudo abrir el navegador para iniciar sesión." in out


def test_listar_no_llama_al_primer_login(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _run(CHECK, LIST, RESULT, capsys=capsys)

    assert fake_bootstrap.login_calls == 0


# --- Paso 3 · listar ---------------------------------------------------------


def test_listar_llama_una_vez_sin_argumentos(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.list_result = _view(3)

    _, out = _run(LIST, capsys=capsys)

    assert fake_bootstrap.list_calls == [((), {})]
    assert "Listado terminado (3 en shortlist)." in out
    assert "Pasada: 3 en shortlist." in out


def test_listar_sin_ofertas_imprime_el_mensaje(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(LIST, capsys=capsys)

    assert "Listado terminado (0 en shortlist)." in out
    assert "No hay ofertas que superen el umbral de encaje." in out


def test_listar_error_conocido_sin_traza(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.list_error = DailyShortlistError("No hay sesión de LinkedIn.")

    namespace, out = _run(LIST, RESULT, capsys=capsys)

    assert out.strip() == "No hay sesión de LinkedIn."
    assert namespace["shortlist_view"] is None


def test_listar_error_tecnico_no_muestra_detalles(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.list_error = RuntimeError(f"fallo con {SECRET} en la clave")

    _, out = _run(LIST, RESULT, capsys=capsys)

    assert out.strip() == GENERIC_LIST_MESSAGE
    assert SECRET not in out
    assert "RuntimeError" not in out


# --- Paso 4 · resultado ------------------------------------------------------


def test_resultado_muestra_cada_oferta(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.list_result = _view(5)
    namespace, _ = _run(LIST, capsys=capsys)

    _, out = _run(RESULT, capsys=capsys, namespace=namespace)

    assert out.startswith("Pasada: 5 en shortlist.")
    for position in range(1, 6):
        assert f"{position}. Oferta {position} — Empresa {position}" in out
        assert f"Id: 450000000{position}" in out
    assert out.count("Total:") == 5
    assert out.count("Subnotas: stack 80 · seniority 70") == 5
    assert out.count("Ubicación: Madrid") == 3
    assert "URL: https://www.linkedin.test/jobs/1" in out
    assert "Señales: página verificada, antigüedad de la empresa" in out
    assert out.index("Oferta 1 ") < out.index("Oferta 5 ")


def test_resultado_vacio_imprime_resumen_y_mensaje(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    namespace, _ = _run(LIST, capsys=capsys)

    _, out = _run(RESULT, capsys=capsys, namespace=namespace)

    assert out.splitlines() == [
        "Pasada: 0 en shortlist.",
        "No hay ofertas que superen el umbral de encaje.",
    ]


# --- Paso 5 · decisiones -----------------------------------------------------


def test_decisiones_vacias_no_marcan_nada(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    """El notebook se guarda con `decisions` vacío: ejecutarlo no escribe."""
    fake_bootstrap.list_result = _view(2)

    _, out = _run(LIST, DECIDE, capsys=capsys)

    assert fake_bootstrap.marks == []
    assert "Ninguna decisión" in out
    assert "1. 4500000001  Oferta 1" in out


def test_decisiones_marcan_solo_las_ofertas_de_la_shortlist(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.list_result = _view(2)

    _, out = _run(
        LIST,
        DECIDE,
        capsys=capsys,
        replace={
            "decisions = {": (
                'decisions = {"4500000002": "pendiente", '
                '"4500000001": "rechazado", "9999999999": "aplicado",'
            )
        },
    )

    assert fake_bootstrap.marks == [
        ("4500000001", "rechazado"),
        ("4500000002", "pendiente"),
    ]
    assert "Marcada rechazado: Oferta 1 (4500000001)" in out
    assert "Marcada pendiente: Oferta 2 (4500000002)" in out


def test_decision_no_valida_muestra_el_mensaje(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.list_result = _view(1)
    fake_bootstrap.mark_error = DailyShortlistError(
        "La decisión debe ser rechazado, aplicado o pendiente."
    )

    _, out = _run(
        LIST,
        DECIDE,
        capsys=capsys,
        replace={"decisions = {": 'decisions = {"4500000001": "quizá",'},
    )

    assert "La decisión debe ser rechazado, aplicado o pendiente." in out
    assert "Marcada" not in out


def test_decisiones_sin_shortlist(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(LIST, DECIDE, capsys=capsys)

    assert "no hay nada que marcar" in out
    assert fake_bootstrap.marks == []


# --- Paso 6 · carta y CV -----------------------------------------------------


def test_documentos_desactivados_por_defecto(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(DOCUMENTS, capsys=capsys)

    assert fake_bootstrap.documents == []
    assert "generate_documents = True" in out


def test_documentos_sin_offer_id_lo_piden(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(
        DOCUMENTS,
        capsys=capsys,
        replace={"generate_documents = False": "generate_documents = True"},
    )

    assert fake_bootstrap.documents == []
    assert "Define offer_id" in out


def test_documentos_generan_carta_y_cv(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = _run(
        DOCUMENTS,
        capsys=capsys,
        replace={
            "generate_documents = False": "generate_documents = True",
            'offer_id = ""': 'offer_id = " 4500000001 "',
        },
    )

    assert fake_bootstrap.documents == [
        ("carta", "4500000001"),
        ("cv", "4500000001"),
    ]
    assert "Carta: " in out
    assert "CV: " in out


def test_documentos_muestran_el_error_de_cada_uno(
    fake_bootstrap: FakeBootstrap, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_bootstrap.document_error = DailyShortlistError(
        "No se pudo conectar con el modelo local en LOCAL_LLM_BASE_URL."
    )

    _, out = _run(
        DOCUMENTS,
        capsys=capsys,
        replace={
            "generate_documents = False": "generate_documents = True",
            'offer_id = ""': 'offer_id = "4500000001"',
        },
    )

    assert out.count("No se pudo conectar con el modelo local") == 2
    assert "Traceback" not in out


# --- Estructura --------------------------------------------------------------


def test_notebook_tiene_las_celdas_previstas() -> None:
    """Seis pasos con su celda de código, más la solución de problemas."""
    cells = _load_notebook()["cells"]

    assert [cell["cell_type"] for cell in cells] == [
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
        "markdown",
    ]
    code = _code_cells()
    assert "bootstrap.check_local_files()" in _source(code[CHECK])
    assert _source(code[LOGIN]).count("bootstrap.first_login()") == 1
    assert _source(code[LIST]).count("bootstrap.list_daily_shortlist()") == 1
    assert "bootstrap.mark_offer(" in _source(code[DECIDE])
    assert "bootstrap.generate_cover_letter(" in _source(code[DOCUMENTS])
    assert "bootstrap.generate_personalized_cv(" in _source(code[DOCUMENTS])


def test_notebook_no_exporta_ni_abre_ofertas() -> None:
    """Sin el paso de exportar y abrir: ni la celda ni el texto lo mencionan."""
    text = NOTEBOOK.read_text(encoding="utf-8")

    for forbidden in ("export_daily_shortlist", "open_offer", "Exportar", "Paso 7"):
        assert forbidden not in text


def test_notebook_solo_importa_bootstrap_y_no_tiene_salidas() -> None:
    """Imports acotados a `from job_helper import bootstrap` y sin salidas."""
    for cell in _code_cells():
        for node in ast.walk(ast.parse(_source(cell))):
            if isinstance(node, ast.Import):
                raise AssertionError(f"import no previsto: {ast.unparse(node)}")
            if isinstance(node, ast.ImportFrom):
                assert node.module == "job_helper", node.module
                assert [alias.name for alias in node.names] == ["bootstrap"]
        assert cell["outputs"] == [], "la celda tiene salidas guardadas"
        assert cell["execution_count"] is None, "la celda tiene número de ejecución"


def test_notebook_no_importa_capas_internas() -> None:
    """Ninguna celda de código importa dominio, aplicación ni infraestructura."""
    code = "\n".join(_source(cell) for cell in _code_cells())

    for forbidden in (
        "job_helper.domain",
        "job_helper.application",
        "job_helper.infrastructure",
    ):
        assert forbidden not in code


def test_notebook_documenta_los_pasos_y_los_errores() -> None:
    markdown = "".join(
        _source(cell)
        for cell in _load_notebook()["cells"]
        if cell["cell_type"] == "markdown"
    ).lower()

    for expected in (
        ".job-helper/chrome-profile/",
        "cierra chrome",
        "no cierres chrome",
        "rechazado",
        "aplicado",
        "pendiente",
        "visto",
        "llama.cpp",
        "local_llm_",
        "cover-letter.example.md",
        "cv.example.md",
        "data/applications/",
        "data/offer-snapshots/",
        "desired_seniority",
        "data/run-block",
        "no candidata",
    ):
        assert expected in markdown, expected
