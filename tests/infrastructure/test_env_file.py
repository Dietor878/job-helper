"""Pruebas de `read_env_file`: el `.env` se lee sin tocar el entorno."""

from __future__ import annotations

import os
from pathlib import Path

from job_helper.infrastructure.storage.env_file import read_env_file


def test_missing_file_gives_empty_dict(tmp_path: Path) -> None:
    assert read_env_file(tmp_path / ".env") == {}


def test_reads_names_values_quotes_and_skips_comments(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "\ufeff# comentario\n"
        "\n"
        "LOCAL_LLM_BASE_URL=http://127.0.0.1:8080/v1\n"
        "VACIA=\n"
        "  CON_ESPACIOS =  valor con espacios  \n"
        "export EXPORTADA=si\n"
        'DOBLES="entre comillas"\n'
        "SIMPLES='simples'\n"
        "IGUAL=a=b\n"
        "linea sin igual\n"
        "1MALA=no\n",
        encoding="utf-8",
    )

    assert read_env_file(env) == {
        "LOCAL_LLM_BASE_URL": "http://127.0.0.1:8080/v1",
        "VACIA": "",
        "CON_ESPACIOS": "valor con espacios",
        "EXPORTADA": "si",
        "DOBLES": "entre comillas",
        "SIMPLES": "simples",
        "IGUAL": "a=b",
    }


def test_does_not_export_to_the_process_environment(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("JOB_HELPER_PRUEBA_NO_EXPORTAR=1\n", encoding="utf-8")

    read_env_file(env)

    assert "JOB_HELPER_PRUEBA_NO_EXPORTAR" not in os.environ
