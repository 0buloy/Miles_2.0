"""No client secret in Azure: the bot and Graph use a federated credential (FR-PLT-014, R-18, CHK-05)."""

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
TENANT = "22222222-2222-2222-2222-222222222222"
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
    base = {"tenant_id": TENANT, "bot_app_id": APP_ID, "bot_identity_client_id": MI_CLIENT}
    return SimpleNamespace(**{**base, **kw})


def test_graph_uses_the_federated_credential():
    credential = app_credential(settings(), env={"WEBSITE_SITE_NAME": "miles-app"})
    assert type(credential).__name__ == "ClientAssertionCredential"


def test_dev_secret_is_refused_in_azure():
    with pytest.raises(ConfigError, match="local development only"):
        app_credential(settings(), env={"WEBSITE_SITE_NAME": "miles-app", "MILES_DEV_CLIENT_SECRET": "x"})


def test_dev_secret_works_locally():
    credential = app_credential(settings(bot_identity_client_id=""), env={"MILES_DEV_CLIENT_SECRET": "x"})
    assert type(credential).__name__ == "ClientSecretCredential"


def test_missing_identity_fails_fast():
    with pytest.raises(ConfigError, match="MILES_BOT_IDENTITY_CLIENT_ID"):
        app_credential(settings(bot_identity_client_id=""), env={})


def test_shield_mode_is_checked_at_start_up():
    env = {"MILES_TENANT_ID": TENANT, "FOUNDRY_PROJECT_ENDPOINT": "https://x", "MILES_SQL_SERVER": "s",
           "MILES_SQL_DATABASE": "d", "MILES_SEARCH_ENDPOINT": "https://s", "MILES_INTAKE_MAILBOX": "m@x",
           "MILES_JOB_CALLER_OBJECT_ID": "o"}
    assert Settings.from_env(env).shield_mode == "flag"
    with pytest.raises(ConfigError, match="MILES_SHIELD_MODE"):
        Settings.from_env({**env, "MILES_SHIELD_MODE": "maybe"})
