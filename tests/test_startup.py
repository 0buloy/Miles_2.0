"""Both web apps start with the settings infra/main.bicep gives them, and refuse callers without a token."""

import asyncio
import importlib
import os
import re
import sys
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer
from microsoft_agents.hosting.core.authorization.jwt import TokenValidationConfig

BICEP = (Path(__file__).resolve().parents[1] / "infra" / "main.bicep").read_text(encoding="utf-8")
M365, AZURE = "22222222-2222-2222-2222-222222222222", "44444444-4444-4444-4444-444444444444"
BOT_APP, GRANT_APP = "11111111-1111-1111-1111-111111111111", "33333333-3333-3333-3333-333333333333"
IDENTITY = "55555555-5555-5555-5555-555555555555"
CONNECTION = "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__"
VALUES = {  # what the deploy fills in; a setting that isn't here starts empty
    "MILES_M365_TENANT_ID": M365, "MILES_AZURE_TENANT_ID": AZURE, "MILES_BOT_APP_ID": BOT_APP,
    "MILES_BOT_IDENTITY_CLIENT_ID": IDENTITY, "MILES_SHIELD_MODE": "flag", "MILES_ALLOW_PRIVATE_CHANNELS": "False",
    "MILES_STATE_STORAGE_URL": "https://miles.blob.core.windows.net/", "MILES_TEAM_ALIAS_PREFIX": "proj-",
    "MILES_JOB_AUDIENCE": f"api://{BOT_APP}", "MILES_JOB_CALLER_OBJECT_ID": IDENTITY,
    "MILES_SQL_SERVER": "miles-sql.database.windows.net", "MILES_SQL_DATABASE": "miles",
    "MILES_SEARCH_ENDPOINT": "https://miles-search.search.windows.net", "MILES_INTAKE_MAILBOX": "miles-intake@contoso.com",
    "FOUNDRY_PROJECT_ENDPOINT": "https://miles.services.ai.azure.com/api/projects/miles",
    "FOUNDRY_AGENT_NAME": "miles", "FOUNDRY_CHAT_DEPLOYMENT": "chat",
    CONNECTION + "AUTHTYPE": "FederatedCredentials", CONNECTION + "CLIENTID": BOT_APP,
    CONNECTION + "TENANTID": AZURE, CONNECTION + "FEDERATEDCLIENTID": IDENTITY,
    "MILES_SITE_GRANT_APP_ID": GRANT_APP, "MILES_SITE_GRANT_IDENTITY_CLIENT_ID": IDENTITY,
    "MILES_SITE_GRANT_CALLER_OBJECT_ID": IDENTITY,
}


@pytest.fixture
def start(monkeypatch):
    """start("miles_service.app") -> its aiohttp app, with only that web app's settings from the template."""
    def _start(module):
        settings = BICEP.split(f"appCommandLine: 'python -m {module}'")[1].split("appSettings: [")[1].split("\n      ]")[0]
        for name in [n for n in os.environ if n.startswith(("MILES_", "FOUNDRY_", "CONNECTIONS"))]:
            monkeypatch.delenv(name)
        for name in re.findall(r"\{ name: '(\w+)'", settings):
            if name != "PYTHONPATH":
                monkeypatch.setenv(name, VALUES.get(name, ""))
        monkeypatch.setenv("WEBSITE_SITE_NAME", "miles-app")  # as App Service does
        sys.modules.pop(module, None)
        return importlib.import_module(module).create_app()

    yield _start
    for module in ("miles_service.app", "miles_service.site_grant"):
        sys.modules.pop(module, None)


def ask(app, *requests):
    async def go():
        async with TestClient(TestServer(app)) as client:
            return [(await client.request(method, path, headers=headers)).status for method, path, headers in requests]
    return asyncio.run(go())


def test_miles_starts_and_refuses_callers_without_a_token(start):
    app = start("miles_service.app")
    assert ask(app,
               ("GET", f"/setup/consented?admin_consent=True&tenant={M365}", {}),
               ("POST", "/api/messages", {}),
               ("POST", "/api/messages", {"Authorization": "Bearer not-a-token"}),
               ("POST", "/api/jobs/digest", {})) == [200, 401, 401, 401]


def test_messages_are_accepted_only_for_the_bot_app(start):
    policy = TokenValidationConfig.from_config(start("miles_service.app")["agent_configuration"])
    assert policy.audiences == [BOT_APP] and policy.anonymous_allowed is False


def test_the_site_grant_service_starts_and_refuses_callers_without_a_token(start):
    assert ask(start("miles_service.site_grant"), ("GET", "/healthz", {}), ("POST", "/api/grant", {})) == [200, 401]
