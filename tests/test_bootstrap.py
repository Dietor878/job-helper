"""Pruebas de la raíz de composición `job_helper.bootstrap` (issue #20, TASK-22).

Escenario 5: con una página doble y rutas ficticias, `build_daily_shortlist_service`
devuelve un caso de uso invocable sin abrir red ni navegador. El estado va a
`data_dir / "offer-state.sqlite"`, y la raíz no lee `.env` ni el entorno.

Todo es ficticio: la página no se usa, la red se corta con un socket que falla
y los directorios son `tmp_path`.
"""

from __future__ import annotations

import ast
import socket
from pathlib import Path
from typing import Any

import pytest

import job_helper.bootstrap as bootstrap_package
from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.bootstrap import daily_shortlist as bootstrap_module
from job_helper.infrastructure.storage.profile import ProfileLoadError

REPO_ROOT = Path(__file__).resolve().parents[1]


class FakePage:
    """Página doble: cualquier uso (navegar, leer, evaluar) falla la prueba."""

    def __init__(self) -> None:
        self.used: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.used.append(name)
        raise AssertionError(f"La raíz no debe usar la página: {name}")


class _NoNetworkSocket:
    def __init__(self, *_: Any, **__: Any) -> None:
        raise AssertionError("La raíz no debe abrir sockets")


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "socket", _NoNetworkSocket)
    monkeypatch.setattr(socket, "create_connection", _NoNetworkSocket)


def _build(tmp_path: Path, page: Any) -> Any:
    return build_daily_shortlist_service(
        page=page,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
    )


def test_builds_use_case_without_network(tmp_path: Path, no_network: None) -> None:
    page = FakePage()

    service = _build(tmp_path, page)

    assert callable(service)
    assert page.used == []


def test_state_file_is_under_data_dir(tmp_path: Path, no_network: None) -> None:
    data_dir = tmp_path / "data"

    _build(tmp_path, FakePage())

    assert (data_dir / "offer-state.sqlite").is_file()
    assert not (data_dir / "runs.jsonl").exists()
    assert not (data_dir / "run-block").exists()


def test_does_not_need_env_file_or_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_network: None,
) -> None:
    """Sin `.env` y sin variables de entorno, la raíz compone el caso de uso."""
    monkeypatch.chdir(tmp_path)
    for name in ("OPENCODE_API_KEY", "OPENCODE_BASE_URL", "OPENCODE_CHAT_MODEL"):
        monkeypatch.delenv(name, raising=False)

    service = _build(tmp_path, FakePage())

    assert callable(service)
    assert not (tmp_path / ".env").exists()


def test_module_has_no_environment_or_dotenv_access() -> None:
    """La raíz no importa ni lee el entorno ni `.env` (RF-13).

    Se mira el código, no los docstrings: nombres, atributos, imports y literales.
    """
    tree = ast.parse(Path(bootstrap_module.__file__).read_text(encoding="utf-8"))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    words: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            words += [alias.name for alias in node.names]
            words += [node.module or ""]
        elif isinstance(node, ast.Name):
            words.append(node.id)
        elif isinstance(node, ast.Attribute):
            words.append(node.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in docstrings:
                words.append(node.value)

    joined = " ".join(words)
    for token in ("environ", "getenv", "dotenv", ".env"):
        assert token not in joined


def test_service_is_invocable_and_stops_before_the_page(
    tmp_path: Path,
    no_network: None,
) -> None:
    """Invocar con un perfil ausente falla antes de tocar la página o el freno."""
    data_dir = tmp_path / "data"
    (tmp_path / "criteria.yaml").write_text(
        (REPO_ROOT / "criteria.example.yaml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    page = FakePage()
    service = _build(tmp_path, page)

    with pytest.raises(ProfileLoadError) as info:
        service(BuildDailyShortlistCommand())

    assert str(tmp_path / "profile.md") in str(info.value)
    assert page.used == []
    assert not (data_dir / "runs.jsonl").exists()
    assert not (data_dir / "run-block").exists()


def test_use_case_receives_no_memory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_network: None,
) -> None:
    """El caso de uso recibe perfil, criterios, ofertas, estado, archivo y freno."""
    captured: dict[str, Any] = {}
    original = bootstrap_module.build_daily_shortlist

    def spy(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(bootstrap_module, "build_daily_shortlist", spy)

    _build(tmp_path, FakePage())

    assert set(captured) == {
        "profile",
        "criteria",
        "offers",
        "states",
        "archive",
        "today",
        "new_brake",
    }


def test_bootstrap_no_exporta_el_borrado_de_la_memoria() -> None:
    """Sin memoria semántica no hay borrado de ofertas antiguas que componer."""
    assert "build_purge_old_offers_service" not in bootstrap_package.__all__
    assert not hasattr(bootstrap_package, "build_purge_old_offers_service")
