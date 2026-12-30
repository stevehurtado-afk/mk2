"""Vertex AI Agent Engine deployment entrypoint with OpenTelemetry Cloud Trace enabled."""

from __future__ import annotations

import argparse
import logging
import os

import vertexai
from vertexai import agent_engines
from vertexai.agent_engines import AdkApp

from mk2_coach.agent import root_agent
from mk2_coach.config import load_config
from mk2_coach.observability import configure_observability, emit_structured_event

logger = logging.getLogger("mk2_coach.deploy")


def build_agent_engine_app() -> AdkApp:
    """Wrap `root_agent` in Vertex AI `AdkApp` with managed Cloud Trace enabled."""
    return AdkApp(
        agent=root_agent,
        enable_tracing=True,
    )


def deploy_to_agent_engine(
    project_id: str,
    location: str,
    staging_bucket: str,
    display_name: str = "mk2-kombat-coach",
) -> str:
    """Deploy the MK2 Kombat Coach agent to Vertex AI Agent Engine."""
    cfg = load_config()
    configure_observability(cfg)
    vertexai.init(project=project_id, location=location, staging_bucket=staging_bucket)

    adk_app = build_agent_engine_app()
    remote_agent = agent_engines.create(
        agent_engine=adk_app,
        display_name=display_name,
        description="Mortal Kombat II move list, finisher, and matchup strategy ADK agent.",
        requirements=[
            "google-adk>=1.0.0",
            "google-cloud-aiplatform[adk,agent_engines]>=1.95.0",
            "google-cloud-dlp>=3.25.0",
            "google-cloud-logging>=3.11.0",
            "google-cloud-secret-manager>=2.22.0",
            "opentelemetry-exporter-gcp-trace>=1.8.0",
            "pydantic>=2.10.0",
            "sqlalchemy>=2.0.0",
            "aiosqlite>=0.20.0",
        ],
        extra_packages=["mk2_coach"],
        env_vars={
            "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY": "true",
            "OTEL_SEMCONV_STABILITY_OPT_IN": "gen_ai_latest_experimental",
            "ENABLE_CLOUD_LOGGING": "true",
            "ENABLE_CLOUD_TRACE": "true",
            "ENABLE_CLOUD_DLP": "true",
        },
    )
    emit_structured_event(
        logger,
        logging.INFO,
        event_type="AGENT_ENGINE_DEPLOYED",
        message="Successfully deployed MK2 Kombat Coach to Vertex AI Agent Engine",
        resource_name=remote_agent.resource_name,
    )
    return remote_agent.resource_name


def main() -> None:
    """CLI entrypoint for deploying to Vertex AI Agent Engine."""
    parser = argparse.ArgumentParser(description="Deploy MK2 Kombat Coach to Vertex AI Agent Engine.")
    parser.add_argument("--project", default=os.getenv("GOOGLE_CLOUD_PROJECT", ""), required=False)
    parser.add_argument("--location", default=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))
    parser.add_argument("--staging-bucket", default=os.getenv("AGENT_STAGING_BUCKET", ""), required=False)
    parser.add_argument("--display-name", default="mk2-kombat-coach")
    args = parser.parse_args()

    if not args.project or not args.staging_bucket:
        raise SystemExit("Both --project (or GOOGLE_CLOUD_PROJECT) and --staging-bucket are required.")

    deploy_to_agent_engine(
        project_id=args.project,
        location=args.location,
        staging_bucket=args.staging_bucket,
        display_name=args.display_name,
    )


if __name__ == "__main__":
    main()
