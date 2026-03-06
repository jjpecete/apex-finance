"""Structured JSON logging configuration for APEX (T023).

Configures structlog with JSON formatter per Constitution Principle VII:
- DEBUG for calculations (apex.data)
- INFO for signals/trades (apex.signals, apex.execution)
- WARNING for risk events (apex.risk)
- ERROR for failures
"""

from __future__ import annotations

import logging
import logging.config
from pathlib import Path

import structlog


def setup_logging(verbose: bool = False) -> None:
    """Configure structured JSON logging for APEX.

    Parameters
    ----------
    verbose:
        When ``True``, sets the root logger to DEBUG. Otherwise INFO is used,
        while per-module levels still apply (e.g. apex.data always logs at
        DEBUG for calculation traceability).
    """
    # Ensure logs/ directory exists
    Path("logs").mkdir(exist_ok=True)

    # ------------------------------------------------------------------
    # structlog processor chain
    # ------------------------------------------------------------------
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # ------------------------------------------------------------------
    # stdlib logging dict-config
    # ------------------------------------------------------------------
    root_level = "DEBUG" if verbose else "INFO"

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            # ---- Formatters ----
            "formatters": {
                "json": {
                    "()": structlog.stdlib.ProcessorFormatter,
                    "processors": [
                        structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                        structlog.processors.JSONRenderer(),
                    ],
                },
                "console": {
                    "()": structlog.stdlib.ProcessorFormatter,
                    "processors": [
                        structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                        structlog.dev.ConsoleRenderer(colors=True),
                    ],
                },
            },
            # ---- Handlers ----
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "console",
                    "stream": "ext://sys.stdout",
                },
                "file_json": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "formatter": "json",
                    "filename": "logs/apex.log",
                    "maxBytes": 10_485_760,  # 10 MB
                    "backupCount": 5,
                    "encoding": "utf-8",
                },
                "file_errors": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "formatter": "json",
                    "filename": "logs/apex_errors.log",
                    "maxBytes": 10_485_760,
                    "backupCount": 5,
                    "encoding": "utf-8",
                    "level": "ERROR",
                },
            },
            # ---- Per-module loggers (Constitution Principle VII) ----
            "loggers": {
                "apex.data": {
                    "level": "DEBUG",
                    "handlers": ["console", "file_json"],
                    "propagate": False,
                },
                "apex.signals": {
                    "level": "INFO",
                    "handlers": ["console", "file_json"],
                    "propagate": False,
                },
                "apex.execution": {
                    "level": "INFO",
                    "handlers": ["console", "file_json"],
                    "propagate": False,
                },
                "apex.risk": {
                    "level": "WARNING",
                    "handlers": ["console", "file_json", "file_errors"],
                    "propagate": False,
                },
            },
            # ---- Root logger ----
            "root": {
                "level": root_level,
                "handlers": ["console", "file_json", "file_errors"],
            },
        }
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a structlog bound logger for the given module name.

    Usage::

        from src.config.logging_setup import get_logger
        logger = get_logger("apex.signals")
        logger.info("signal_generated", pair="EUR_USD", confidence=0.85)
    """
    return structlog.get_logger(name)
