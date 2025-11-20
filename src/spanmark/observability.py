"""Structured logging, metrics, and optional error tracking.

Logging goes to stderr so stdout stays machine-readable. Sentry is
only initialised when SENTRY_DSN is present in the environment; the
DSN itself is never logged or stored.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any

import sentry_sdk
import structlog
from prometheus_client import CollectorRegistry, Counter, generate_latest

from spanmark.validation import first_failure_state, require_finite_range, state_result

REGISTRY = CollectorRegistry()
COMMANDS = Counter(
    "spanmark_commands_total",
    "CLI commands executed, by command and outcome",
    ["command", "outcome"],
    registry=REGISTRY,
)

_configured = False


def configure_logging(level: str = "WARNING") -> structlog.stdlib.BoundLogger:
    global _configured
    # Reconfigure on every call: the print factory binds the current
    # sys.stderr, and a captured stream from an earlier call may
    # already be closed by the time a later command logs.
    logging.basicConfig(stream=sys.stderr, level=level, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40}[level]
        ),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=False,
    )
    if not _configured:
        dsn = os.environ.get("SENTRY_DSN", "").strip()
        if dsn:
            sentry_sdk.init(dsn=dsn, traces_sample_rate=0.0)
        _configured = True
    logger: structlog.stdlib.BoundLogger = structlog.get_logger("spanmark")
    return logger


def record_command(command: str, outcome: str) -> None:
    COMMANDS.labels(command=command, outcome=outcome).inc()


def metrics_text() -> str:
    return generate_latest(REGISTRY).decode("utf-8")


def error_profile(
    *,
    commands_run: int,
    validation_errors: int,
    not_found_errors: int,
    conflict_errors: int,
    state_errors: int,
    environment_errors: int,
) -> dict[str, Any]:
    """What the error mix says about users and the register.

    Errors are telemetry. Validation errors dominating
    mean input shapes fight the users; not-found errors
    mean references rot faster than they are cleaned;
    conflicts mean concurrent work colliding; state
    errors mean the lifecycle table and the workflow
    disagree; environment errors are never the user's
    fault and any material share is an operations
    failure. The mix, not the total, names the remedy.
    """
    commands = require_finite_range(float(commands_run), "commands_run", 1.0, 100_000_000.0)
    counts = {
        "validation": require_finite_range(
            float(validation_errors), "validation_errors", 0.0, 100_000_000.0
        ),
        "not_found": require_finite_range(
            float(not_found_errors), "not_found_errors", 0.0, 100_000_000.0
        ),
        "conflict": require_finite_range(
            float(conflict_errors), "conflict_errors", 0.0, 100_000_000.0
        ),
        "state": require_finite_range(float(state_errors), "state_errors", 0.0, 100_000_000.0),
        "environment": require_finite_range(
            float(environment_errors), "environment_errors", 0.0, 100_000_000.0
        ),
    }
    total_errors = sum(counts.values())
    error_share = total_errors / commands
    dominant = max(counts, key=lambda name: counts[name]) if total_errors else "none"
    verdict = first_failure_state(
        (counts["environment"] / commands >= 0.01, "environment_errors_operations_failure"),
        (error_share >= 0.2, f"error_rate_high_dominated_by_{dominant}"),
        (dominant == "validation" and total_errors > 0, "input_shapes_fight_users"),
        (
            dominant == "state" and total_errors > 0,
            "lifecycle_table_disagrees_with_workflow",
        ),
        ok_state="error_mix_ordinary",
    )
    return state_result(
        verdict,
        error_share=round(error_share, 4),
        dominant_error=dominant,
        total_errors=int(total_errors),
    )
