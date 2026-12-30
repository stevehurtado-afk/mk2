"""Secure secret retrieval using Google Cloud Secret Manager and ADC."""

from __future__ import annotations

import logging
import os
from typing import Any

from mk2_coach.config import AppConfig, load_config

try:
    from google.cloud import secretmanager
except ImportError:  # pragma: no cover - optional in offline environments
    secretmanager = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class SecretManagerProvider:
    """Fetches runtime secrets from Secret Manager with env-var fallback for local dev.

    Never logs secret values and never falls back to hardcoded keys.
    """

    def __init__(self, config: AppConfig | None = None) -> None:
        self._config = config or load_config()
        self._client: Any = None
        if secretmanager is not None and self._config.gcp_project:
            try:
                self._client = secretmanager.SecretManagerServiceClient()
            except Exception as exc:  # pragma: no cover - depends on ADC
                logger.info(
                    "Secret Manager client unavailable; will use injected environment variables: %s",
                    exc,
                )

    def get_secret(
        self,
        secret_id: str,
        env_var: str | None = None,
        version: str = "latest",
    ) -> str | None:
        """Resolve a secret from environment injection first, then Cloud Secret Manager.

        Args:
            secret_id: Secret Manager secret name (e.g., 'mk2-session-db-url').
            env_var: Optional environment variable name populated via `--set-secrets` or `.env`.
            version: Secret Manager version label (default: 'latest').

        Returns:
            The secret string if available, or None if not configured.
        """
        if env_var:
            injected = os.getenv(env_var)
            if injected:
                return injected

        if self._client is not None and self._config.gcp_project:
            resource_name = (
                f"projects/{self._config.gcp_project}/secrets/{secret_id}/versions/{version}"
            )
            try:
                response = self._client.access_secret_version(
                    request={"name": resource_name}
                )
                return response.payload.data.decode("utf-8")
            except Exception as exc:  # pragma: no cover - IAM/network dependent
                logger.warning(
                    "Unable to access secret '%s' from Secret Manager: %s",
                    secret_id,
                    type(exc).__name__,
                )

        return None


def resolve_session_db_url(config: AppConfig | None = None) -> str:
    """Resolve the persistent session database URL securely without hardcoding credentials."""
    cfg = config or load_config()
    provider = SecretManagerProvider(config=cfg)
    secret_url = provider.get_secret(
        secret_id="mk2-session-db-url",
        env_var="MK2_SESSION_DB_URL",
    )
    return secret_url or cfg.session_db_url
