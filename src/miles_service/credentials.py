"""Credentials without secrets (FR-PLT-014, research R-18).

The bot's app registration holds the Graph application permissions and is the bot's
identity in Teams. In Azure it has **no client secret**: it trusts a user-assigned
managed identity through a federated identity credential (FIC). The service gets a
managed-identity token for `api://AzureADTokenExchange` and trades it for an app token.

- Teams (Agents SDK): `CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE=FederatedCredentials`
  with `FEDERATEDCLIENTID` = the managed identity's client ID (infra/main.bicep).
- Graph (msgraph-sdk): `app_credential()` below.
- Azure resources (Foundry, SQL, Search): the web app's system-assigned identity.

Local development can't use a managed identity, so a dev tunnel run may use a client
secret from a local `.env` (quickstart §4). `app_credential()` refuses one inside App
Service, so a secret can't creep back into Azure.
"""

from __future__ import annotations

import os
from typing import Any

from .config import ConfigError

TOKEN_EXCHANGE_SCOPE = "api://AzureADTokenExchange/.default"


def running_in_azure(env: dict[str, str] | None = None) -> bool:
    return bool((env if env is not None else os.environ).get("WEBSITE_SITE_NAME"))


def app_credential(settings: Any, env: dict[str, str] | None = None) -> Any:
    """The bot app's credential for Graph application permissions (async azure-identity)."""
    env = dict(os.environ if env is None else env)
    dev_secret = env.get("MILES_DEV_CLIENT_SECRET", "")
    if not settings.bot_app_id:
        raise ConfigError("Missing required setting MILES_BOT_APP_ID")
    if dev_secret:
        if running_in_azure(env):
            raise ConfigError("MILES_DEV_CLIENT_SECRET is for local development only; Azure uses the federated credential")
        from azure.identity.aio import ClientSecretCredential

        return ClientSecretCredential(settings.tenant_id, settings.bot_app_id, dev_secret)
    if not settings.bot_identity_client_id:
        raise ConfigError("Missing required setting MILES_BOT_IDENTITY_CLIENT_ID")
    from azure.identity import ManagedIdentityCredential
    from azure.identity.aio import ClientAssertionCredential

    managed = ManagedIdentityCredential(client_id=settings.bot_identity_client_id)

    def assertion() -> str:
        return managed.get_token(TOKEN_EXCHANGE_SCOPE).token

    return ClientAssertionCredential(settings.tenant_id, settings.bot_app_id, assertion)
