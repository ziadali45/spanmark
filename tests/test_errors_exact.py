from __future__ import annotations

from spanmark.errors import (
    ConflictError,
    EnvironmentError_,
    NotFoundError,
    SpanError,
    StateError,
    ValidationError,
)


def test_error_codes_and_exit_codes() -> None:
    cases = [
        (SpanError("x"), "span_error", 1),
        (ValidationError("x"), "validation_error", 2),
        (NotFoundError("x"), "not_found", 1),
        (ConflictError("x"), "conflict", 1),
        (StateError("x"), "invalid_state", 1),
        (EnvironmentError_("x"), "environment_error", 2),
    ]
    for error, code, exit_code in cases:
        assert error.code == code
        assert error.exit_code == exit_code
        assert str(error) == "x"


def test_all_errors_are_span_errors() -> None:
    for cls in (
        ValidationError,
        NotFoundError,
        ConflictError,
        StateError,
        EnvironmentError_,
    ):
        assert issubclass(cls, SpanError)
