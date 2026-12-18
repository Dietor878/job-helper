"""Años de experiencia que exige la descripción de una oferta.

Dominio sin entrada ni salida; solo biblioteca estándar y `job_helper.domain`.
Una mención es un número (en cifra o en letra, en español o inglés) seguido de
«años» o «years», o un rango como «3-5 años» o «entre 3 y 5 años», que cuenta
por su mínimo. La mención solo cuenta como requisito si va ligada a la
experiencia: «3 años de experiencia», «experiencia mínima de 3 años», «al menos
3 años», «mínimo 3 años», «3+ años», «+3 años» o «3 o más años». Ante la duda
no cuenta: un
número mayor de 10 o una mención precedida de «empresa», «somos» o
«trayectoria» suele hablar de la empresa, no del puesto. «Contrato de 2 años»
o «1,5 años» tampoco cuentan.
"""

from __future__ import annotations

import re
from typing import Final

from job_helper.domain.text_match import normalize

_MAX_PLAUSIBLE_YEARS: Final = 10
_CONTEXT_CHARS: Final = 40

_NUMBER_WORDS: Final[dict[str, int]] = {
    "un": 1,
    "uno": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
_NUMBER: Final = r"\d{1,2}|" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))

# Se aplica al texto normalizado: «años» queda «anos». El rango cuenta por su
# mínimo, así que el máximo solo se consume para que no cuente por separado.
_YEARS_RE: Final = re.compile(
    r"(?<![\w.,])(?P<plus_before>\+\s*)?"
    rf"(?P<low>{_NUMBER})(?!\w)"
    rf"(?:(?:\s*[-–]\s*|\s+(?:a|y|o|to|or)\s+)(?:{_NUMBER})(?!\w))?"
    r"(?P<plus_after>\s*\+|\s+o\s+mas|\s+or\s+more)?"
    r"\s*(?:anos?|years?|yrs?)(?!\w)"
)
_EXPERIENCE_AFTER_RE: Final = re.compile(
    r"^[\s']*(?:de\s+|of\s+)?(?:experiencia|experience|exp)(?!\w)"
)
_EXPERIENCE_BEFORE_RE: Final = re.compile(
    r"(?:experiencia|experience)(?!\w)[^.;!?]{0,30}$"
)
_QUALIFIER_BEFORE_RE: Final = re.compile(
    r"(?<!\w)(?:minimo|minima|al menos|at least|minimum|min)\.?\s*(?:de\s+|of\s+)?$"
)
_COMPANY_BEFORE_RE: Final = re.compile(
    r"(?<!\w)(?:empresa|compania|company|consultora|trayectoria|llevamos|somos"
    r"|we are|we have|fundada|fundado|founded)(?!\w)"
)
_SENTENCE_END_RE: Final = re.compile(r"[.;!?](?=\s|$)")


def required_experience_years(text: str) -> int | None:
    """Devuelve los años de experiencia más altos que exige el texto.

    Regla pura: recibe la descripción y devuelve el mayor mínimo de las
    menciones que cuentan como requisito, o `None` si no hay ninguna.
    """
    normalized = normalize(text)
    found: list[int] = []
    for match in _YEARS_RE.finditer(normalized):
        years = _to_int(match.group("low"))
        if years > _MAX_PLAUSIBLE_YEARS:
            continue
        before = _sentence_tail(normalized[: match.start()])
        after = normalized[match.end() : match.end() + _CONTEXT_CHARS]
        if _COMPANY_BEFORE_RE.search(before):
            continue
        if _is_requirement(match, before, after):
            found.append(years)
    return max(found, default=None)


def _sentence_tail(text: str) -> str:
    """Últimos caracteres de `text`, sin pasar del final de la frase anterior."""
    tail = text[-_CONTEXT_CHARS:]
    ends = list(_SENTENCE_END_RE.finditer(tail))
    if ends:
        tail = tail[ends[-1].end() :]
    return tail


def _is_requirement(match: re.Match[str], before: str, after: str) -> bool:
    if match.group("plus_before") or match.group("plus_after"):
        return True
    if _EXPERIENCE_AFTER_RE.search(after):
        return True
    if _EXPERIENCE_BEFORE_RE.search(before):
        return True
    return _QUALIFIER_BEFORE_RE.search(before) is not None


def _to_int(value: str) -> int:
    if value.isdigit():
        return int(value)
    return _NUMBER_WORDS[value]
