"""Structured logging setup with correlation ID support using structlog."""
import logging
import sys
import uuid

import structlog
from structlog.types import EventDict, WrappedLogger


def add_service_name(service_name: str):
    """Return a structlog processor that injects the service name."""

    def _processor(logger: WrappedLogger, method: str, event_dict: EventDict) -> EventDict:
        event_dict["service"] = service_name
        return event_dict

    return _processor


def configure_logging(service_name: str, log_level: str = "INFO") -> None:
    """Configure structlog with JSON output for production, pretty for dev."""
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        add_service_name(service_name),
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    structlog.configure(
        processors=shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processor=structlog.processors.JSONRenderer(),
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level.upper())


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger."""
    return structlog.get_logger(name)


def bind_correlation_id(correlation_id: str | None = None) -> str:
    """Bind a correlation ID to the current context. Generates one if not provided."""
    cid = correlation_id or str(uuid.uuid4())
    structlog.contextvars.bind_contextvars(correlation_id=cid)
    return cid


def clear_correlation_id() -> None:
    """Clear correlation ID from the current context."""
    structlog.contextvars.unbind_contextvars("correlation_id")
