"""Error único que ven el notebook y la consola."""

from __future__ import annotations


class DailyShortlistError(Exception):
    """Error que el notebook muestra tal cual: `message` es seguro para mostrar."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)
