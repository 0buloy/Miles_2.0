"""OpenTelemetry to Application Insights, with Foundry tracing on the same correlation ID (FR-PLT-013).

Logged: tool, project, caller object ID, role, outcome, latency, tokens.
Never logged: message, email or document text.
"""

from __future__ import annotations

import logging

_BODY_KEYS = {"text", "body", "content", "excerpt", "user_text", "arguments"}


class DropBodies(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        for key in _BODY_KEYS:
            if hasattr(record, key):
                setattr(record, key, "[omitted]")
        return True


def setup(connection_string: str | None, agent_spans: bool = True) -> None:
    """`agent_spans=False` for the site-grant service, which runs no agent."""
    if connection_string:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=connection_string)
    else:
        logging.basicConfig(level=logging.INFO)
    if agent_spans:
        # Agent Framework spans (agent run, model call, each tool call) go to the same exporter.
        # Message text stays out of traces (FR-PLT-013): sensitive data off, whatever the env says.
        from agent_framework.observability import enable_instrumentation

        enable_instrumentation(enable_sensitive_data=False)
    # Filters on a logger don't apply to records from child loggers; filters on handlers do.
    for handler in logging.getLogger().handlers:
        handler.addFilter(DropBodies())
