"""Modelo de lenguaje local servido por llama.cpp (`llama-server`) u Ollama.

Usa la API compatible con OpenAI de los dos: `POST <base>/chat/completions`.
La URL base debe apuntar a esta máquina (`127.0.0.1`, `localhost` o `::1`): el
perfil, la plantilla y la oferta no salen del equipo. Las peticiones no pasan
por proxies del entorno. Solo biblioteca estándar.

Variables: `LOCAL_LLM_BASE_URL` (obligatoria, por ejemplo
`http://127.0.0.1:8080/v1` con `llama-server` o `http://127.0.0.1:11434/v1` con
Ollama), `LOCAL_LLM_MODEL` (opcional; con Ollama, el nombre del modelo) y
`LOCAL_LLM_API_KEY`
(opcional, si `llama-server` arrancó con `--api-key`).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final
from urllib.parse import urlparse

from job_helper.domain.application_document import DocumentPrompt

DEFAULT_MODEL: Final = "local"
REQUEST_TIMEOUT_SECONDS: Final = 600
TEMPERATURE: Final = 0.3

_LOOPBACK_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})
_CONNECT_MESSAGE: Final = (
    "No se pudo conectar con el modelo local en LOCAL_LLM_BASE_URL. "
    "Arranca llama.cpp (llama-server) u Ollama y vuelve a intentarlo."
)


class LocalLlmSettingsError(Exception):
    """Falta o no es válida una variable `LOCAL_LLM_*`. Nombra la variable."""


class LocalLlmError(Exception):
    """Error técnico del modelo local, sin el prompt, la clave ni la respuesta."""


@dataclass(frozen=True, slots=True)
class LocalLlmSettings:
    """Configuración de `llama-server`. La clave va con `repr=False`."""

    base_url: str
    model: str = DEFAULT_MODEL
    api_key: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        parsed = urlparse(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise LocalLlmSettingsError(
                "LOCAL_LLM_BASE_URL no es una URL http o https válida."
            )
        if parsed.hostname.lower() not in _LOOPBACK_HOSTS:
            raise LocalLlmSettingsError(
                "LOCAL_LLM_BASE_URL debe apuntar a esta máquina "
                "(127.0.0.1, localhost o ::1)."
            )

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> LocalLlmSettings:
        """Lee `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL` y `LOCAL_LLM_API_KEY`."""
        base_url = environ.get("LOCAL_LLM_BASE_URL", "").strip()
        if not base_url:
            raise LocalLlmSettingsError(
                "Falta la variable LOCAL_LLM_BASE_URL en .env "
                "(por ejemplo, http://127.0.0.1:8080/v1)."
            )
        model = environ.get("LOCAL_LLM_MODEL", "").strip() or DEFAULT_MODEL
        api_key = environ.get("LOCAL_LLM_API_KEY", "").strip()
        return cls(base_url=base_url, model=model, api_key=api_key)


_NO_PROXY_OPENER: Final = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class LocalLlmTextGenerator:
    """Satisface el puerto `TextGenerator` con una llamada a `llama-server`."""

    def __init__(
        self,
        settings: LocalLlmSettings,
        *,
        opener: Callable[..., Any] | None = None,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        self._settings = settings
        self._open = opener if opener is not None else _NO_PROXY_OPENER.open
        self._timeout = timeout

    def generate(self, prompt: DocumentPrompt) -> str:
        request = urllib.request.Request(
            self._settings.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(self._body(prompt)).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        try:
            with self._open(request, timeout=self._timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as cause:
            raise LocalLlmError(
                f"El modelo local respondió con un error (HTTP {cause.code})."
            ) from cause
        except (urllib.error.URLError, OSError) as cause:
            if isinstance(cause, TimeoutError) or isinstance(
                getattr(cause, "reason", None), TimeoutError
            ):
                raise LocalLlmError(
                    "El modelo local no respondió dentro del plazo "
                    f"({int(self._timeout)} s). Prueba con un modelo más pequeño."
                ) from cause
            raise LocalLlmError(_CONNECT_MESSAGE) from cause
        return _content(raw)

    def _body(self, prompt: DocumentPrompt) -> dict[str, Any]:
        return {
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
            "temperature": TEMPERATURE,
            "stream": False,
        }

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._settings.api_key:
            headers["Authorization"] = f"Bearer {self._settings.api_key}"
        return headers


def _content(raw: bytes) -> str:
    """Saca el texto de `choices[0].message.content`."""
    try:
        payload = json.loads(raw.decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
    except (UnicodeDecodeError, ValueError, KeyError, IndexError, TypeError):
        raise LocalLlmError(
            "La respuesta del modelo local no tiene el formato esperado."
        ) from None
    if not isinstance(content, str):
        raise LocalLlmError("La respuesta del modelo local no tiene texto.")
    return content
