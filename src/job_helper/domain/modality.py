"""Modalidades de trabajo de una oferta."""

from __future__ import annotations

from enum import StrEnum


class Modality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"
