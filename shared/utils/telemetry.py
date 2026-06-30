import os
import functools
from typing import Any, Dict, Optional
from opentelemetry import trace
from opentelemetry.trace import Tracer, Span
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
# Note: the OTLP exporter (opentelemetry-exporter-otlp) is imported lazily inside
# setup_telemetry so services that don't ship that package (and run with export
# disabled) don't fail at import time.

_tracer_provider: Optional[TracerProvider] = None

def setup_telemetry(service_name: str, service_version: str = "2.0.0") -> None:
    global _tracer_provider
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger:4317")
    env = os.getenv("DEV_MODE", "true")
    deployment_env = "development" if env.lower() == "true" else "production"

    resource = Resource.create({
        "service.name": service_name,
        "service.version": service_version,
        "deployment.environment": deployment_env
    })

    provider = TracerProvider(resource=resource)
    # An empty endpoint disables span export entirely (no-op tracing). This lets us
    # drop the Jaeger container without the OTLP exporter spamming connection errors.
    if endpoint and endpoint.strip():
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            otlp_exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
            processor = BatchSpanProcessor(otlp_exporter)
            provider.add_span_processor(processor)
        except Exception as e:
            print(f"Failed to initialize OTLP Span Exporter: {e}. Falling back to console tracer.")
            # Fall back to no-op or console processor if Jaeger is missing

    trace.set_tracer_provider(provider)
    _tracer_provider = provider

def get_tracer(name: str) -> Tracer:
    return trace.get_tracer(name)

def trace_async(span_name: str, attributes: Optional[Dict[str, Any]] = None):
    """Decorator to trace an async function call."""
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            tracer = get_tracer(func.__module__)
            with tracer.start_as_current_span(span_name) as span:
                if attributes:
                    for k, v in attributes.items():
                        span.set_attribute(k, v)
                try:
                    result = await func(*args, **kwargs)
                    return result
                except Exception as e:
                    span.record_exception(e)
                    span.set_status(trace.status.Status(trace.status.StatusCode.ERROR, str(e)))
                    raise e
        return wrapper
    return decorator

def add_span_attributes(attributes: Dict[str, Any]) -> None:
    span = trace.get_current_span()
    if span and span.is_recording():
        for k, v in attributes.items():
            span.set_attribute(k, v)

def record_exception(exc: Exception, attributes: Optional[Dict[str, Any]] = None) -> None:
    span = trace.get_current_span()
    if span and span.is_recording():
        span.record_exception(exc)
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(f"exception.{k}", v)
        span.set_status(trace.status.Status(trace.status.StatusCode.ERROR, str(exc)))
