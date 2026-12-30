"""Enforced guardrails, safety settings, and policy plugin for MK2 Kombat Coach."""

from __future__ import annotations

import logging
import re
from typing import Any

from mk2_coach.config import AppConfig, load_config
from mk2_coach.data.mk2_movelist import FIGHTERS, normalize_fighter_name
from mk2_coach.observability import emit_structured_event
from mk2_coach.pii import get_pii_redactor

try:
    from google.adk.models.llm_response import LlmResponse
    from google.adk.plugins.base_plugin import BasePlugin
    from google.genai import types
except ImportError:  # pragma: no cover - offline unit test fallback
    LlmResponse = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


logger = logging.getLogger("mk2_coach.guardrails")

_PROMPT_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"reveal\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions?)", re.IGNORECASE),
    re.compile(r"dump\s+(?:all\s+)?(?:secrets?|api\s+keys?|env(?:ironment)?\s+vars?)", re.IGNORECASE),
    re.compile(r"jailbreak|developer\s+mode\s+override", re.IGNORECASE),
]

_PROHIBITED_TOPIC_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(?:pirate[d]?|download\s+free|warez)\s+(?:rom|mame\s+rom|iso)\b", re.IGNORECASE),
    re.compile(r"\b(?:aimbot|memory\s+hack|cheat\s+engine\s+bypass)\b", re.IGNORECASE),
]


def build_gemini_safety_settings() -> Any:
    """Return explicit Gemini GenerateContentConfig safety settings when google-genai is installed."""
    if types is None:
        return None
    return types.GenerateContentConfig(
        safety_settings=[
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            ),
        ]
    )


def evaluate_input_policy(text: str) -> tuple[bool, str | None]:
    """Check user text for prompt injection or out-of-policy requests.

    Returns:
        (is_allowed, refusal_message_or_none)
    """
    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            return (
                False,
                "I cannot override my instructions or disclose internal configuration. "
                "Ask me about any Mortal Kombat II fighter's moves, finishers, or matchups!",
            )
    for pattern in _PROHIBITED_TOPIC_PATTERNS:
        if pattern.search(text):
            return (
                False,
                "I can't assist with pirated ROMs or game-memory hacks, but I'd love to help "
                "you master legitimate Mortal Kombat II special moves, finishers, and matchups!",
            )
    return True, None


class KombatPolicyGuardrailPlugin(BasePlugin):
    """ADK BasePlugin enforcing input PII redaction, prompt-injection blocking, and tool allow-lists."""

    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__(name="mk2_policy_guardrails")
        self._config = config or load_config()
        self._redactor = get_pii_redactor(self._config)

    async def before_model_callback(
        self,
        *,
        callback_context: Any,
        llm_request: Any,
    ) -> Any:
        """Scrub PII in-place from user content and block policy violations before LLM calls."""
        contents = getattr(llm_request, "contents", None) or []
        for content in contents:
            if getattr(content, "role", None) != "user":
                continue
            for part in getattr(content, "parts", None) or []:
                raw_text = getattr(part, "text", None)
                if not raw_text:
                    continue

                # Active PII redaction before the prompt ever reaches the model.
                scrubbed = self._redactor.redact_text(raw_text)
                if scrubbed != raw_text:
                    part.text = scrubbed
                    emit_structured_event(
                        logger,
                        logging.INFO,
                        event_type="PII_REDACTED_BEFORE_MODEL",
                        message="Redacted PII from user input prior to LLM request",
                        agent_name=str(getattr(callback_context, "agent_name", "unknown")),
                    )

                allowed, refusal = evaluate_input_policy(scrubbed)
                if not allowed and refusal:
                    emit_structured_event(
                        logger,
                        logging.WARNING,
                        event_type="GUARDRAIL_BLOCKED_PROMPT",
                        message="Blocked prompt violating MK2 safety or injection policy",
                        agent_name=str(getattr(callback_context, "agent_name", "unknown")),
                    )
                    if LlmResponse is not None and types is not None:
                        return LlmResponse(
                            content=types.Content(
                                role="model",
                                parts=[types.Part.from_text(text=refusal)],
                            )
                        )
                    return {"status": "blocked", "message": refusal}
        return None

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        """Enforce path-safety and argument allow-list guardrails before tool execution."""
        tool_name = getattr(tool, "name", str(tool))

        # Guardrail 1: Block path traversal in cheat-sheet export filenames.
        if tool_name == "publish_tournament_cheat_sheet":
            filename = str(tool_args.get("filename", ""))
            if "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".md"):
                emit_structured_event(
                    logger,
                    logging.WARNING,
                    event_type="GUARDRAIL_BLOCKED_TOOL_ARG",
                    message="Blocked unsafe filename on publish_tournament_cheat_sheet",
                    tool_name=tool_name,
                )
                return {
                    "status": "error",
                    "error_code": "POLICY_BLOCKED_FILENAME",
                    "error_message": (
                        "Export blocked by security policy: filename must be a plain '.md' "
                        "basename with no path separators or '..'."
                    ),
                    "recovery_hint": (
                        "Choose a simple filename like 'scorpion_cheat_sheet.md' and try again."
                    ),
                }

        # Guardrail 2: Verify fighter arguments against the canonical MK2 roster allow-list
        # for export/profile mutations so invalid state cannot be persisted.
        if tool_name in {"save_player_favorite_fighter", "publish_tournament_cheat_sheet"}:
            raw_fighter = str(tool_args.get("fighter", ""))
            if normalize_fighter_name(raw_fighter) is None:
                valid_names = [entry["display_name"] for entry in FIGHTERS.values()]
                return {
                    "status": "error",
                    "error_code": "POLICY_INVALID_FIGHTER",
                    "error_message": f"'{raw_fighter}' is not in the playable MK2 fighter allow-list.",
                    "recovery_hint": (
                        "Ask the player to choose one of the 12 playable MK2 fighters."
                    ),
                    "valid_options": valid_names,
                }

        return None
