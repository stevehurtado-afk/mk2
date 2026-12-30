"""Active PII redaction using Google Cloud DLP (SDP) with local fallback scrubbing."""

from __future__ import annotations

import logging
import re
from typing import Any

from mk2_coach.config import AppConfig, load_config

try:
    from google.cloud import dlp_v2
except ImportError:  # pragma: no cover - optional in offline unit test environments
    dlp_v2 = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

_PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "API_KEY",
        re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z]{16,}|ghp_[0-9A-Za-z]{20,})\b"),
        "[REDACTED_SECRET]",
    ),
    (
        "BEARER_TOKEN",
        re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*\b", re.IGNORECASE),
        "Bearer [REDACTED_TOKEN]",
    ),
    (
        "EMAIL_ADDRESS",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "US_SOCIAL_SECURITY_NUMBER",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "CREDIT_CARD_NUMBER",
        re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
        "[REDACTED_CARD]",
    ),
    (
        "PHONE_NUMBER",
        re.compile(
            r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\w)"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        "IP_ADDRESS",
        re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
        "[REDACTED_IP]",
    ),
]

_CLOUD_DLP_INFO_TYPES = [
    {"name": "EMAIL_ADDRESS"},
    {"name": "PHONE_NUMBER"},
    {"name": "US_SOCIAL_SECURITY_NUMBER"},
    {"name": "CREDIT_CARD_NUMBER"},
    {"name": "IP_ADDRESS"},
    {"name": "PERSON_NAME"},
]


class PiiRedactor:
    """Scrubs sensitive PII and secrets before logging, LLM calls, or memory persistence.

    When `ENABLE_CLOUD_DLP=true` and `GOOGLE_CLOUD_PROJECT` is set, delegates primary
    de-identification to Google Cloud Sensitive Data Protection (`dlp_v2.deidentify_content`)
    and always runs deterministic regex scrubbing as a defense-in-depth pass.
    """

    def __init__(self, config: AppConfig | None = None) -> None:
        self._config = config or load_config()
        self._dlp_client: Any = None
        if (
            self._config.enable_cloud_dlp
            and self._config.gcp_project
            and dlp_v2 is not None
        ):
            try:
                self._dlp_client = dlp_v2.DlpServiceClient()
            except Exception as exc:  # pragma: no cover - credential/network dependent
                logger.warning(
                    "Cloud DLP client initialization failed; falling back to local redactor: %s",
                    exc,
                )

    def redact_text(self, text: str) -> str:
        """Return text with PII and credentials replaced by typed placeholders."""
        if not text:
            return text

        redacted = text
        if self._dlp_client is not None and self._config.gcp_project:
            try:
                parent = f"projects/{self._config.gcp_project}/locations/{self._config.gcp_location}"
                response = self._dlp_client.deidentify_content(
                    request={
                        "parent": parent,
                        "inspect_config": {"info_types": _CLOUD_DLP_INFO_TYPES},
                        "deidentify_config": {
                            "info_type_transformations": {
                                "transformations": [
                                    {
                                        "primitive_transformation": {
                                            "replace_with_info_type_config": {}
                                        }
                                    }
                                ]
                            }
                        },
                        "item": {"value": redacted},
                    }
                )
                redacted = response.item.value
            except Exception as exc:  # pragma: no cover - network dependent
                logger.warning("Cloud DLP deidentify_content failed; using local pass: %s", exc)

        for _, pattern, replacement in _PII_PATTERNS:
            redacted = pattern.sub(replacement, redacted)

        return redacted

    def redact_payload(self, value: Any) -> Any:
        """Recursively scrub strings inside nested dicts, lists, and tuples."""
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, dict):
            return {str(k): self.redact_payload(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact_payload(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.redact_payload(item) for item in value)
        return value


_DEFAULT_REDACTOR: PiiRedactor | None = None


def get_pii_redactor(config: AppConfig | None = None) -> PiiRedactor:
    """Return the shared PiiRedactor instance."""
    global _DEFAULT_REDACTOR
    if config is not None:
        return PiiRedactor(config=config)
    if _DEFAULT_REDACTOR is None:
        _DEFAULT_REDACTOR = PiiRedactor()
    return _DEFAULT_REDACTOR
