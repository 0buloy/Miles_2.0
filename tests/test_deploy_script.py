"""infra/deploy.sh and setup_apps.py where the deploy runs: Linux, macOS, and Git Bash on Windows.

On Windows, Python and the Azure CLI end every line they print with \\r\\n, Git Bash keeps the
\\r, Git Bash has no `zip`, Git's core.autocrlf=true would give bash scripts \\r\\n line endings,
and the Azure CLI is `az.cmd`. The deploy is run here against a fake `az`, with a `python3`
that prints like Windows and a `zip` that isn't there (quickstart §0, §2, §4).
"""

import importlib.util
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "infra" / "deploy.sh"
BICEP = ROOT / "infra" / "main.bicep"
_spec = importlib.util.spec_from_file_location("setup_apps", ROOT / "scripts" / "setup_apps.py")
setup_apps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup_apps)

OUTPUTS = {
    "webAppName": "miles-abc-app",
    "siteGrantWebAppName": "",
    "webAppHostName": "miles-abc-app.azurewebsites.net",
    "foundryProjectEndpoint": "https://miles-abc.services.ai.azure.com/api/projects/miles",
    "sqlServerFqdn": "miles-abc-sql.database.windows.net",
    "sqlServerName": "miles-abc-sql",
    "sqlDatabaseName": "miles",
    "searchEndpoint": "https://miles-abc-search.search.windows.net",
    "webAppPrincipalId": "55555555-5555-5555-5555-555555555555",
    "schedulerPrincipalId": "66666666-6666-6666-6666-666666666666",
    "botIdentityClientId": "77777777-7777-7777-7777-777777777777",
    "chatDeploymentName": "chat",
    "fastDeploymentName": "",
}
BOT_ONLY = {"botIdentityPrincipalId", "siteGrantIdentityPrincipalId"}  # read only when botAppId is set

FAKE_AZ = r'''
import json, os, shutil, sys
args = sys.argv[1:]
log = os.environ["FAKE_AZ_LOG"]
with open(os.path.join(log, "calls.jsonl"), "a", encoding="utf-8") as calls:
    calls.write(json.dumps(args) + "\n")
def say(text):  # the Azure CLI on Windows ends its lines with \r\n
    sys.stdout.write(text.replace("\n", "\r\n"))
if args[:2] == ["account", "show"]:
    say("azure-tenant\n")
elif args[:3] == ["deployment", "group", "create"]:
    outputs = json.loads(os.environ["FAKE_AZ_OUTPUTS"])
    say(json.dumps({k: {"type": "String", "value": v} for k, v in outputs.items()}, indent=2) + "\n")
elif args[:2] == ["webapp", "deploy"]:
    name = args[args.index("--name") + 1]
    shutil.copy(args[args.index("--src-path") + 1], os.path.join(log, name + ".zip"))
    sys.exit(int(os.environ.get("FAKE_AZ_GIVES_UP", "0")))
'''

# The app at https://<name>.azurewebsites.net/healthz: the uploaded version, or an old one.
FAKE_CURL = r'''
import os, sys, zipfile
name = sys.argv[-1].split("//")[1].split(".")[0]
with zipfile.ZipFile(os.path.join(os.environ["FAKE_AZ_LOG"], name + ".zip")) as package:
    uploaded = package.read("build.txt").decode("utf-8").strip()
print("ok " + os.environ.get("FAKE_RUNNING", uploaded))
'''

WINDOWS_PYTHON = """#!/usr/bin/env bash
# Prints like Python on Windows: every line ends with \\r\\n.
set -o pipefail
"{python}" "$@" | sed 's/$/\\r/'
"""

NO_ZIP = """#!/usr/bin/env bash
echo "zip: command not found" >&2
exit 127
"""


