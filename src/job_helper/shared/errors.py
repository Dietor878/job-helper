"""Catálogo de errores de dominio y fábrica única."""

from __future__ import annotations

from enum import StrEnum
from typing import Never

from pydantic import BaseModel, ConfigDict


class Kind(StrEnum):
    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"


class ReasonSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Kind
    message: str


REASONS: dict[str, ReasonSpec] = {
    "weights_sum": ReasonSpec(
        kind=Kind.VALIDATION,
        message="Los pesos de la rúbrica no suman 100.",
    ),
    "no_roles": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La búsqueda no tiene roles.",
    ),
    "unknown_location": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La ubicación no tiene un identificador verificado.",
    ),
    "several_locations": ReasonSpec(
        kind=Kind.VALIDATION,
        message=(
            "Una búsqueda admite una sola ubicación; sepárala en búsquedas distintas."
        ),
    ),
    "geo_mismatch": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La ubicación elegida no coincide con su identificador verificado.",
    ),
    "invalid_posted_within": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La antigüedad de la publicación no es un valor válido.",
    ),
    "unknown_experience_level": ReasonSpec(
        kind=Kind.VALIDATION,
        message="El nivel de experiencia no es una casilla del filtro de LinkedIn.",
    ),
    "invalid_decision": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La decisión debe ser rechazado, aplicado o pendiente.",
    ),
    "invalid_offer_id": ReasonSpec(
        kind=Kind.VALIDATION,
        message="El id de la oferta debe ser el número de LinkedIn, solo cifras.",
    ),
    "snapshot_not_found": ReasonSpec(
        kind=Kind.NOT_FOUND,
        message=(
            "No hay snapshot de esa oferta en data/offer-snapshots/. "
            "Lista las ofertas antes (paso 3) y usa un id de la shortlist."
        ),
    ),
    "empty_generation": ReasonSpec(
        kind=Kind.VALIDATION,
        message="El modelo local no devolvió texto. Vuelve a intentarlo.",
    ),
    "invented_contact": ReasonSpec(
        kind=Kind.VALIDATION,
        message=(
            "El modelo escribió un email o un teléfono que no está en tu perfil, "
            "en la plantilla ni en la oferta, así que el documento no se guarda. "
            "Escribe tus datos reales en cover-letter.md y cv.md y vuelve a "
            "intentarlo."
        ),
    ),
}


class DomainError(Exception):
    def __init__(
        self,
        *,
        kind: Kind,
        code: str,
        message: str,
        entity: str,
        field: str,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code
        self.message = message
        self.entity = entity
        self.field = field
        self.cause = cause
        if cause is not None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


def domain_error(
    label: str,
    reason: str,
    cause: BaseException | None = None,
) -> DomainError:
    spec = REASONS[reason]
    entity, _, field = label.partition(".")
    return DomainError(
        kind=spec.kind,
        code=f"{label}.{reason}",
        message=spec.message,
        entity=entity,
        field=field,
        cause=cause,
    )


def fail(label: str, reason: str, cause: BaseException | None = None) -> Never:
    raise domain_error(label, reason, cause)
