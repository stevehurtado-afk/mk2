"""Persistent session/memory factories and async background memory consolidation."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mk2_coach.config import AppConfig, load_config
from mk2_coach.observability import emit_structured_event, trace_span
from mk2_coach.pii import get_pii_redactor
from mk2_coach.secrets import resolve_session_db_url

try:
    from google.adk.memory import VertexAiMemoryBankService
    from google.adk.sessions import DatabaseSessionService, VertexAiSessionService
except ImportError:  # pragma: no cover - offline unit test fallback
    VertexAiMemoryBankService = None  # type: ignore[assignment]
    DatabaseSessionService = None  # type: ignore[assignment]
    VertexAiSessionService = None  # type: ignore[assignment]

logger = logging.getLogger("mk2_coach.memory")

# Keep references to active background memory tasks so Python GC never cancels them prematurely.
_BACKGROUND_MEMORY_TASKS: set[asyncio.Task[Any]] = set()


class LocalPersistentMemoryService:
    """SQLite-backed long-term memory fallback for local runs without Vertex AI Memory Bank.

    Persists PII-scrubbed session highlights (favorite fighter, preferred controller,
    practiced matchups) across process restarts.
    """

    def __init__(self, db_path: str) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with contextlib.closing(sqlite3.connect(self._db_path)) as conn:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS player_memories (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        app_name TEXT NOT NULL,
                        user_id TEXT NOT NULL,
                        session_id TEXT NOT NULL,
                        summary_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )

    async def add_session_to_memory(self, session: Any) -> None:
        """Persist a scrubbed snapshot of session state and recent highlights off the request path."""
        redactor = get_pii_redactor()
        app_name = str(getattr(session, "app_name", "mk2_kombat_coach"))
        user_id = str(getattr(session, "user_id", "local_player"))
        session_id = str(getattr(session, "id", "unknown"))
        raw_state = dict(getattr(session, "state", {}) or {})
        scrubbed_state = redactor.redact_payload(raw_state)

        summary = {
            "favorite_fighter": scrubbed_state.get("favorite_fighter"),
            "preferred_platform": scrubbed_state.get("preferred_platform"),
            "practice_notes": scrubbed_state.get("practice_notes"),
            "last_matchup": scrubbed_state.get("last_matchup"),
        }

        def _write() -> None:
            with contextlib.closing(sqlite3.connect(self._db_path)) as conn:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO player_memories (app_name, user_id, session_id, summary_json, updated_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            app_name,
                            user_id,
                            session_id,
                            json.dumps(summary),
                            datetime.now(timezone.utc).isoformat(),
                        ),
                    )

        await asyncio.to_thread(_write)

    async def search_memory(
        self,
        *,
        app_name: str,
        user_id: str,
        query: str,
    ) -> dict[str, Any]:
        """Retrieve matching persisted memories for a user across prior sessions."""

        def _read() -> list[dict[str, Any]]:
            with contextlib.closing(sqlite3.connect(self._db_path)) as conn:
                rows = conn.execute(
                    """
                    SELECT session_id, summary_json, updated_at
                    FROM player_memories
                    WHERE app_name = ? AND user_id = ?
                    ORDER BY id DESC
                    LIMIT 10
                    """,
                    (app_name, user_id),
                ).fetchall()
            results = []
            needle = query.strip().lower()
            for session_id, summary_json, updated_at in rows:
                parsed = json.loads(summary_json)
                if not needle or needle in summary_json.lower():
                    results.append(
                        {
                            "session_id": session_id,
                            "summary": parsed,
                            "updated_at": updated_at,
                        }
                    )
            return results

        memories = await asyncio.to_thread(_read)
        return {"memories": memories}


def build_session_service(config: AppConfig | None = None) -> Any:
    """Create the configured persistent ADK SessionService.

    Uses VertexAiSessionService when deployed on Vertex AI Agent Engine,
    otherwise DatabaseSessionService backed by Cloud SQL / PostgreSQL or local SQLite.
    """
    cfg = config or load_config()
    if cfg.agent_engine_id and cfg.gcp_project and VertexAiSessionService is not None:
        return VertexAiSessionService(
            project=cfg.gcp_project,
            location=cfg.gcp_location,
            agent_engine_id=cfg.agent_engine_id,
        )

    db_url = resolve_session_db_url(cfg)
    if db_url.startswith("sqlite"):
        sqlite_path = db_url.split("///", maxsplit=1)[-1]
        if sqlite_path and sqlite_path != ":memory:":
            Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)
    if DatabaseSessionService is None:
        raise RuntimeError("google-adk is required to instantiate DatabaseSessionService.")
    return DatabaseSessionService(db_url=db_url)


def build_memory_service(config: AppConfig | None = None) -> Any:
    """Create the configured persistent ADK MemoryService.

    Uses VertexAiMemoryBankService when Agent Engine is configured; falls back
    to LocalPersistentMemoryService (SQLite) for local persistence.
    """
    cfg = config or load_config()
    if cfg.agent_engine_id and cfg.gcp_project and VertexAiMemoryBankService is not None:
        return VertexAiMemoryBankService(
            project=cfg.gcp_project,
            location=cfg.gcp_location,
            agent_engine_id=cfg.agent_engine_id,
        )
    return LocalPersistentMemoryService(db_path=cfg.memory_db_path)


async def _consolidate_session_memory_background(
    memory_service: Any,
    session: Any,
) -> None:
    """Scrub PII and consolidate session history into long-term memory asynchronously."""
    with trace_span("mk2.memory_consolidation", {"session_id": getattr(session, "id", "unknown")}):
        try:
            redactor = get_pii_redactor()
            state = getattr(session, "state", None)
            if isinstance(state, dict):
                for key in list(state.keys()):
                    state[key] = redactor.redact_payload(state[key])

            await memory_service.add_session_to_memory(session)
            emit_structured_event(
                logger,
                logging.INFO,
                event_type="ASYNC_MEMORY_CONSOLIDATED",
                message="Completed background session memory consolidation",
                session_id=str(getattr(session, "id", "unknown")),
            )
        except Exception as exc:
            emit_structured_event(
                logger,
                logging.WARNING,
                event_type="ASYNC_MEMORY_CONSOLIDATION_FAILED",
                message="Background memory consolidation encountered an error",
                error_type=type(exc).__name__,
                session_id=str(getattr(session, "id", "unknown")),
            )


async def schedule_async_memory_consolidation(callback_context: Any) -> None:
    """ADK after_agent_callback scheduling memory consolidation off the request path.

    Spawns a non-blocking `asyncio.create_task(...)` so the player receives their
    move list or strategy response immediately without waiting for memory writes.
    """
    invocation_ctx = getattr(callback_context, "_invocation_context", None)
    memory_service = getattr(invocation_ctx, "memory_service", None)
    session = getattr(invocation_ctx, "session", None)
    if memory_service is None or session is None:
        return

    task = asyncio.create_task(
        _consolidate_session_memory_background(memory_service=memory_service, session=session)
    )
    _BACKGROUND_MEMORY_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_MEMORY_TASKS.discard)
    emit_structured_event(
        logger,
        logging.INFO,
        event_type="ASYNC_MEMORY_SCHEDULED",
        message="Scheduled non-blocking background memory consolidation task",
        session_id=str(getattr(session, "id", "unknown")),
    )