def _script(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


def run_deploy(tmp_path, outputs=None, expect=0, **settings):
    """Runs deploy.sh the way Git Bash on Windows would; returns (result, az calls, log dir)."""
    if not shutil.which("bash") or not shutil.which("git") or not shutil.which("sed"):
        pytest.skip("needs bash, git and sed")
    bin_dir, log = tmp_path / "bin", tmp_path / "log"
    bin_dir.mkdir()
    log.mkdir()
    _script(bin_dir / "az", f"#!{sys.executable}\n{FAKE_AZ}")
    _script(bin_dir / "python3", WINDOWS_PYTHON.format(python=sys.executable))
    _script(bin_dir / "zip", NO_ZIP)
    _script(bin_dir / "curl", f"#!{sys.executable}\n{FAKE_CURL}")
    _script(bin_dir / "sleep", "#!/usr/bin/env bash\n")
    params = tmp_path / "main.parameters.json"
    params.write_text(json.dumps({
        "metadata": {"subscriptionId": "sub-id", "resourceGroup": "rg-miles"},
        "parameters": {"location": {"value": "swedencentral"}, "m365TenantId": {"value": "m365-tenant"},
                       "botAppId": {"value": ""}},
    }), encoding="utf-8")
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "SKIP_APP_SETUP": "1",
           "FAKE_AZ_LOG": str(log), "FAKE_AZ_OUTPUTS": json.dumps({**OUTPUTS, **(outputs or {})}), **settings}
    result = subprocess.run(["bash", str(DEPLOY), str(params)], cwd=ROOT, env=env,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == expect, result.stderr
    calls = [json.loads(line) for line in (log / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    return result, calls, log


@pytest.fixture
def deployed(tmp_path):
    return run_deploy(tmp_path)


def test_values_reach_az_without_the_windows_line_end(deployed):
    result, calls, _ = deployed
    assert not any("\r" in arg for call in calls for arg in call)
    assert ["account", "set", "--subscription", "sub-id"] in calls
    assert ["group", "create", "--name", "rg-miles", "--location", "swedencentral", "--output", "none"] in calls
    assert "Azure tenant:          azure-tenant   (subscription" in result.stdout
    assert "\r" not in result.stdout


def test_the_code_is_zipped_without_zip(deployed):
    _, calls, log = deployed
    deploys = [c for c in calls if c[:2] == ["webapp", "deploy"]]
    assert [c[c.index("--name") + 1] for c in deploys] == ["miles-abc-app"]  # no site-grant app yet
    with zipfile.ZipFile(log / "miles-abc-app.zip") as package:
        names = set(package.namelist())
        requirements = package.read("requirements.txt").decode("utf-8")
    assert {"src/miles_service/app.py", "src/miles_service/site_grant.py", "agent/agent.yaml",
            "pyproject.toml", "requirements.txt"} <= names
    assert any(n.startswith("specs/000-platform/contracts/") for n in names)
    assert not any(n.endswith("app.zip") or "\\" in n or n.startswith("./") for n in names)
    deps = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    assert requirements == "\n".join(deps) + "\n"  # LF only, one dependency per line


def test_the_upload_does_not_wait_on_one_long_request(deployed):
    """Installing the packages takes longer than App Service lets one request last (504), so
    az uploads and then polls until the app has started."""
    deploys = [c for c in deployed[1] if c[:2] == ["webapp", "deploy"]]
    assert deploys
    for call in deploys:
        assert (call[call.index("--async") + 1], call[call.index("--track-status") + 1]) == ("true", "true")


def uploads(calls):
    return [c[c.index("--name") + 1] for c in calls if c[:2] == ["webapp", "deploy"]]


def test_a_late_start_is_not_a_failed_deploy(tmp_path):
    """az gives up on an app that starts late; the deploy goes on once the app runs the new version."""
    result, calls, _ = run_deploy(tmp_path, {"siteGrantWebAppName": "miles-abc-sitegrant"}, FAKE_AZ_GIVES_UP="1")
    assert uploads(calls) == ["miles-abc-app", "miles-abc-sitegrant"]
    assert result.stdout.count("It does, so the deploy goes on.") == 2 and "Done. Next:" in result.stdout


def test_it_stops_when_the_new_version_does_not_run(tmp_path):
    result, calls, _ = run_deploy(tmp_path, {"siteGrantWebAppName": "miles-abc-sitegrant"}, expect=1,
                                  FAKE_AZ_GIVES_UP="1", FAKE_RUNNING="last-weeks-version")
    assert uploads(calls) == ["miles-abc-app"]
    assert "az webapp log startup show --resource-group rg-miles --name miles-abc-app" in result.stderr


def test_it_ends_with_the_database_and_agent_commands_filled_in(deployed):
    out = deployed[0].stdout
    assert ("export MILES_SQL_SERVER=miles-abc-sql.database.windows.net MILES_SQL_DATABASE=miles "
            "MILES_RESOURCE_GROUP=rg-miles") in out
    assert "python scripts/db_apply.py --grant miles-abc-app" in out
    assert "az sql server firewall-rule delete --resource-group rg-miles --server miles-abc-sql --name deploy-computer" in out
    assert "FOUNDRY_CHAT_DEPLOYMENT=chat" in out and "--fast" not in out


def test_every_output_the_deploy_reads_is_in_the_template():
    used = set(re.findall(r"\bout (\w+)\)", DEPLOY.read_text(encoding="utf-8")))
    declared = set(re.findall(r"^output (\w+) ", BICEP.read_text(encoding="utf-8"), re.MULTILINE))
    assert used and used <= declared, used - declared
    assert used - BOT_ONLY <= set(OUTPUTS), "the fake deployment above is missing an output"


def test_changes_to_the_foundry_account_run_one_at_a_time():
    """Azure refuses two changes at once on a Foundry account (RequestConflict), so any two
    resources created under it must have an order."""
    code = re.sub(r"//.*", "", BICEP.read_text(encoding="utf-8"))
    bodies = dict(re.findall(r"^resource (\w+) '[^']+' =[^{\n]*\{\n(.*?)^\}", code, re.MULTILINE | re.DOTALL))
    under = {name for name, body in bodies.items() if re.search(r"^  parent: (foundry|project)\s*$", body, re.MULTILINE)}
    assert {"project", "guardrails", "chatDeployment", "fastDeployment", "embeddingDeployment"} <= under

    def before(name):
        direct = {other for other in under - {name} if re.search(rf"\b{other}\b(?=[.,\]])", bodies[name])}
        return direct.union(*(before(other) for other in direct))

    assert [pair for pair in itertools.combinations(sorted(under), 2)
            if pair[0] not in before(pair[1]) and pair[1] not in before(pair[0])] == []


def test_shell_scripts_keep_lf_in_a_windows_checkout():
    for script in ("infra/deploy.sh",):
        attrs = subprocess.run(["git", "check-attr", "text", "eol", "--", script], cwd=ROOT,
                               capture_output=True, text=True, check=True).stdout
        assert f"{script}: eol: lf" in attrs and f"{script}: text: set" in attrs


def test_az_is_run_by_its_full_path(monkeypatch):
    """On Windows the Azure CLI is az.cmd, which subprocess finds only by its full path."""
    az_cmd = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.CMD"
    calls = []
    monkeypatch.setattr(setup_apps.shutil, "which", lambda name: az_cmd if name == "az" else None)
    monkeypatch.setattr(setup_apps.subprocess, "run",
                        lambda args, **kw: calls.append(args) or subprocess.CompletedProcess(args, 0, "out", ""))
    assert setup_apps.run_az(["version"]) == (0, "out", "")
    assert calls == [[az_cmd, "version"]]


def test_a_missing_az_is_said_plainly(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(setup_apps.shutil, "which", lambda name: None)
    params = tmp_path / "main.parameters.json"
    params.write_text(json.dumps({"metadata": {}, "parameters": {}}), encoding="utf-8")
    assert setup_apps.main(["apps", str(params)]) == 1
    err = capsys.readouterr().err
    assert "Azure CLI (az) was not found" in err and "Application Developer" not in err
