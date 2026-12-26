"""No client secret in Azure: the bot and Graph use a federated credential (FR-PLT-014, R-18, CHK-05).
Two tenants: Azure holds the identities and app registrations; Graph tokens are for Microsoft 365 (R-24)."""

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from microsoft_agents.activity import load_configuration_from_env
from microsoft_agents.authentication.msal import MsalConnectionManager

from miles_service.config import ConfigError, Settings
from miles_service.credentials import app_credential

ROOT = Path(__file__).resolve().parents[1]
BICEP = (ROOT / "infra" / "main.bicep").read_text(encoding="utf-8")
APP_ID = "11111111-1111-1111-1111-111111111111"
TENANT = "22222222-2222-2222-2222-222222222222"         # Microsoft 365
AZURE_TENANT = "44444444-4444-4444-4444-444444444444"   # Azure
MI_CLIENT = "33333333-3333-3333-3333-333333333333"


def bicep_settings() -> dict[str, str]:
    """The Agents SDK connection settings exactly as infra/main.bicep writes them."""
    found = dict(re.findall(r"name: '(CONNECTIONS__SERVICE_CONNECTION__SETTINGS__\w+)', value: ([^}]+?) \}", BICEP))
    return {name: value.strip().strip("'") for name, value in found.items()}


def test_bicep_sets_federated_credentials_and_no_secret():
    settings = bicep_settings()
    assert settings["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE"] == "FederatedCredentials"
    assert "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__FEDERATEDCLIENTID" in settings
    assert "CLIENTSECRET" not in BICEP and "Microsoft.KeyVault" not in BICEP


def test_bicep_puts_azure_things_in_the_azure_tenant():
    """The bot's home, the Agents SDK tenant and SQL's admin group are the Azure tenant; the
    caller check and Graph get the Microsoft 365 tenant (R-24)."""
    settings = bicep_settings()
    assert settings["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID"] == "azureTenantId"
    assert "var azureTenantId = subscription().tenantId" in BICEP
    assert "msaAppTenantId: azureTenantId" in BICEP
    assert "tenantId: azureTenantId" in BICEP  # SQL administrators
    assert "{ name: 'MILES_M365_TENANT_ID', value: m365TenantId }" in BICEP
    assert "{ name: 'MILES_AZURE_TENANT_ID', value: azureTenantId }" in BICEP
    assert re.search(r"param tenantId\b|MILES_TENANT_ID\b", BICEP) is None


def test_agents_sdk_reads_the_federated_settings():
    env = {
        "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE": "FederatedCredentials",
        "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID": APP_ID,
        "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID": TENANT,
        "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__FEDERATEDCLIENTID": MI_CLIENT,
    }
    connection = MsalConnectionManager(config=load_configuration_from_env(env)).get_default_connection()
    config = connection._msal_configuration
    assert config.auth_type == "FederatedCredentials"
    assert (config.client_id, config.federated_client_id) == (APP_ID, MI_CLIENT)


def settings(**kw):
    base = {"m365_tenant_id": TENANT, "azure_tenant_id": AZURE_TENANT, "bot_app_id": APP_ID,
            "bot_identity_client_id": MI_CLIENT}
    return SimpleNamespace(**{**base, **kw})


def test_graph_uses_the_federated_credential():
    credential = app_credential(settings(), env={"WEBSITE_SITE_NAME": "miles-app"})
    assert type(credential).__name__ == "ClientAssertionCredential"
    # Graph tokens are for the Microsoft 365 tenant, even though the app's home is Azure.
    assert credential._client._tenant_id == TENANT


def test_dev_secret_is_refused_in_azure():
    with pytest.raises(ConfigError, match="local development only"):
        app_credential(settings(), env={"WEBSITE_SITE_NAME": "miles-app", "MILES_DEV_CLIENT_SECRET": "x"})


def test_dev_secret_works_locally():
    credential = app_credential(settings(bot_identity_client_id=""), env={"MILES_DEV_CLIENT_SECRET": "x"})
    assert type(credential).__name__ == "ClientSecretCredential"


def test_missing_identity_fails_fast():
    with pytest.raises(ConfigError, match="MILES_BOT_IDENTITY_CLIENT_ID"):
        app_credential(settings(bot_identity_client_id=""), env={})


ENV = {"MILES_M365_TENANT_ID": TENANT, "FOUNDRY_PROJECT_ENDPOINT": "https://x", "MILES_SQL_SERVER": "s",
       "MILES_SQL_DATABASE": "d", "MILES_SEARCH_ENDPOINT": "https://s", "MILES_INTAKE_MAILBOX": "m@x",
       "MILES_JOB_CALLER_OBJECT_ID": "o"}


def test_azure_tenant_defaults_to_the_microsoft_365_tenant():
    assert Settings.from_env(ENV).azure_tenant_id == TENANT                       # one tenant
    two = Settings.from_env({**ENV, "MILES_AZURE_TENANT_ID": AZURE_TENANT})
    assert (two.m365_tenant_id, two.azure_tenant_id) == (TENANT, AZURE_TENANT)   # two tenants
    with pytest.raises(ConfigError, match="MILES_M365_TENANT_ID"):
        Settings.from_env({k: v for k, v in ENV.items() if k != "MILES_M365_TENANT_ID"})


def test_shield_mode_is_checked_at_start_up():
    env = ENV
    assert Settings.from_env(env).shield_mode == "flag"
    with pytest.raises(ConfigError, match="MILES_SHIELD_MODE"):
        Settings.from_env({**env, "MILES_SHIELD_MODE": "maybe"})
