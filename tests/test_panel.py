"""Pruebas del panel local: datos, trabajos y servidor, con ficheros en `tmp_path`.

No abre Chrome ni el modelo local: la búsqueda y la generación son dobles.
"""

from __future__ import annotations

import http.client
import json
import shutil
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from job_helper.bootstrap import panel_server
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.offer_decisions import mark_offer
from job_helper.bootstrap.panel import PanelJobs, load_panel, read_document
from job_helper.bootstrap.shortlist_view import ShortlistView
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.infrastructure.storage.offer_snapshots import JsonOfferSnapshotStore

REPO = Path(__file__).resolve().parents[1]
GOOD, BAD = "4500000001", "4500000002"


def _offer(linkedin_id: str, **changes: Any) -> JobOffer:
    values: dict[str, Any] = {
        "linkedin_id": linkedin_id,
        "title": "Puesto ficticio",
        "company": "Empresa Ficticia S.L.",
        "modality": Modality.UNKNOWN,
        "url": f"https://www.linkedin.com/jobs/view/{linkedin_id}/",
    }
    return JobOffer(**(values | changes))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copy(REPO / "profile.example.md", tmp_path / "profile.md")
    shutil.copy(REPO / "criteria.example.yaml", tmp_path / "criteria.yaml")
    store = JsonOfferSnapshotStore(tmp_path / "data" / "offer-snapshots")
    store.save(_offer(BAD))
    store.save(_offer(GOOD, modality=Modality.REMOTE, company_size=(51, 200)))
    return tmp_path


def _wait(jobs: PanelJobs) -> dict[str, Any]:
    deadline = time.monotonic() + 5
    while jobs.status()["state"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.01)
    return jobs.status()


# --- datos -------------------------------------------------------------------


def test_load_panel_ordena_por_nota_y_aplica_el_umbral(root: Path) -> None:
    data = load_panel(root)

    assert [offer["id"] for offer in data["ofertas"]] == [GOOD, BAD]
    best = data["ofertas"][0]
    assert best["modalidad"] == "Remoto"
    assert best["empleados"] == "51–200"
    assert best["estado"] == "visto"
    assert best["documentos"] == []
    for offer in data["ofertas"]:
        assert offer["en_lista"] == (offer["nota"] >= data["umbral"])
    assert data["fecha"] is not None
    assert data["bloqueo"] is False


def test_load_panel_muestra_decision_documentos_y_bloqueo(root: Path) -> None:
    mark_offer(GOOD, "aplicado", data_dir=root / "data")
    folder = root / "data" / "applications" / GOOD
    folder.mkdir(parents=True)
    (folder / "cv.md").write_text("CV ficticio", encoding="utf-8")
    (root / "data" / "run-block").write_text("{}", encoding="utf-8")

    data = load_panel(root)

    assert data["ofertas"][0]["estado"] == "aplicado"
    assert data["ofertas"][0]["documentos"] == ["cv"]
    assert data["bloqueo"] is True
    assert read_document(root, GOOD, "cv") == "CV ficticio"
    assert read_document(root, GOOD, "cover-letter") is None


def test_un_snapshot_danado_se_cuenta_y_no_impide_ver_el_resto(root: Path) -> None:
    damaged = root / "data" / "offer-snapshots" / "4500000003.json"
    damaged.write_text("{no es json", encoding="utf-8")

    data = load_panel(root)

    assert len(data["ofertas"]) == 2
    assert data["danadas"] == 1


def test_sin_ofertas_no_falla(root: Path) -> None:
    shutil.rmtree(root / "data")

    data = load_panel(root)

    assert data["ofertas"] == []
    assert data["fecha"] is None


def test_sin_criterios_sale_como_error_conocido(root: Path) -> None:
    (root / "criteria.yaml").unlink()

    with pytest.raises(DailyShortlistError, match="criterios"):
        load_panel(root)


@pytest.mark.parametrize(
    ("offer_id", "kind"), [("../fuera", "cv"), (GOOD, "../../profile")]
)
def test_read_document_rechaza_rutas(root: Path, offer_id: str, kind: str) -> None:
    with pytest.raises(DailyShortlistError):
        read_document(root, offer_id, kind)


# --- trabajos ----------------------------------------------------------------


def test_solo_hay_un_trabajo_a_la_vez() -> None:
    jobs = PanelJobs()
    release = threading.Event()

    assert jobs.start("buscar", lambda: "hecho" if release.wait(5) else "")
    assert not jobs.start("buscar", lambda: "otro")
    release.set()

    assert _wait(jobs)["message"] == "hecho"
    assert jobs.start("login", lambda: "otro")


