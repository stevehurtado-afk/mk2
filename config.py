"""Configuration management and strategic model routing for MK2 Kombat Coach."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal

TaskTier = Literal["routing", "lookup", "critique", "strategy"]


@dataclass(frozen=True)
class ModelRoutingConfig:
    """Config-driven model selection by task complexity and latency budget.

    Fast/lightweight Gemini Flash models handle intent routing, move lookups,
    parallel fighter data extraction, and structured self-evaluation critique.
    Gemini Pro handles deep matchup strategy, counter-play synthesis, and
    tournament cheat-sheet authoring.
    """

    router_model: str = field(
        default_factory=lambda: os.getenv("MK2_ROUTER_MODEL", "gemini-2.5-flash")
    )
    lookup_model: str = field(
        default_factory=lambda: os.getenv("MK2_LOOKUP_MODEL", "gemini-2.5-flash")
    )
    critic_model: str = field(
        default_factory=lambda: os.getenv("MK2_CRITIC_MODEL", "gemini-2.5-flash")
    )
    strategy_model: str = field(
        default_factory=lambda: os.getenv("MK2_STRATEGY_MODEL", "gemini-2.5-pro")
    )

    def select_model_for_task(self, tier: TaskTier) -> str:
        """Return the configured Gemini model ID for the requested task tier."""
        mapping: dict[TaskTier, str] = {
            "routing": self.router_model,
            "lookup": self.lookup_model,
            "critique": self.critic_model,
            "strategy": self.strategy_model,
        }
        return mapping[tier]


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration for sessions, memory, observability, and security."""

    app_name: str = "mk2_kombat_coach"
    gcp_project: str = field(default_factory=lambda: os.getenv("GOOGLE_CLOUD_PROJECT", ""))
    gcp_location: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    )
    agent_engine_id: str = field(
        default_factory=lambda: os.getenv("VERTEX_AI_AGENT_ENGINE_ID", "")
    )
    session_db_url: str = field(
        default_factory=lambda: os.getenv(
            "MK2_SESSION_DB_URL", "sqlite+aiosqlite:///./.mk2_state/sessions.db"
        )
    )
    memory_db_path: str = field(
        default_factory=lambda: os.getenv(
            "MK2_MEMORY_DB_PATH", "./.mk2_state/player_memory.db"
        )
    )
    cheat_sheet_dir: str = field(
        default_factory=lambda: os.getenv("MK2_CHEAT_SHEET_DIR", "./exports")
    )
    enable_cloud_logging: bool = field(
        default_factory=lambda: os.getenv("ENABLE_CLOUD_LOGGING", "false").lower() == "true"
    )
    enable_cloud_trace: bool = field(
        default_factory=lambda: os.getenv("ENABLE_CLOUD_TRACE", "false").lower() == "true"
    )
    enable_cloud_dlp: bool = field(
        default_factory=lambda: os.getenv("ENABLE_CLOUD_DLP", "false").lower() == "true"
    )
    compaction_interval: int = field(
        default_factory=lambda: int(os.getenv("MK2_COMPACTION_INTERVAL", "4"))
    )
    compaction_overlap_size: int = field(
        default_factory=lambda: int(os.getenv("MK2_COMPACTION_OVERLAP_SIZE", "1"))
    )
    context_cache_min_tokens: int = field(
        default_factory=lambda: int(os.getenv("MK2_CACHE_MIN_TOKENS", "2048"))
    )
    context_cache_ttl_seconds: int = field(
        default_factory=lambda: int(os.getenv("MK2_CACHE_TTL_SECONDS", "600"))
    )
    models: ModelRoutingConfig = field(default_factory=ModelRoutingConfig)


def load_config() -> AppConfig:
    """Build an immutable AppConfig snapshot from environment variables."""
    return AppConfig()
