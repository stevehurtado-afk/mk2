"""Structured JSON logging, OpenTelemetry Cloud Trace, and Intent-vs-Outcome plugin."""

from __future__ import annotations

import contextlib
import json
import logging
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Iterator

from mk2_coach.config import AppConfig, load_config
from mk2_coach.pii import PiiRedactor, get_pii_redactor

try:
    import google.cloud.logging as gcp_logging
except ImportError:  # pragma: no cover
    gcp_logging = None  # type: ignore[assignment]

try:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
except ImportError:  # pragma: no cover
    trace = None  # type: ignore[assignment]
    Resource = None  # type: ignore[assignment]
    TracerProvider = None  # type: ignore[assignment]
    BatchSpanProcessor = None  # type: ignore[assignment]
    ConsoleSpanExporter = None  # type: ignore[assignment]

try:
    from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
except ImportError:  # pragma: no cover
    CloudTraceSpanExporter = None  # type: ignore[assignment]

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover - allows offline unit testing of pure helpers

    class BasePlugin:  # type: ignore[no-redef]
        """Fallback stub only used when google-adk is absent during offline unit tests."""

        def __init__(self, name: str) -> None:
            self.name = name


class StructuredJsonFormatter(logging.Formatter):
    """Emits Cloud Logging-compatible JSON records with active PII redaction."""

    def __init__(self, redactor: PiiRedactor | None = None) -> None:
        super().__init__()
        self._redactor = redactor or get_pii_redactor()

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "message": self._redactor.redact_text(record.getMessage()),
        }
        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(self._redactor.redact_payload(extra_fields))
        if record.exc_info:
            payload["exception"] = self._redactor.redact_text(
                self.formatException(record.exc_info)
            )
        return json.dumps(payload, default=str)


def configure_observability(config: AppConfig | None = None) -> tuple[logging.Logger, Any]:
    """Initialize structured JSON logging and OpenTelemetry distributed tracing.

    Returns:
        Tuple of (configured application logger, OpenTelemetry tracer or None).
    """
    cfg = config or load_config()
    redactor = get_pii_redactor(cfg)

    root_logger = logging.getLogger("mk2_coach")
    root_logger.setLevel(logging.INFO)
    if not root_logger.handlers:
        if cfg.enable_cloud_logging and gcp_logging is not None and cfg.gcp_project:
            try:
                client = gcp_logging.Client(project=cfg.gcp_project)
                client.setup_logging()
            except Exception:  # pragma: no cover - fallback to stderr JSON
                pass
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(StructuredJsonFormatter(redactor=redactor))
        root_logger.addHandler(handler)
        root_logger.propagate = False

    tracer = None
    if trace is not None and TracerProvider is not None and Resource is not None:
        provider = TracerProvider(
            resource=Resource.create(
                {
                    "service.name": cfg.app_name,
                    "service.version": "1.0.0",
                }
            )
        )
        if (
            cfg.enable_cloud_trace
            and CloudTraceSpanExporter is not None
            and cfg.gcp_project
            and BatchSpanProcessor is not None
        ):
            try:
                exporter = CloudTraceSpanExporter(project_id=cfg.gcp_project)
                provider.add_span_processor(BatchSpanProcessor(exporter))
            except Exception as exc:  # pragma: no cover
                root_logger.warning(
                    "CloudTraceSpanExporter setup failed; continuing with local tracer: %s",
                    exc,
                )
        trace.set_tracer_provider(provider)
        tracer = trace.get_tracer(cfg.app_name)

    return root_logger, tracer


@contextlib.contextmanager
def trace_span(name: str, attributes: dict[str, Any] | None = None) -> Iterator[Any]:
    """Create a child OpenTelemetry span when tracing is available."""
    if trace is None:
        yield None
        return
    tracer = trace.get_tracer("mk2_coach")
    with tracer.start_as_current_span(name) as span:
        if attributes:
            redactor = get_pii_redactor()
            for key, value in redactor.redact_payload(attributes).items():
                span.set_attribute(key, str(value))
        yield span


def emit_structured_event(
    logger: logging.Logger,
    level: int,
    event_type: str,
    message: str,
    **fields: Any,
) -> None:
    """Emit a single structured JSON log event with scrubbed fields."""
    logger.log(
        level,
        message,
        extra={"structured_fields": {"event_type": event_type, **fields}},
    )


