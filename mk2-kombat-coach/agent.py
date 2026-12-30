"""Root-level ADK entrypoint re-exporting `root_agent` and `app` for evaluators and CLI."""

from mk2_coach.agent import app, create_runner, root_agent

__all__ = ["app", "create_runner", "root_agent"]
