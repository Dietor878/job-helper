"""Pruebas del menú de consola (`job_helper.bootstrap.cli`) y de `python -m job_helper`.

Ningún test abre Chrome, LinkedIn ni la red: `ensure_chrome`, `chrome_is_open`,
`first_login` y `list_daily_shortlist` son dobles. Solo la prueba del acceso
directo real llama a PowerShell, en Windows y dentro de `tmp_path`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import job_helper.__main__ as entry
from job_helper.bootstrap import cli
from job_helper.bootstrap.list_daily_shortlist import DailyShortlistError
from job_helper.bootstrap.shortlist_view import ShortlistView, build_shortlist_view
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.browser.open_chrome import OpenChromeError

_FIT = FitScore(
    stack_fit=68,
    seniority=100,
    modality_and_location=100,
    salary=100,
    company_trust=60,
    company_size=100,
    total=84,
)


def _offer(position: int) -> ScoredOffer:
    return ScoredOffer(
        linkedin_id=str(position),
        title=f"Oferta {position}",
        company=f"Empresa {position}",
        modality=Modality.HYBRID,
        url=f"https://www.linkedin.test/jobs/{position}",
        location="Madrid",
        company_trust_signals=("verified_page",),
        company_size=(51, 200),
        fit=_FIT,
    )


class Recorder:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def __call__(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "profile.md").write_text("perfil ficticio", encoding="utf-8")
    (tmp_path / "criteria.yaml").write_text("criterios: ficticios", encoding="utf-8")
    return tmp_path


@pytest.fixture
def doubles(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Sustituye Chrome, el login y la shortlist por dobles que registran."""
    calls: dict[str, Any] = {
        "ensure_chrome": 0,
        "first_login": 0,
        "list": None,
        "result": Shortlist(offers=()),
        "error": None,
        "chrome_open": False,
    }

    def fake_ensure_chrome() -> int:
        calls["ensure_chrome"] += 1
        if isinstance(calls["error"], OpenChromeError):
            raise calls["error"]
        return 9222

    def fake_list(**kwargs: Any) -> ShortlistView:
        calls["list"] = kwargs
        if isinstance(calls["error"], DailyShortlistError):
            raise calls["error"]
        return build_shortlist_view(calls["result"])

    def fake_first_login() -> None:
        calls["first_login"] += 1

    monkeypatch.setattr(cli, "ensure_chrome", fake_ensure_chrome)
    monkeypatch.setattr(cli, "list_daily_shortlist", fake_list)
    monkeypatch.setattr(cli, "first_login", fake_first_login)
    monkeypatch.setattr(cli, "chrome_is_open", lambda: calls["chrome_open"])
    return calls


# --- format_shortlist --------------------------------------------------------


def test_format_shortlist_vacia() -> None:
    text = cli.format_shortlist(build_shortlist_view(Shortlist(offers=())))

    assert text == (
        "Pasada: 0 en shortlist.\nNo hay ofertas que superen el umbral de encaje."
    )


def test_format_shortlist_muestra_cada_oferta_como_el_notebook() -> None:
    view = build_shortlist_view(Shortlist(offers=(_offer(1), _offer(2))))

    text = cli.format_shortlist(view)

    assert text.startswith("Pasada: 2 en shortlist.")
    assert "1. Oferta 1 — Empresa 1" in text
    assert "2. Oferta 2 — Empresa 2" in text
    assert "   Id: 2" in text
    assert "URL: https://www.linkedin.test/jobs/2" in text
    assert "Total: 84" in text
    assert (
        "Subnotas: stack 68 · seniority 100 · modalidad y ubicación 100 · "
        "salario 100 · confianza 60 · tamaño 100"
    ) in text
    assert "Señales: página verificada" in text


# --- buscar ------------------------------------------------------------------


def test_buscar_sin_ficheros_no_abre_chrome(
    tmp_path: Path, doubles: dict[str, Any]
) -> None:
    out = Recorder()

    code = cli.search(root=tmp_path, environ={}, out=out)

    assert code == 1
    assert "profile.md, criteria.yaml" in out.text
    assert doubles["ensure_chrome"] == 0
    assert doubles["list"] is None


def test_buscar_abre_chrome_lista_y_muestra(
    project: Path, doubles: dict[str, Any]
) -> None:
    doubles["result"] = Shortlist(offers=(_offer(1),))
    environ = {"OTRA": "variable"}
    out = Recorder()

    code = cli.search(root=project, environ=environ, out=out)

    assert code == 0
    assert doubles["ensure_chrome"] == 1
    assert doubles["list"] == {
        "environ": environ,
        "profile_path": project / "profile.md",
        "criteria_path": project / "criteria.yaml",
        "data_dir": project / "data",
    }
    assert "1. Oferta 1 — Empresa 1" in out.text


def test_buscar_si_chrome_no_arranca_muestra_el_error(
    project: Path, doubles: dict[str, Any]
) -> None:
    doubles["error"] = OpenChromeError("No se pudo arrancar Chrome.")
    out = Recorder()

    code = cli.search(root=project, environ={}, out=out)

    assert code == 1
    assert "No se pudo arrancar Chrome." in out.text
    assert doubles["list"] is None


