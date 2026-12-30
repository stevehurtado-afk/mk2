"""Multi-agent Mortal Kombat II Kombat Coach wired with ADK App, plugins, and memory."""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.agents.invocation_context import InvocationContext
from google.adk.apps.app import App, EventsCompactionConfig
from google.adk.events import Event, EventActions
from google.adk.plugins.logging_plugin import LoggingPlugin
from google.adk.plugins.reflect_retry_tool_plugin import ReflectAndRetryToolPlugin
from google.adk.runners import Runner
from google.adk.tools import FunctionTool

from mk2_coach.config import AppConfig, load_config
from mk2_coach.guardrails import KombatPolicyGuardrailPlugin, build_gemini_safety_settings
from mk2_coach.memory import (
    build_memory_service,
    build_session_service,
    schedule_async_memory_consolidation,
)
from mk2_coach.observability import (
    IntentOutcomeObservabilityPlugin,
    configure_observability,
    emit_structured_event,
)
from mk2_coach.prompts import (
    COORDINATOR_INSTRUCTION,
    CRITIC_INSTRUCTION,
    GLOBAL_KOMBAT_CONSTITUTION,
    MOVE_LOOKUP_INSTRUCTION,
    OPPONENT_ANALYST_INSTRUCTION,
    PLAYER_ANALYST_INSTRUCTION,
    STRATEGY_COACH_INSTRUCTION,
)
from mk2_coach.schemas import KombatCriticReport
from mk2_coach.tools import (
    compare_fighter_matchup,
    list_mk2_roster,
    lookup_fighter_finishers,
    lookup_fighter_moves,
    publish_tournament_cheat_sheet,
    reset_player_practice_profile,
    save_player_favorite_fighter,
    should_confirm_cheat_sheet_export,
    translate_move_inputs_for_controller,
)

logger = logging.getLogger("mk2_coach.agent")


class CriticApprovalGateAgent(BaseAgent):
    """Deterministic loop-exit gate checking structured `kombat_critic_report` verdicts.

    Keeps `kombat_critic_agent` tool-free so `output_schema=KombatCriticReport` works
    cleanly across ADK versions while cleanly escalating out of the LoopAgent on PASS.
    """

    async def _run_async_impl(
        self,
        ctx: InvocationContext,
    ) -> AsyncGenerator[Event, None]:
        raw_report: Any = ctx.session.state.get("kombat_critic_report")
        approved = False

        if isinstance(raw_report, dict):
            approved = bool(raw_report.get("approved")) or raw_report.get("verdict") == "PASS"
        elif isinstance(raw_report, str):
            try:
                parsed = json.loads(raw_report)
                approved = bool(parsed.get("approved")) or parsed.get("verdict") == "PASS"
            except json.JSONDecodeError:
                approved = '"verdict": "PASS"' in raw_report

        emit_structured_event(
            logger,
            logging.INFO,
            event_type="CRITIC_GATE_DECISION",
            message="Evaluated self-critique approval gate",
            approved=approved,
            session_id=str(getattr(ctx.session, "id", "unknown")),
        )
        yield Event(
            author=self.name,
            actions=EventActions(escalate=approved),
        )