def test_el_error_tecnico_no_expone_la_causa() -> None:
    jobs = PanelJobs()

    def broken() -> str:
        raise RuntimeError("secreto-ficticio")

    jobs.start("buscar", broken)
    status = _wait(jobs)

    assert status["state"] == "error"
    assert "secreto-ficticio" not in status["message"]


# --- servidor ----------------------------------------------------------------


@pytest.fixture
def server(root: Path) -> Iterator[panel_server.PanelServer]:
    with panel_server.build_panel_server(root, 0) as running:
        thread = threading.Thread(target=running.serve_forever, daemon=True)
        thread.start()
        yield running
        running.shutdown()
        thread.join()


def _request(
    server: panel_server.PanelServer,
    method: str,
    path: str,
    body: Any = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str]:
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    sent = {panel_server.TOKEN_HEADER: server.token} | (headers or {})
    payload = None if body is None else json.dumps(body)
    try:
        connection.request(method, path, payload, sent)
        response = connection.getresponse()
        return response.status, response.read().decode("utf-8")
    finally:
        connection.close()


def test_la_pagina_lleva_el_token_y_no_deja_marcadores(
    server: panel_server.PanelServer,
) -> None:
    status, html = _request(server, "GET", "/")

    assert status == 200
    assert server.token in html
    assert "{{" not in html


def test_escucha_solo_en_esta_maquina(server: panel_server.PanelServer) -> None:
    assert server.server_address[0] == "127.0.0.1"


@pytest.mark.parametrize(
    "headers", [{"Host": "ajena.example"}, {panel_server.TOKEN_HEADER: "otro"}]
)
def test_rechaza_otro_host_o_un_token_que_no_es_el_suyo(
    server: panel_server.PanelServer, root: Path, headers: dict[str, str]
) -> None:
    body = {"id": GOOD, "decision": "aplicado"}

    assert _request(server, "GET", "/api/ofertas", headers=headers)[0] == 403
    assert _request(server, "POST", "/api/decision", body, headers)[0] == 403
    assert load_panel(root)["ofertas"][0]["estado"] == "visto"


def test_guarda_la_decision(server: panel_server.PanelServer, root: Path) -> None:
    body = {"id": GOOD, "decision": "rechazado"}

    assert _request(server, "POST", "/api/decision", body)[0] == 200
    assert load_panel(root)["ofertas"][0]["estado"] == "rechazado"


@pytest.mark.parametrize(
    "body", [[], {"id": GOOD}, {"id": GOOD, "decision": "visto"}, {"x": "y" * 5000}]
)
def test_una_peticion_no_valida_da_400(
    server: panel_server.PanelServer, body: Any
) -> None:
    assert _request(server, "POST", "/api/decision", body)[0] == 400


def test_buscar_usa_las_rutas_del_proyecto_y_da_el_resumen(
    server: panel_server.PanelServer, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []

    def fake(**kwargs: Any) -> ShortlistView:
        calls.append(kwargs)
        return ShortlistView(items=(), summary="Pasada ficticia.", message=None)

    monkeypatch.setattr(panel_server, "list_daily_shortlist", fake)

    assert _request(server, "POST", "/api/buscar", {})[0] == 202
    assert _wait(server.jobs)["message"] == "Pasada ficticia."
    assert calls[0]["data_dir"] == root / "data"


def test_genera_y_devuelve_la_carta(
    server: panel_server.PanelServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake(offer_id: str, *, root: Path) -> None:
        folder = root / "data" / "applications" / offer_id
        folder.mkdir(parents=True)
        (folder / "cover-letter.md").write_text("Carta ficticia", encoding="utf-8")

    monkeypatch.setattr(panel_server, "generate_cover_letter", fake)
    body = {"id": GOOD, "tipo": "cover-letter"}

    assert _request(server, "POST", "/api/documento", body)[0] == 202
    assert _wait(server.jobs)["state"] == "done"
    status, text = _request(server, "GET", f"/api/documentos/{GOOD}/cover-letter")
    assert (status, json.loads(text)) == (200, {"texto": "Carta ficticia"})
    assert _request(server, "GET", f"/api/documentos/{GOOD}/cv")[0] == 404


def test_con_el_puerto_ocupado_usa_otro(
    server: panel_server.PanelServer, root: Path
) -> None:
    with panel_server.build_panel_server(root, server.server_port) as other:
        assert other.server_port != server.server_port


def test_serve_panel_avisa_si_faltan_ficheros(tmp_path: Path) -> None:
    lines: list[str] = []

    assert panel_server.serve_panel(root=tmp_path, out=lines.append) == 1
    assert "profile.md" in lines[0]
