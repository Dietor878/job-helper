"""Pruebas del catálogo en shared (escenarios 2 y 3)."""

from pathlib import Path

import pytest

from job_helper.shared.errors import (
    REASONS,
    DomainError,
    Kind,
    domain_error,
    fail,
)


def test_catalog_is_shared() -> None:
    errors_path = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "job_helper"
        / "shared"
        / "errors.py"
    )
    import job_helper.shared.errors as errors_module

    assert Path(errors_module.__file__).resolve() == errors_path.resolve()
    assert not (
        Path(__file__).resolve().parents[2]
        / "src"
        / "job_helper"
        / "domain"
        / "errors.py"
    ).exists()
    assert set(REASONS) == {
        "weights_sum",
        "no_roles",
        "unknown_location",
        "several_locations",
        "geo_mismatch",
        "invalid_posted_within",
        "unknown_experience_level",
        "invalid_decision",
        "invalid_offer_id",
        "snapshot_not_found",
        "empty_generation",
        "invented_contact",
    }
    assert REASONS["weights_sum"].kind == Kind.VALIDATION
    assert REASONS["snapshot_not_found"].kind == Kind.NOT_FOUND
    assert all(
        spec.kind == Kind.VALIDATION
        for name, spec in REASONS.items()
        if name != "snapshot_not_found"
    )


def test_domain_error_factory() -> None:
    origin = RuntimeError("causa")
    error = domain_error("entity", "weights_sum", origin)
    assert isinstance(error, DomainError)
    assert error.code == "entity.weights_sum"
    assert error.kind == Kind.VALIDATION
    assert error.cause is origin

    with pytest.raises(DomainError) as exc_info:
        fail("rubric", "weights_sum")
    assert exc_info.value.code == "rubric.weights_sum"
