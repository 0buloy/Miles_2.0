"""Both web apps start in App Service: the package deploy.sh uploads, run with the command and settings
infra/main.bicep gives each app. They answer, and refuse callers without a token."""

import importlib
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest
from microsoft_agents.hosting.core.authorization.jwt import TokenValidationConfig

from test_deploy_script import run_deploy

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


def settings_of(module):
    """The app settings of one web app: fixed values from the template, the others from VALUES."""
    block = BICEP.split(f"appCommandLine: 'python -m {module}'")[1].split("appSettings: [")[1].split("\n      ]")[0]
    return {name: VALUES.get(name, fixed) for name, fixed in re.findall(r"\{ name: '(\w+)', value: (?:'([^'$]*)' \})?", block)}


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("MILES_", "FOUNDRY_", "CONNECTIONS", "PYTHON"))}


@pytest.fixture(scope="module")
def unpacked(tmp_path_factory):
    """App Service unpacks the package into a new folder in /tmp on every start, and runs the app from there."""
    _, _, log = run_deploy(tmp_path_factory.mktemp("deploy"))
    folder = tmp_path_factory.mktemp("8df64ae5ee34f80")
    with zipfile.ZipFile(log / "miles-abc-app.zip") as package:
        package.extractall(folder)
    return folder


def answer(url, method="GET", token=None):
    request = urllib.request.Request(url, method=method, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as refusal:
        return refusal.code, ""


@pytest.mark.parametrize(("module", "requests"), [
    ("miles_service.app", [
        (("/setup/consented?admin_consent=True&tenant=" + M365,), 200),
        (("/api/messages", "POST"), 401),
        (("/api/messages", "POST", "not-a-token"), 401),
        (("/api/jobs/digest", "POST"), 401),
    ]),
    ("miles_service.site_grant", [(("/api/grant", "POST"), 401)]),
])
def test_the_package_starts_and_refuses_callers_without_a_token(unpacked, tmp_path, module, requests):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    env = {**clean_env(), **settings_of(module), "PORT": str(port), "WEBSITE_SITE_NAME": "miles-app"}
    log = tmp_path / "app.log"
    with log.open("w", encoding="utf-8") as out:
        app = subprocess.Popen([sys.executable, "-m", module], cwd=unpacked, env=env, stdout=out, stderr=out)
    try:
        for _ in range(240):
            assert app.poll() is None, log.read_text(encoding="utf-8")[-2000:]
            try:
                answer(f"http://127.0.0.1:{port}/")
                break
            except OSError:
                time.sleep(0.25)
        base = f"http://127.0.0.1:{port}"
        assert [answer(base + path, *rest)[0] for (path, *rest), _ in requests] == [expected for _, expected in requests]
        version = (unpacked / "build.txt").read_text(encoding="utf-8").strip()
        assert answer(base + "/healthz") == (200, f"ok {version}")  # deploy.sh waits for this
    finally:
        app.terminate()
        app.wait(20)


def test_messages_are_accepted_only_for_the_bot_app(monkeypatch):
    for name in set(os.environ) - set(clean_env()):
        monkeypatch.delenv(name)
    for name, value in settings_of("miles_service.app").items():
        monkeypatch.setenv(name, value)
    sys.modules.pop("miles_service.app", None)
    try:
        app = importlib.import_module("miles_service.app").create_app()
    finally:
        sys.modules.pop("miles_service.app", None)
    policy = TokenValidationConfig.from_config(app["agent_configuration"])
    assert policy.audiences == [BOT_APP] and policy.anonymous_allowed is False