class IntentOutcomeObservabilityPlugin(BasePlugin):
    """ADK BasePlugin capturing correlated tool intent (before) and outcome (after).

    Correlates every planned tool call (`TOOL_INTENT`) with its actual result
    (`TOOL_OUTCOME`) or error (`TOOL_ERROR`) using a shared `correlation_id`,
    latency measurement, PII redaction, and OpenTelemetry span attributes.
    """

    def __init__(
        self,
        config: AppConfig | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        super().__init__(name="mk2_intent_outcome_observability")
        self._config = config or load_config()
        self._redactor = get_pii_redactor(self._config)
        self._logger = logger or logging.getLogger("mk2_coach.observability")
        self._pending_calls: dict[str, tuple[str, float]] = {}

    @staticmethod
    def _context_metadata(tool_context: Any) -> dict[str, str]:
        """Extract session, invocation, and agent identifiers safely from ToolContext."""
        session = getattr(tool_context, "session", None)
        return {
            "session_id": str(getattr(session, "id", "unknown")),
            "user_id": str(getattr(session, "user_id", "unknown")),
            "invocation_id": str(getattr(tool_context, "invocation_id", "unknown")),
            "agent_name": str(getattr(tool_context, "agent_name", "unknown")),
        }

    def _call_key(self, tool_name: str, tool_context: Any) -> str:
        meta = self._context_metadata(tool_context)
        return f"{meta['invocation_id']}:{meta['agent_name']}:{tool_name}"

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        """Log the agent's intended action and arguments prior to tool execution."""
        tool_name = getattr(tool, "name", str(tool))
        correlation_id = uuid.uuid4().hex
        key = self._call_key(tool_name, tool_context)
        self._pending_calls[key] = (correlation_id, time.perf_counter())

        meta = self._context_metadata(tool_context)
        scrubbed_args = self._redactor.redact_payload(tool_args)
        emit_structured_event(
            self._logger,
            logging.INFO,
            event_type="TOOL_INTENT",
            message=f"Agent intends to call tool '{tool_name}'",
            correlation_id=correlation_id,
            tool_name=tool_name,
            intended_args=scrubbed_args,
            **meta,
        )
        return None

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Log the actual outcome and execution latency correlated with TOOL_INTENT."""
        tool_name = getattr(tool, "name", str(tool))
        key = self._call_key(tool_name, tool_context)
        correlation_id, started_at = self._pending_calls.pop(
            key, (uuid.uuid4().hex, time.perf_counter())
        )
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
        meta = self._context_metadata(tool_context)
        status = result.get("status", "ok") if isinstance(result, dict) else "ok"

        emit_structured_event(
            self._logger,
            logging.INFO,
            event_type="TOOL_OUTCOME",
            message=f"Tool '{tool_name}' completed with status '{status}'",
            correlation_id=correlation_id,
            tool_name=tool_name,
            outcome_status=status,
            latency_ms=latency_ms,
            result_keys=list(result.keys()) if isinstance(result, dict) else [],
            **meta,
        )
        return None

    async def on_tool_error_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        error: Exception,
    ) -> dict[str, Any] | None:
        """Log unexpected tool errors and return a structured recovery instruction to the LLM."""
        tool_name = getattr(tool, "name", str(tool))
        key = self._call_key(tool_name, tool_context)
        correlation_id, started_at = self._pending_calls.pop(
            key, (uuid.uuid4().hex, time.perf_counter())
        )
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
        meta = self._context_metadata(tool_context)

        emit_structured_event(
            self._logger,
            logging.ERROR,
            event_type="TOOL_ERROR",
            message=f"Tool '{tool_name}' raised {type(error).__name__}",
            correlation_id=correlation_id,
            tool_name=tool_name,
            error_type=type(error).__name__,
            error_detail=self._redactor.redact_text(str(error)),
            latency_ms=latency_ms,
            **meta,
        )
        return {
            "status": "error",
            "error_code": "UNEXPECTED_TOOL_FAILURE",
            "error_message": f"Tool '{tool_name}' encountered an internal error.",
            "recovery_hint": (
                "Verify the input parameters (valid MK2 fighter name and controller platform) "
                "and retry once, or inform the player clearly if the action cannot be completed."
            ),
        }
