"""MK2 Kombat Coach — ADK multi-agent assistant for Mortal Kombat II moves & finishers."""

from __future__ import annotations

__version__ = "1.0.0"

try:
    from mk2_coach.agent import app, create_runner, root_agent

    __all__ = ["app", "create_runner", "root_agent", "__version__"]
except ImportError:  # pragma: no cover - allows importing pure submodules without google-adk
    __all__ = ["__version__"]
