"""Where the Agents SDK keeps conversation state (FR-PLT-021).

In Azure: Blob Storage (`microsoft-agents-storage-blob`), reached with the web app's
managed identity, so state survives restarts, deployments and a second instance. On a
laptop: in memory. The service refuses in-memory state when it runs in App Service.

Miles's own state (conversation references, Responses IDs, turns in progress) is in SQL;
this is only what the SDK keeps between turns.
"""

from __future__ import annotations

import os
from typing import Any

from .config import ConfigError
from .credentials import running_in_azure

CONTAINER = "bot-state"


def make_storage(settings: Any, credential: Any = None, env: dict[str, str] | None = None) -> Any:
    env = dict(os.environ if env is None else env)
    url = getattr(settings, "state_storage_url", "")
    if not url:
        if running_in_azure(env):
            raise ConfigError("Missing required setting MILES_STATE_STORAGE_URL: in-memory state is lost on every restart")
        from microsoft_agents.hosting.core import MemoryStorage

        return MemoryStorage()
    from microsoft_agents.storage.blob import BlobStorage, BlobStorageConfig

    if credential is None:
        from azure.identity.aio import DefaultAzureCredential

        credential = DefaultAzureCredential()
    return BlobStorage(BlobStorageConfig(container_name=CONTAINER, url=url, credential=credential))