def build_root_agent(config: AppConfig | None = None) -> LlmAgent:
    """Assemble the complete multi-agent MK2 Kombat Coach hierarchy."""
    cfg = config or load_config()
    safety_config = build_gemini_safety_settings()

    # 1. Fast Move & Finisher Lookup Specialist (Flash tier)
    move_lookup_specialist = LlmAgent(
        name="move_lookup_specialist",
        model=cfg.models.select_model_for_task("lookup"),
        description=(
            "Retrieves verified Mortal Kombat II special moves, Fatalities, Friendships, "
            "Babalities, Stage Fatalities, Shang Tsung morphs, roster details, and "
            "controller button translations."
        ),
        instruction=MOVE_LOOKUP_INSTRUCTION,
        tools=[
            list_mk2_roster,
            lookup_fighter_moves,
            lookup_fighter_finishers,
            translate_move_inputs_for_controller,
        ],
        generate_content_config=safety_config,
    )

    # 2. Parallel Fighter Intelligence Stage (Flash tier)
    player_fighter_analyst = LlmAgent(
        name="player_fighter_analyst",
        model=cfg.models.select_model_for_task("lookup"),
        description="Gathers verified special moves and finishers for the player's fighter.",
        instruction=PLAYER_ANALYST_INSTRUCTION,
        tools=[lookup_fighter_moves, lookup_fighter_finishers],
        output_key="player_fighter_intel",
        generate_content_config=safety_config,
    )

    opponent_fighter_analyst = LlmAgent(
        name="opponent_fighter_analyst",
        model=cfg.models.select_model_for_task("lookup"),
        description="Gathers opponent threat moves and head-to-head matchup dynamics.",
        instruction=OPPONENT_ANALYST_INSTRUCTION,
        tools=[compare_fighter_matchup, lookup_fighter_moves],
        output_key="opponent_fighter_intel",
        generate_content_config=safety_config,
    )

    parallel_fighter_intel = ParallelAgent(
        name="parallel_fighter_intel",
        description="Concurrently collects player and opponent MK2 move and matchup data.",
        sub_agents=[player_fighter_analyst, opponent_fighter_analyst],
    )

    # 3. Generator-Critic Strategy Refinement Loop (Pro strategy + Flash structured critic)
    strategy_coach_agent = LlmAgent(
        name="strategy_coach_agent",
        model=cfg.models.select_model_for_task("strategy"),
        description=(
            "Synthesizes matchup gameplans, punishes, finisher setups, and optional "
            "HITL-gated tournament cheat sheets using Gemini Pro."
        ),
        instruction=STRATEGY_COACH_INSTRUCTION,
        tools=[
            FunctionTool(
                func=publish_tournament_cheat_sheet,
                require_confirmation=should_confirm_cheat_sheet_export,
            )
        ],
        output_key="draft_kombat_response",
        generate_content_config=safety_config,
    )

    kombat_critic_agent = LlmAgent(
        name="kombat_critic_agent",
        model=cfg.models.select_model_for_task("critique"),
        description=(
            "Self-evaluation critic that audits drafted inputs, distances, and MK2 rules "
            "against verified tool evidence with a strict JSON schema."
        ),
        instruction=CRITIC_INSTRUCTION,
        include_contents="none",
        output_schema=KombatCriticReport,
        output_key="kombat_critic_report",
        generate_content_config=safety_config,
    )

    critic_approval_gate = CriticApprovalGateAgent(
        name="critic_approval_gate",
        description="Exits the generator-critic refinement loop once the critic returns PASS.",
    )

    matchup_coach_refinement_loop = LoopAgent(
        name="matchup_coach_refinement_loop",
        description="Iteratively refines matchup gameplans until verified accurate by the critic.",
        sub_agents=[strategy_coach_agent, kombat_critic_agent, critic_approval_gate],
        max_iterations=2,
    )

    matchup_strategy_pipeline = SequentialAgent(
        name="matchup_strategy_pipeline",
        description=(
            "Handles head-to-head matchup strategy, counter-play coaching, and tournament "
            "cheat-sheet exports via parallel intel gathering followed by critic-gated synthesis."
        ),
        sub_agents=[parallel_fighter_intel, matchup_coach_refinement_loop],
    )

    # 4. Root Coordinator (Flash router + player profile tools + async memory callback)
    return LlmAgent(
        name="mk2_kombat_coordinator",
        model=cfg.models.select_model_for_task("routing"),
        description=(
            "Root Mortal Kombat II Kombat Coach coordinator handling routing, player "
            "preferences, and HITL-protected profile resets."
        ),
        global_instruction=GLOBAL_KOMBAT_CONSTITUTION,
        instruction=COORDINATOR_INSTRUCTION,
        sub_agents=[move_lookup_specialist, matchup_strategy_pipeline],
        tools=[
            save_player_favorite_fighter,
            FunctionTool(
                func=reset_player_practice_profile,
                require_confirmation=True,
            ),
        ],
        generate_content_config=safety_config,
        after_agent_callback=schedule_async_memory_consolidation,
    )


def build_adk_app(config: AppConfig | None = None) -> App:
    """Create the production ADK App with compaction, context caching, and runtime plugins."""
    cfg = config or load_config()
    configure_observability(cfg)
    coordinator = build_root_agent(cfg)
    return App(
        name=cfg.app_name,
        root_agent=coordinator,
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=cfg.compaction_interval,
            overlap_size=cfg.compaction_overlap_size,
        ),
        context_cache_config=ContextCacheConfig(
            min_tokens=cfg.context_cache_min_tokens,
            ttl_seconds=cfg.context_cache_ttl_seconds,
            cache_intervals=5,
        ),
        plugins=[
            KombatPolicyGuardrailPlugin(config=cfg),
            IntentOutcomeObservabilityPlugin(config=cfg),
            ReflectAndRetryToolPlugin(max_retries=2),
            LoggingPlugin(),
        ],
    )


def create_runner(config: AppConfig | None = None) -> Runner:
    """Instantiate an ADK Runner backed by persistent session and long-term memory services."""
    cfg = config or load_config()
    adk_app = build_adk_app(cfg)
    return Runner(
        app=adk_app,
        session_service=build_session_service(cfg),
        memory_service=build_memory_service(cfg),
    )


# Canonical ADK module exports discovered by `adk web`, `adk run`, `adk eval`, and Agent Engine.
_CONFIG = load_config()
app = build_adk_app(_CONFIG)
root_agent = app.root_agent
