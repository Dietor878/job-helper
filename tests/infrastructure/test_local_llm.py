"""Pruebas del cliente de `llama-server` con un `opener` doble: sin red."""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from typing import Any

import pytest

from job_helper.domain.application_document import DocumentPrompt
from job_helper.infrastructure.ai.local_llm import (
    DEFAULT_MODEL,
    LocalLlmError,
    LocalLlmSettings,
    LocalLlmSettingsError,
    LocalLlmTextGenerator,
)

FAKE_KEY = "clave-ficticia-llama-0001"
PROMPT = DocumentPrompt(system="Sistema ficticio.", user="Perfil y oferta ficticios.")


class FakeResponse(io.BytesIO):
    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()


class FakeOpener:
    def __init__(self, body: Any = None, error: BaseException | None = None) -> None:
        self.body = body
        self.error = error
        self.requests: list[Any] = []
        self.timeouts: list[float] = []

    def __call__(self, request: Any, *, timeout: float) -> FakeResponse:
        self.requests.append(request)
        self.timeouts.append(timeout)
        if self.error is not None:
            raise self.error
        if isinstance(self.body, bytes):
            return FakeResponse(self.body)
        return FakeResponse(json.dumps(self.body).encode("utf-8"))


def _answer(content: Any) -> dict[str, Any]:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


# --- Ajustes -----------------------------------------------------------------


def test_from_env_reads_the_three_variables() -> None:
    settings = LocalLlmSettings.from_env(
        {
            "LOCAL_LLM_BASE_URL": " http://127.0.0.1:8080/v1 ",
            "LOCAL_LLM_MODEL": "qwen-ficticio",
            "LOCAL_LLM_API_KEY": FAKE_KEY,
        }
    )

    assert settings.base_url == "http://127.0.0.1:8080/v1"
    assert settings.model == "qwen-ficticio"
    assert settings.api_key == FAKE_KEY
    assert FAKE_KEY not in repr(settings)


def test_model_and_key_are_optional() -> None:
    settings = LocalLlmSettings.from_env(
        {"LOCAL_LLM_BASE_URL": "http://localhost:8080"}
    )

    assert settings.model == DEFAULT_MODEL
    assert settings.api_key == ""


def test_missing_base_url_names_the_variable() -> None:
    with pytest.raises(LocalLlmSettingsError, match="LOCAL_LLM_BASE_URL"):
        LocalLlmSettings.from_env({"LOCAL_LLM_BASE_URL": "  "})


@pytest.mark.parametrize(
    "url", ["http://[::1]:8080/v1", "https://localhost/v1", "http://127.0.0.1"]
)
def test_accepts_loopback_urls(url: str) -> None:
    assert LocalLlmSettings(base_url=url).base_url == url


@pytest.mark.parametrize(
    "url",
    [
        "http://192.168.1.20:8080/v1",
        "https://api.example.test/v1",
        "http://127.0.0.1.example.test/v1",
    ],
)
def test_rejects_urls_outside_this_machine(url: str) -> None:
    with pytest.raises(LocalLlmSettingsError, match="esta máquina"):
        LocalLlmSettings(base_url=url)


@pytest.mark.parametrize("url", ["ftp://127.0.0.1/v1", "127.0.0.1:8080", ""])
def test_rejects_non_http_urls(url: str) -> None:
    with pytest.raises(LocalLlmSettingsError, match="http o https"):
        LocalLlmSettings(base_url=url)


# --- Petición y respuesta ----------------------------------------------------


def test_posts_chat_completion_and_returns_the_content() -> None:
    opener = FakeOpener(_answer("# Carta\n"))
    generator = LocalLlmTextGenerator(
        LocalLlmSettings(base_url="http://127.0.0.1:8080/v1/", model="m"),
        opener=opener,
        timeout=12,
    )

    text = generator.generate(PROMPT)

    assert text == "# Carta\n"
    request = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8080/v1/chat/completions"
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/json"
    assert request.get_header("Authorization") is None
    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == "m"
    assert body["stream"] is False
    assert body["messages"] == [
        {"role": "system", "content": "Sistema ficticio."},
        {"role": "user", "content": "Perfil y oferta ficticios."},
    ]
    assert opener.timeouts == [12]


def test_sends_the_key_only_as_bearer_header() -> None:
    opener = FakeOpener(_answer("texto"))
    generator = LocalLlmTextGenerator(
        LocalLlmSettings(base_url="http://127.0.0.1:8080/v1", api_key=FAKE_KEY),
        opener=opener,
    )

    generator.generate(PROMPT)

    request = opener.requests[0]
    assert request.get_header("Authorization") == f"Bearer {FAKE_KEY}"
    assert FAKE_KEY not in request.data.decode("utf-8")


def test_default_opener_ignores_environment_proxies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El cliente por defecto no manda el perfil a un proxy del entorno."""
    from job_helper.infrastructure.ai import local_llm

    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example.test:3128")
    generator = LocalLlmTextGenerator(
        LocalLlmSettings(base_url="http://127.0.0.1:8080/v1")
    )

    assert generator._open == local_llm._NO_PROXY_OPENER.open
    assert not any(
        isinstance(handler, urllib.request.ProxyHandler) and handler.proxies
        for handler in local_llm._NO_PROXY_OPENER.handlers
    )


def _generator(opener: FakeOpener) -> LocalLlmTextGenerator:
    return LocalLlmTextGenerator(
        LocalLlmSettings(base_url="http://127.0.0.1:8080/v1", api_key=FAKE_KEY),
        opener=opener,
        timeout=600,
    )


def test_connection_refused_asks_to_start_llama_server() -> None:
    opener = FakeOpener(error=urllib.error.URLError(ConnectionRefusedError()))

    with pytest.raises(LocalLlmError) as caught:
        _generator(opener).generate(PROMPT)

    assert "llama-server" in str(caught.value)
    assert FAKE_KEY not in str(caught.value)


def test_timeout_has_its_own_message() -> None:
    opener = FakeOpener(error=TimeoutError())

    with pytest.raises(LocalLlmError, match="600 s"):
        _generator(opener).generate(PROMPT)


def test_http_error_names_only_the_status() -> None:
    error = urllib.error.HTTPError(
        "http://127.0.0.1:8080/v1/chat/completions",
        500,
        "fallo con Perfil y oferta ficticios.",
        {},  # type: ignore[arg-type]
        None,
    )

    with pytest.raises(LocalLlmError) as caught:
        _generator(FakeOpener(error=error)).generate(PROMPT)

    assert str(caught.value) == "El modelo local respondió con un error (HTTP 500)."


@pytest.mark.parametrize(
    "body",
    [b"no es json", {"choices": []}, {"sin": "choices"}, _answer(None)],
)
def test_unexpected_answer_fails_without_its_content(body: Any) -> None:
    with pytest.raises(LocalLlmError) as caught:
        _generator(FakeOpener(body)).generate(PROMPT)

    assert "no es json" not in str(caught.value)
    assert "modelo local" in str(caught.value)
