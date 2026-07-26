"""Opt-in, PII-redacted LangSmith tracing for support-agent runs."""

from __future__ import annotations

from contextlib import AbstractContextManager, nullcontext
import re
from typing import Any

from langsmith import Client, tracing_context

from customer_support_agent.core.settings import Settings


_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]\d{4}(?!\w)"
)
_CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,16}\b")


def redact_sensitive_values(value: Any) -> Any:
    """Redact common PII recursively before it is sent to LangSmith.

    This is a defence-in-depth measure, not a substitute for a formal DLP
    program. The customer-facing application still receives the original text.
    """
    if isinstance(value, dict):
        return {key: redact_sensitive_values(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_sensitive_values(item) for item in value]
    if not isinstance(value, str):
        return value

    redacted = _EMAIL_PATTERN.sub("<redacted-email>", value)
    # Redact cards before phones because formatted card numbers can otherwise
    # match permissive phone-number patterns.
    redacted = _CARD_PATTERN.sub("<redacted-card>", redacted)
    return _PHONE_PATTERN.sub("<redacted-phone>", redacted)


class LangSmithTracing:
    """Creates a scoped tracing context only when tracing is configured."""

    def __init__(self, settings: Settings):
        self._enabled = bool(settings.langsmith_tracing and settings.langsmith_api_key)
        self._project = settings.langsmith_project
        self._client: Client | None = None

        if self._enabled:
            self._client = Client(
                api_key=settings.langsmith_api_key,
                api_url=settings.langsmith_endpoint,
                workspace_id=settings.langsmith_workspace_id or None,
                hide_inputs=redact_sensitive_values,
                hide_outputs=redact_sensitive_values,
            )

    @property
    def enabled(self) -> bool:
        return self._enabled

    def context(
        self,
        ticket_id: int | None,
        priority: str | None,
    ) -> AbstractContextManager[None]:
        if not self._enabled or self._client is None:
            return nullcontext()

        metadata = {
            "ticket_id": ticket_id,
            "ticket_priority": priority or "unknown",
            "application": "support-copilot",
        }
        return tracing_context(
            enabled=True,
            client=self._client,
            project_name=self._project,
            tags=["support-copilot", "draft-generation"],
            metadata=metadata,
        )
