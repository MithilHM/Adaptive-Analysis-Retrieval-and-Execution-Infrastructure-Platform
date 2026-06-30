import logging
import os
import sys
from contextvars import ContextVar
from typing import Any, Dict, Optional
import structlog
from opentelemetry import trace

# ContextVar for storing request-specific metadata
request_context: ContextVar[Dict[str, Any]] = ContextVar("request_context", default={})

def set_request_context(request_id: Optional[str] = None, user_id: Optional[str] = None, query_id: Optional[str] = None) -> None:
    ctx = request_context.get().copy()
    if request_id:
        ctx["request_id"] = request_id
    if user_id:
        ctx["user_id"] = user_id
    if query_id:
        ctx["query_id"] = query_id
    request_context.set(ctx)

def clear_request_context() -> None:
    request_context.set({})

def add_context_vars(logger: Any, method_name: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
    # Inject values from the ContextVar
    ctx = request_context.get()
    for k, v in ctx.items():
        event_dict[k] = v
    return event_dict

def add_otel_trace_id(logger: Any, method_name: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
    # Extract trace id from active span if present
    span = trace.get_current_span()
    if span and span.get_span_context().is_valid:
        trace_id = span.get_span_context().trace_id
        event_dict["trace_id"] = format(trace_id, "032x")
    return event_dict

def configure_logging(service_name: str, log_level: str = "INFO", json_output: Optional[bool] = None) -> None:
    if json_output is None:
        json_output = os.getenv("DEV_MODE", "true").lower() != "true"

    level = getattr(logging, log_level.upper(), logging.INFO)

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        add_context_vars,
        add_otel_trace_id,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if json_output:
        processors = shared_processors + [
            # Add service name for prod identification
            lambda _, __, event_dict: {**event_dict, "service_name": service_name},
            structlog.processors.JSONRenderer(),
        ]
    else:
        processors = shared_processors + [
            lambda _, __, event_dict: {**event_dict, "service_name": service_name},
            structlog.dev.ConsoleRenderer(colors=True),
        ]

    structlog.configure(
        processors=processors,
        logger_factory=structlog.PrintLoggerFactory(),
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )

def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
