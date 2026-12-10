"""Listas diarias guardadas en `data/shortlists/`, un fichero JSON por día."""

from __future__ import annotations

import os
import re
from datetime import date
from pathlib import Path
from typing import Final

from pydantic import ValidationError

from job_helper.domain.shortlist import SavedShortlist, Shortlist, merge_saved_offers

_FILE_RE: Final = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


class ShortlistArchiveError(Exception):
    """Error técnico al leer o escribir una lista guardada.

    Nombra el fichero, nunca su contenido; la causa va en `__cause__`.
    """

    def __init__(self, *, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"No se pudo {reason} la lista guardada {path.name}.")


class JsonShortlistArchive:
    """Satisface el puerto `ShortlistArchive` con un fichero `AAAA-MM-DD.json`.

    `save` combina la lista con la ya guardada ese día y reescribe el fichero
    de forma atómica: escribe uno temporal y lo cambia por el definitivo.
    """

    def __init__(self, directory: str | Path = "data/shortlists") -> None:
        self._directory = Path(directory)

    def save(self, day: date, shortlist: Shortlist) -> None:
        path = self._directory / f"{day.isoformat()}.json"
        existing = self._read(path).offers if path.is_file() else ()
        merged = SavedShortlist(
            day=day,
            offers=merge_saved_offers(existing, shortlist.offers),
        )
        self._directory.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        try:
            temporary.write_text(
                merged.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
            os.replace(temporary, path)
        except OSError as error:
            raise ShortlistArchiveError(path=path, reason="escribir") from error

    def load_all(self) -> tuple[SavedShortlist, ...]:
        if not self._directory.is_dir():
            return ()
        paths = sorted(
            (path for path in self._directory.iterdir() if _FILE_RE.match(path.name)),
            reverse=True,
        )
        return tuple(self._read(path) for path in paths)

    def _read(self, path: Path) -> SavedShortlist:
        try:
            return SavedShortlist.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, ValidationError) as error:
            raise ShortlistArchiveError(path=path, reason="leer") from error
