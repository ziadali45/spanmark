"""Structured logging, metrics, and optional error tracking.

Logging goes to stderr so stdout stays machine-readable. Sentry is
only initialised when SENTRY_DSN is present in the environment; the
DSN itself is never logged or stored.
"""

from __future__ import annotations

import logging
import os
import sys

import sentry_sdk
import structlog
from prometheus_client import CollectorRegistry, Counter, generate_latest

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
