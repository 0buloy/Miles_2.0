"""Credentials without secrets (FR-PLT-014, research R-18, R-24).

The bot's app registration holds the Graph application permissions and is the bot's
identity in Teams. In Azure it has **no client secret**: it trusts a user-assigned
managed identity through a federated identity credential (FIC). The service gets a
managed-identity token for `api://AzureADTokenExchange` and trades it for an app token.

Two tenants (R-24): the app registration lives in the **Azure** tenant, next to the
managed identity it trusts (a FIC only accepts an identity from the app's home tenant).
It is multi-tenant, and an admin of the **Microsoft 365** tenant consents to it there.
Graph tokens are then requested from the Microsoft 365 tenant; the bot's own tokens
(Agents SDK) from the Azure tenant. With one tenant both are the same.

- Teams (Agents SDK): `CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE=FederatedCredentials`
  with `FEDERATEDCLIENTID` = the managed identity's client ID and `TENANTID` = the app's
  home (Azure) tenant (infra/main.bicep).
- Graph (msgraph-sdk): `app_credential()` below, for the Microsoft 365 tenant.
- The site-grant service: `federated_app_credential()` with its own app and identity.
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


def federated_app_credential(tenant_id: str, app_id: str, identity_client_id: str) -> Any:
    """An app registration's credential through the managed identity it trusts (async).

    `tenant_id` is the tenant the tokens are for: the Microsoft 365 tenant for Graph."""
    from azure.identity import ManagedIdentityCredential
    from azure.identity.aio import ClientAssertionCredential

    managed = ManagedIdentityCredential(client_id=identity_client_id)

    def assertion() -> str:
        return managed.get_token(TOKEN_EXCHANGE_SCOPE).token

    return ClientAssertionCredential(tenant_id, app_id, assertion)


def app_credential(settings: Any, env: dict[str, str] | None = None) -> Any:
    """The bot app's credential for Graph application permissions in the Microsoft 365 tenant."""
    env = dict(os.environ if env is None else env)
    dev_secret = env.get("MILES_DEV_CLIENT_SECRET", "")
    if not settings.bot_app_id:
        raise ConfigError("Missing required setting MILES_BOT_APP_ID")
    if dev_secret:
        if running_in_azure(env):
            raise ConfigError("MILES_DEV_CLIENT_SECRET is for local development only; Azure uses the federated credential")
        from azure.identity.aio import ClientSecretCredential

        return ClientSecretCredential(settings.m365_tenant_id, settings.bot_app_id, dev_secret)
    if not settings.bot_identity_client_id:
        raise ConfigError("Missing required setting MILES_BOT_IDENTITY_CLIENT_ID")
    return federated_app_credential(settings.m365_tenant_id, settings.bot_app_id, settings.bot_identity_client_id)
