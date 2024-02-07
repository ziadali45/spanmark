"""Typed errors with stable codes.

Exit-code contract used by the CLI everywhere:
0 = answered, 1 = negative or partial answer, 2 = unusable input/environment.
Domain rule violations are negative answers (1); malformed input and
environment problems are unusable (2). The distinction is carried on the
error itself so no caller has to re-derive it from message text.
"""

from __future__ import annotations


class SpanError(Exception):
    """Base error carrying a stable machine-readable code."""

    code = "span_error"
    exit_code = 1

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def as_dict(self) -> dict[str, str]:
        return {"error": self.code, "message": self.message}


class ValidationError(SpanError):
    """Input that cannot be interpreted or violates a value constraint."""

    code = "validation_error"
    exit_code = 2


class NotFoundError(SpanError):
    """A referenced record does not exist."""

    code = "not_found"
    exit_code = 1


class ConflictError(SpanError):
    """The request conflicts with existing state (uniqueness, overlap)."""

    code = "conflict"
    exit_code = 1


class StateError(SpanError):
    """A state transition that the current status does not allow."""

    code = "invalid_state"
    exit_code = 1


class EnvironmentError_(SpanError):
    """The database or filesystem cannot be used as configured."""

    code = "environment_error"
    exit_code = 2