def test_buscar_sin_sesion_indica_la_opcion_del_menu(
    project: Path, doubles: dict[str, Any]
) -> None:
    doubles["error"] = DailyShortlistError(
        "No hay sesión de LinkedIn guardada. "
        "Inicia sesión a mano con el modo «primer login»."
    )
    out = Recorder()

    code = cli.search(root=project, environ={}, out=out)

    assert code == 1
    assert "No hay sesión de LinkedIn guardada." in out.text
    assert "opción 2" in out.text


# --- login -------------------------------------------------------------------


def test_login_con_chrome_abierto_pide_cerrarlo(doubles: dict[str, Any]) -> None:
    doubles["chrome_open"] = True
    out = Recorder()

    code = cli.login(out=out)

    assert code == 1
    assert "Ciérrala por completo" in out.text
    assert doubles["first_login"] == 0


def test_login_abre_chrome_y_espera(doubles: dict[str, Any]) -> None:
    out = Recorder()

    code = cli.login(out=out)

    assert code == 0
    assert doubles["first_login"] == 1
    assert "Sesión guardada." in out.text


# --- acceso directo ----------------------------------------------------------


def test_acceso_directo_solo_en_windows(tmp_path: Path) -> None:
    out = Recorder()
    calls: list[Any] = []

    code = cli.create_shortcut(
        root=tmp_path, out=out, platform="linux", runner=lambda *a, **k: calls.append(a)
    )

    assert code == 1
    assert calls == []
    assert "solo se crea en Windows" in out.text


def test_acceso_directo_pasa_las_rutas_por_entorno(tmp_path: Path) -> None:
    recorded: dict[str, Any] = {}

    def runner(arguments: list[str], **kwargs: Any) -> SimpleNamespace:
        recorded["arguments"] = arguments
        recorded["env"] = kwargs["env"]
        return SimpleNamespace(returncode=0, stdout="C:\\Escritorio\\job-helper.lnk\n")

    out = Recorder()
    code = cli.create_shortcut(root=tmp_path, out=out, platform="win32", runner=runner)

    assert code == 0
    assert recorded["arguments"][0] == "powershell"
    assert str(tmp_path) not in recorded["arguments"][-1]
    assert recorded["env"]["JOB_HELPER_TARGET"] == str(tmp_path / "job-helper.cmd")
    assert recorded["env"]["JOB_HELPER_DIR"] == str(tmp_path)
    assert "JOB_HELPER_LINK" not in recorded["env"]
    assert "C:\\Escritorio\\job-helper.lnk" in out.text


def test_acceso_directo_fallido_lo_dice(tmp_path: Path) -> None:
    out = Recorder()

    code = cli.create_shortcut(
        root=tmp_path,
        out=out,
        platform="win32",
        runner=lambda *a, **k: SimpleNamespace(returncode=1, stdout=""),
    )

    assert code == 1
    assert "No se pudo crear el acceso directo." in out.text


@pytest.mark.skipif(sys.platform != "win32", reason="WScript.Shell solo en Windows")
def test_acceso_directo_real_en_carpeta_temporal(tmp_path: Path) -> None:
    root = tmp_path / "carpeta con espacios y 'comillas'"
    root.mkdir()
    link = tmp_path / "job-helper.lnk"
    out = Recorder()

    code = cli.create_shortcut(root=root, out=out, link_path=link)

    assert code == 0
    assert link.is_file()
    target = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "(New-Object -ComObject WScript.Shell).CreateShortcut($env:L).TargetPath",
        ],
        env={**os.environ, "L": str(link)},
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert target == str(root / "job-helper.cmd")


# --- menú y main -------------------------------------------------------------


def test_menu_ejecuta_la_opcion_y_sale(
    monkeypatch: pytest.MonkeyPatch, doubles: dict[str, Any]
) -> None:
    answers = iter(["9", "2", "4", "5"])
    out = Recorder()
    opened: list[str] = []
    monkeypatch.setattr(cli, "serve_panel", lambda **_: opened.append("panel") or 0)

    code = cli.menu(ask=lambda _prompt: next(answers), out=out)

    assert code == 0
    assert "Opción no válida." in out.text
    assert doubles["first_login"] == 1
    assert opened == ["panel"]


def test_menu_termina_con_fin_de_entrada() -> None:
    def ask(_prompt: str) -> str:
        raise EOFError

    assert cli.menu(ask=ask, out=Recorder()) == 0


def test_main_con_orden_la_ejecuta(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []
    monkeypatch.setattr(cli, "login", lambda: called.append("login") or 0)

    assert cli.main(["login"]) == 0
    assert called == ["login"]


# --- python -m job_helper: ruta larga en Windows -----------------------------


def test_ruta_corta_no_avisa() -> None:
    assert not entry.path_too_long(
        Path("C:/Users/ana/job-helper"),
        platform="win32",
        long_paths_enabled=lambda: False,
    )


def test_ruta_larga_avisa_sin_rutas_largas_activadas() -> None:
    root = Path("C:/" + "x" * 120)

    assert entry.path_too_long(root, platform="win32", long_paths_enabled=lambda: False)
    assert not entry.path_too_long(
        root, platform="win32", long_paths_enabled=lambda: True
    )
    assert not entry.path_too_long(
        root, platform="darwin", long_paths_enabled=lambda: False
    )


def test_main_con_ruta_larga_no_importa_el_menu(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(entry, "path_too_long", lambda _root: True)

    assert entry.main([]) == 1
    assert "ruta demasiado larga" in capsys.readouterr().out
