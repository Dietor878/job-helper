"""Pruebas de `generate_cover_letter` y `generate_personalized_cv`.

El modelo es un doble: se sustituye `LocalLlmTextGenerator` en la composición,
así que no hay red ni `llama-server`. Los ficheros viven en `tmp_path`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import job_helper.bootstrap as bootstrap_package
from job_helper.bootstrap import application_documents as documents_module
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.domain.application_document import DocumentPrompt
from job_helper.infrastructure.ai.local_llm import LocalLlmError, LocalLlmSettings

OFFER_ID = "4500000001"
ENVIRON = {"LOCAL_LLM_BASE_URL": "http://127.0.0.1:8080/v1"}


class FakeGenerator:
    instances: list[FakeGenerator] = []
    answer = "# Documento generado\n"
    error: BaseException | None = None

    def __init__(self, settings: LocalLlmSettings) -> None:
        self.settings = settings
        self.prompts: list[DocumentPrompt] = []
        FakeGenerator.instances.append(self)

    def generate(self, prompt: DocumentPrompt) -> str:
        self.prompts.append(prompt)
        if FakeGenerator.error is not None:
            raise FakeGenerator.error
        return FakeGenerator.answer


@pytest.fixture(autouse=True)
def fake_generator(monkeypatch: pytest.MonkeyPatch) -> type[FakeGenerator]:
    FakeGenerator.instances = []
    FakeGenerator.error = None
    monkeypatch.setattr(documents_module, "LocalLlmTextGenerator", FakeGenerator)
    return FakeGenerator


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "profile.md").write_text("Perfil ficticio.\n", encoding="utf-8")
    (tmp_path / "cover-letter.md").write_text("Plantilla carta\n", encoding="utf-8")
    (tmp_path / "cv.md").write_text("CV base\n", encoding="utf-8")
    snapshots = tmp_path / "data" / "offer-snapshots"
    snapshots.mkdir(parents=True)
    (snapshots / f"{OFFER_ID}.json").write_text(
        json.dumps(
            {
                "linkedin_id": OFFER_ID,
                "title": "Backend Python",
                "company": "Empresa Ficticia S.L.",
                "modality": "remote",
                "url": f"https://www.linkedin.com/jobs/view/{OFFER_ID}",
                "description": "Buscamos Python.",
            }
        ),
        encoding="utf-8",
    )
    return tmp_path


def test_bootstrap_exporta_las_dos_entradas() -> None:
    assert bootstrap_package.generate_cover_letter is (
        documents_module.generate_cover_letter
    )
    assert bootstrap_package.generate_personalized_cv is (
        documents_module.generate_personalized_cv
    )


@pytest.mark.parametrize(
    ("generate_name", "file_name", "template"),
    [
        ("generate_cover_letter", "cover-letter.md", "Plantilla carta"),
        ("generate_personalized_cv", "cv.md", "CV base"),
    ],
)
def test_genera_el_documento_en_applications(
    project: Path, generate_name: str, file_name: str, template: str
) -> None:
    generate = getattr(documents_module, generate_name)

    path = generate(OFFER_ID, root=project, environ=ENVIRON)

    expected = (project / "data" / "applications" / OFFER_ID / file_name).resolve()
    assert path == expected
    assert path.read_text(encoding="utf-8") == "# Documento generado\n"
    prompt = FakeGenerator.instances[0].prompts[0]
    assert template in prompt.user
    assert "Perfil ficticio." in prompt.user
    assert "Buscamos Python." in prompt.user
    assert FakeGenerator.instances[0].settings.base_url == ENVIRON["LOCAL_LLM_BASE_URL"]


def test_sin_entorno_lee_el_env_de_la_raiz(project: Path) -> None:
    (project / ".env").write_text(
        "LOCAL_LLM_BASE_URL=http://localhost:9090/v1\n", encoding="utf-8"
    )

    documents_module.generate_cover_letter(OFFER_ID, root=project)

    assert FakeGenerator.instances[0].settings.base_url == "http://localhost:9090/v1"


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({}, "Falta la variable LOCAL_LLM_BASE_URL"),
        (
            {"LOCAL_LLM_BASE_URL": "https://api.example.test/v1"},
            "debe apuntar a esta máquina",
        ),
    ],
)
def test_ajustes_no_validos_salen_con_su_mensaje(
    project: Path, environ: dict[str, str], expected: str
) -> None:
    with pytest.raises(DailyShortlistError) as caught:
        documents_module.generate_cover_letter(OFFER_ID, root=project, environ=environ)

    assert expected in caught.value.message
    assert FakeGenerator.instances == []


def test_sin_snapshot_lo_explica(project: Path) -> None:
    with pytest.raises(DailyShortlistError) as caught:
        documents_module.generate_personalized_cv(
            "4599999999", root=project, environ=ENVIRON
        )

    assert "data/offer-snapshots/" in caught.value.message
    assert FakeGenerator.instances[0].prompts == []


def test_sin_plantilla_nombra_el_ejemplo(project: Path) -> None:
    (project / "cv.md").unlink()

    with pytest.raises(DailyShortlistError) as caught:
        documents_module.generate_personalized_cv(
            OFFER_ID, root=project, environ=ENVIRON
        )

    assert caught.value.message == (
        "Falta cv.md en la raíz del proyecto. Copia cv.example.md como cv.md y "
        "ajústalo."
    )


def test_modelo_apagado_sale_con_su_mensaje(project: Path) -> None:
    FakeGenerator.error = LocalLlmError("No se pudo conectar con el modelo local.")

    with pytest.raises(DailyShortlistError) as caught:
        documents_module.generate_cover_letter(OFFER_ID, root=project, environ=ENVIRON)

    assert caught.value.message == "No se pudo conectar con el modelo local."
    assert not (project / "data" / "applications").exists()


def test_error_tecnico_no_muestra_detalles(project: Path) -> None:
    secret = "secreto-ficticio-del-modelo"
    FakeGenerator.error = RuntimeError(secret)

    with pytest.raises(DailyShortlistError) as caught:
        documents_module.generate_cover_letter(OFFER_ID, root=project, environ=ENVIRON)

    assert secret not in caught.value.message
    assert caught.value.message == documents_module._GENERIC_MESSAGE


def test_la_composicion_no_lee_el_entorno(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`build_generate_document_service` usa solo los ajustes que recibe."""
    monkeypatch.setenv("LOCAL_LLM_BASE_URL", "http://localhost:1111/v1")
    settings = LocalLlmSettings(base_url="http://127.0.0.1:2222/v1")
    captured: list[Any] = []

    class Capture(FakeGenerator):
        def __init__(self, received: LocalLlmSettings) -> None:
            super().__init__(received)
            captured.append(received)

    monkeypatch.setattr(documents_module, "LocalLlmTextGenerator", Capture)

    documents_module.build_generate_document_service(
        profile_path=project / "profile.md",
        templates_dir=project,
        data_dir=project / "data",
        settings=settings,
    )

    assert captured == [settings]
