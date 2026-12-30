"""Automated ADK AgentEvaluator regression suite against the golden MK2 dataset."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from google.adk.evaluation.agent_evaluator import AgentEvaluator

EVAL_DATASET = Path(__file__).resolve().parent.parent / "eval" / "mk2_coach.evalset.json"


@pytest.mark.asyncio
@pytest.mark.skipif(
    not (os.getenv("GOOGLE_API_KEY") or os.getenv("GOOGLE_CLOUD_PROJECT")),
    reason="Requires GOOGLE_API_KEY or GOOGLE_CLOUD_PROJECT credentials for live ADK eval.",
)
async def test_mk2_kombat_coach_golden_evalset() -> None:
    """Verify tool trajectories and answer quality against eval/test_config.json thresholds."""
    await AgentEvaluator.evaluate(
        agent_module="mk2_coach",
        eval_dataset_file_path_or_dir=str(EVAL_DATASET),
    )
