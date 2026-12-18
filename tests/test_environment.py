"""Pruebas de `project_environ`: el `.env` de la raíz unido al entorno."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.bootstrap.environment import project_environ


def test_une_env_y_entorno_y_gana_el_entorno(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("A=del-env\nB=del-env\n", encoding="utf-8")

    values = project_environ(tmp_path, {"B": "del-entorno", "C": "solo-entorno"})

    assert values == {"A": "del-env", "B": "del-entorno", "C": "solo-entorno"}


def test_sin_env_usa_solo_el_entorno(tmp_path: Path) -> None:
    assert project_environ(tmp_path, {"X": "1"}) == {"X": "1"}


def test_por_defecto_lee_el_entorno_del_proceso(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JOB_HELPER_PRUEBA_ENTORNO", "proceso")

    assert project_environ(tmp_path)["JOB_HELPER_PRUEBA_ENTORNO"] == "proceso"
