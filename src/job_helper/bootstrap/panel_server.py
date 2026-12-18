"""Servidor HTTP del panel local, con la biblioteca estándar.

Escucha solo en `127.0.0.1`. Que sea local no basta: cualquier web abierta en el
navegador puede intentar llamar a un puerto de esta máquina. Por eso se exige
que `Host` sea el del panel (frena el DNS rebinding) y que cada petición a la
API lleve un token aleatorio que solo conoce la página servida aquí.
"""

from __future__ import annotations

import json
import re
import secrets
import webbrowser
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from typing import Any, Final

from job_helper.bootstrap.application_documents import (
    generate_cover_letter,
    generate_personalized_cv,
)
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.bootstrap.list_daily_shortlist import (
    check_local_files,
    first_login,
    list_daily_shortlist,
)
from job_helper.bootstrap.offer_decisions import mark_offer
from job_helper.bootstrap.panel import PanelJobs, load_panel, read_document
from job_helper.domain.application_document import DocumentKind
from job_helper.shared.project_paths import PROJECT_ROOT

HOST: Final = "127.0.0.1"
DEFAULT_PORT: Final = 8765
TOKEN_HEADER: Final = "X-Job-Helper-Token"

_MAX_BODY: Final = 4096
_DOCUMENT_PATH: Final = re.compile(r"/api/documentos/([0-9]{1,20})/([a-z-]{1,20})")
_BUSY: Final = "Ya hay un trabajo en marcha. Espera a que termine."
_GENERIC: Final = "Error técnico en el panel. Vuelve a intentarlo."


class PanelServer(ThreadingHTTPServer):
    daemon_threads = True
    # En Windows, SO_REUSEADDR dejaría a dos paneles compartir el mismo puerto.
    allow_reuse_address = False

    def __init__(self, root: Path, port: int) -> None:
        super().__init__((HOST, port), _Handler)
        self.root = root
        self.jobs = PanelJobs()
        self.token = secrets.token_urlsafe(32)
        self.allowed_hosts = {
            f"{HOST}:{self.server_port}",
            f"localhost:{self.server_port}",
        }

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.server_port}/"


def build_panel_server(root: Path, port: int = DEFAULT_PORT) -> PanelServer:
    """Crea el servidor; si el puerto está ocupado, usa uno libre."""
    try:
        return PanelServer(root, port)
    except OSError:
        return PanelServer(root, 0)


def serve_panel(
    *,
    root: Path = PROJECT_ROOT,
    out: Callable[[str], None] = print,
    open_browser: Callable[[str], Any] = webbrowser.open,
) -> int:
    """Sirve el panel y lo abre en el navegador hasta que se pulsa Ctrl+C."""
    try:
        check_local_files(root)
    except DailyShortlistError as error:
        out(error.message)
        return 1
    with build_panel_server(root) as server:
        out(f"Panel abierto en {server.url}")
        out("Deja esta ventana abierta mientras lo uses. Para cerrarlo, pulsa Ctrl+C.")
        open_browser(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            out("Panel cerrado.")
    return 0


class _Handler(BaseHTTPRequestHandler):
    server: PanelServer

    def log_message(self, format: str, *args: Any) -> None:
        """Sin registro: las rutas llevan IDs de ofertas."""

    def do_GET(self) -> None:
        if not self._host_allowed():
            return
        if self.path == "/":
            self._send_page()
            return
        self._api(self._get)

    def do_POST(self) -> None:
        if self._host_allowed():
            self._api(self._post)

    def _host_allowed(self) -> bool:
        if self.headers.get("Host") in self.server.allowed_hosts:
            return True
        self._json({"error": "Petición no permitida."}, HTTPStatus.FORBIDDEN)
        return False

    def _api(self, action: Callable[[], None]) -> None:
        token = self.headers.get(TOKEN_HEADER, "")
        if not secrets.compare_digest(token.encode(), self.server.token.encode()):
            message = "El panel se ha reiniciado. Recarga la página."
            self._json({"error": message}, HTTPStatus.FORBIDDEN)
            return
        try:
            action()
        except DailyShortlistError as error:
            self._json({"error": error.message}, HTTPStatus.BAD_REQUEST)
        except ConnectionError:
            self.close_connection = True
        except Exception:
            self._json({"error": _GENERIC}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _get(self) -> None:
        if self.path == "/api/ofertas":
            self._json(load_panel(self.server.root))
            return
        if self.path == "/api/trabajo":
            self._json(self.server.jobs.status())
            return
        match = _DOCUMENT_PATH.fullmatch(self.path)
        text = read_document(self.server.root, *match.groups()) if match else None
        if text is None:
            self._json({"error": "No existe."}, HTTPStatus.NOT_FOUND)
            return
        self._json({"texto": text})

    def _post(self) -> None:
        body = self._body()
        root = self.server.root
        if self.path == "/api/decision":
            state = mark_offer(
                _text(body, "id"), _text(body, "decision"), data_dir=root / "data"
            )
            self._json({"estado": state})
        elif self.path == "/api/buscar":
            self._start("buscar", lambda: _search(root))
        elif self.path == "/api/login":
            self._start("login", first_login)
        elif self.path == "/api/documento":
            offer_id, kind = _text(body, "id"), _text(body, "tipo")
            self._start("documento", lambda: _generate(root, offer_id, kind), offer_id)
        else:
            self._json({"error": "No existe."}, HTTPStatus.NOT_FOUND)

    def _start(
        self, kind: str, work: Callable[[], str], offer_id: str | None = None
    ) -> None:
        if self.server.jobs.start(kind, work, offer_id=offer_id):
            self._json(self.server.jobs.status(), HTTPStatus.ACCEPTED)
        else:
            self._json({"error": _BUSY}, HTTPStatus.CONFLICT)

    def _body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= _MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            self.close_connection = True
            raise DailyShortlistError("La petición no es válida.") from None
        return body

    def _send_page(self) -> None:
        nonce = secrets.token_urlsafe(16)
        page = files("job_helper.bootstrap").joinpath("panel.html")
        html = (
            page.read_text(encoding="utf-8")
            .replace("{{nonce}}", nonce)
            .replace("{{token}}", self.server.token)
        )
        policy = (
            f"default-src 'none'; script-src 'nonce-{nonce}'; "
            f"style-src 'nonce-{nonce}'; connect-src 'self'; img-src data:; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        )
        self._send(
            html.encode(),
            "text/html; charset=utf-8",
            HTTPStatus.OK,
            {"Content-Security-Policy": policy},
        )

    def _json(self, data: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(
            json.dumps(data, ensure_ascii=False).encode(),
            "application/json; charset=utf-8",
            status,
            {},
        )

    def _send(
        self, content: bytes, kind: str, status: HTTPStatus, extra: dict[str, str]
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in extra.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(content)


def _text(body: dict[str, Any], key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise DailyShortlistError("La petición no es válida.")
    return value


def _search(root: Path) -> str:
    view = list_daily_shortlist(
        profile_path=root / "profile.md",
        criteria_path=root / "criteria.yaml",
        data_dir=root / "data",
    )
    return " ".join(part for part in (view.summary, view.message) if part)


def _generate(root: Path, offer_id: str, kind: str) -> str:
    if kind == DocumentKind.COVER_LETTER:
        generate_cover_letter(offer_id, root=root)
        return "Carta generada. Revísala antes de usarla."
    if kind == DocumentKind.CV:
        generate_personalized_cv(offer_id, root=root)
        return "CV generado. Revísalo antes de usarlo."
    raise DailyShortlistError("El tipo de documento no es válido.")
