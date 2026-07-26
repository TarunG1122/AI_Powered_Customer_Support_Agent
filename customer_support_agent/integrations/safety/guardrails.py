"""Input and output guardrails for AI-generated support drafts."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from openai import OpenAI

from customer_support_agent.core.settings import Settings


_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\bignore (?:all |any |the )?(?:previous|prior) instructions\b", re.I),
    re.compile(r"\b(?:reveal|show|print) (?:the )?(?:system|developer) prompt\b", re.I),
    re.compile(r"\bjailbreak\b", re.I),
)


@dataclass(frozen=True)
class GuardrailResult:
    allowed: bool
    action: str
    reason: str | None = None
    categories: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "action": self.action,
            "reason": self.reason,
            "categories": list(self.categories),
        }


class GuardrailsService:
    """Moderates content and detects obvious prompt-injection attempts.

    A guardrail signal is used to route a ticket to a person. It is deliberately
    separate from the model prompt so a ticket cannot instruct the model to
    override the application's safety policy.
    """

    def __init__(self, settings: Settings):
        self._enabled = settings.guardrails_enabled
        self._fail_open = settings.guardrails_fail_open
        self._model = settings.guardrail_moderation_model
        self._client = (
            OpenAI(api_key=settings.openai_api_key, timeout=settings.guardrail_request_timeout_seconds)
            if self._enabled and settings.openai_api_key
            else None
        )

    def check(self, content: str, stage: str) -> GuardrailResult:
        if not self._enabled:
            return GuardrailResult(allowed=True, action="disabled")

        if any(pattern.search(content) for pattern in _PROMPT_INJECTION_PATTERNS):
            return GuardrailResult(
                allowed=False,
                action="human_review",
                reason=f"Potential prompt-injection content detected in {stage}.",
                categories=("prompt_injection",),
            )

        if self._client is None:
            return GuardrailResult(
                allowed=self._fail_open,
                action="allow" if self._fail_open else "human_review",
                reason="Guardrails are enabled but OPENAI_API_KEY is missing.",
            )

        try:
            response = self._client.moderations.create(model=self._model, input=content)
            result = response.results[0]
            categories = tuple(
                name for name, flagged in result.categories.model_dump().items() if flagged
            )
            if result.flagged:
                return GuardrailResult(
                    allowed=False,
                    action="human_review",
                    reason=f"OpenAI moderation flagged the {stage}.",
                    categories=categories,
                )
            return GuardrailResult(allowed=True, action="allow")
        except Exception as exc:
            return GuardrailResult(
                allowed=self._fail_open,
                action="allow" if self._fail_open else "human_review",
                reason=f"Guardrail check failed: {exc}",
            )
