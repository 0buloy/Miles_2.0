"""scripts/setup_apps.py: the two app registrations, created by the deploy, no secrets (R-18, R-24, CHK-05)."""

import importlib.util
import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest

from miles_service import setup_pages

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("setup_apps", ROOT / "scripts" / "setup_apps.py")
setup_apps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup_apps)

AZURE = "44444444-4444-4444-4444-444444444444"
M365 = "22222222-2222-2222-2222-222222222222"
HOST = "miles-abc-app.azurewebsites.net"
PERMISSIONS = json.loads((ROOT / "infra" / "graph-permissions.json").read_text(encoding="utf-8"))
ALL_NAMES = sorted({n for key in ("miles", "milesPrivateChannels", "siteGrant") for n in PERMISSIONS[key]})


class FakeAz:
    """Answers `az` the way the Azure CLI does, and records every call."""

    def __init__(self, tenant=AZURE, existing_apps=(), fics=None, secrets=(), redirects=None):
        self.tenant = tenant
        self.apps = set(existing_apps)
        self.sps: set[str] = set()
        self.fics = fics or {}
        self.secrets = set(secrets)
        self.redirects: dict[str, list[str]] = redirects or {}
        self.calls: list[list[str]] = []
        self.access: dict[str, list] = {}
        self.fic_bodies: dict[str, dict] = {}
        self.created = 0

    def __call__(self, args):
        args = list(args)
        self.calls.append(args)
        joined = " ".join(args)
        value = lambda flag: args[args.index(flag) + 1]
        if joined.startswith("account show"):
            return 0, self.tenant + "\n", ""
        if joined.startswith(f"ad sp show --id {setup_apps.GRAPH_APP_ID}"):
            roles = [{"value": n, "id": f"role-{n}"} for n in ALL_NAMES + ["Mail.ReadWrite", "User.Read.All"]]
            return 0, json.dumps(roles), ""
        if joined.startswith("ad app show"):
            app_id = value("--id")
            if app_id not in self.apps:
                return 3, "", "not found"
            if "--query" in args:
                return 0, json.dumps(self.redirects.get(app_id, [])), ""
            return 0, json.dumps({"appId": app_id}), ""
        if joined.startswith("ad app create"):
            self.created += 1
            app_id = f"new-app-{self.created}"
            self.apps.add(app_id)
            return 0, json.dumps({"appId": app_id}), ""
        if joined.startswith("ad app update"):
            app_id = value("--id")
            if "--required-resource-accesses" in args:
                self.access[app_id] = self.read_file(value("--required-resource-accesses"))
            if "--web-redirect-uris" in args:
                self.redirects[app_id] = args[args.index("--web-redirect-uris") + 1:]
            return 0, "", ""
        if joined.startswith("ad sp show"):
            return (0, "{}", "") if value("--id") in self.sps else (3, "", "not found")
        if joined.startswith("ad sp create"):
            self.sps.add(value("--id"))
            return 0, "{}", ""
        if joined.startswith("ad app federated-credential list"):
            return 0, json.dumps(self.fics.get(value("--id"), [])), ""
        if joined.startswith("ad app federated-credential"):
            self.fic_bodies[value("--id")] = self.read_file(value("--parameters"))
            return 0, "{}", ""
        if joined.startswith("ad app credential list"):
            has = value("--id") in self.secrets and "--cert" not in args
            return 0, json.dumps([{"keyId": "k"}] if has else []), ""
        raise AssertionError(f"unexpected az call: {joined}")

    @staticmethod
    def read_file(argument):
        assert argument.startswith("@"), "JSON goes to az in a file, not on the command line"
        return json.loads(Path(argument[1:]).read_text(encoding="utf-8"))

    def find(self, prefix):
        return [c for c in self.calls if " ".join(c).startswith(prefix)]


def params_file(tmp_path, **values):
    data = {"metadata": {}, "parameters": {k: {"value": v} for k, v in {
        "namePrefix": "miles", "botAppId": "", "siteGrantAppId": "", "intakeMailbox": "miles-intake@contoso.com",
        **values}.items()}}
    path = tmp_path / "main.parameters.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def run_apps(az, path):
    lines: list[str] = []
    ids = setup_apps.cmd_apps(setup_apps.Az(az), path, out=lines.append)
    return ids, "\n".join(lines)


def run_finish(az, path, bot="bot-mi", grant="grant-mi", host=HOST):
    lines: list[str] = []
    clean = setup_apps.cmd_finish(setup_apps.Az(az), path, bot, grant, host, out=lines.append)
    return clean, "\n".join(lines)


# ---------- apps: before the deploy ----------

def test_two_tenants_make_multi_tenant_apps_in_the_azure_tenant(tmp_path):
    az, path = FakeAz(), params_file(tmp_path, m365TenantId=M365)
    ids, printed = run_apps(az, path)
    assert ids == {"botAppId": "new-app-1", "siteGrantAppId": "new-app-2"}
    for call in az.find("ad app create") + az.find("ad app update"):
        assert call[call.index("--sign-in-audience") + 1] == "AzureADMultipleOrgs"
    for app_id in ids.values():
        update = next(c for c in az.find("ad app update") if c[c.index("--id") + 1] == app_id)
        assert update[update.index("--identifier-uris") + 1] == f"api://{app_id}"
    assert az.sps == set(ids.values())  # a service principal in the Azure tenant for each
    saved = json.loads(path.read_text(encoding="utf-8"))["parameters"]
    assert (saved["botAppId"]["value"], saved["siteGrantAppId"]["value"]) == ("new-app-1", "new-app-2")
    assert "printed at the end of the deploy" in printed
    names = [c[c.index("--display-name") + 1] for c in az.find("ad app create")]
    assert names == ["Miles", "Miles site grant"]


def test_another_prefix_shows_in_the_app_names(tmp_path):
    az = FakeAz()
    run_apps(az, params_file(tmp_path, m365TenantId=M365, namePrefix="demo"))
    assert [c[c.index("--display-name") + 1] for c in az.find("ad app create")] == ["Miles demo", "Miles demo site grant"]


def test_the_permissions_go_on_the_right_app_and_mail_on_neither(tmp_path):
    az = FakeAz()
    ids, _ = run_apps(az, params_file(tmp_path, m365TenantId=M365))
    granted = {key: {a["id"].removeprefix("role-") for a in az.access[app_id][0]["resourceAccess"]}
               for key, app_id in ids.items()}
    assert granted["botAppId"] == set(PERMISSIONS["miles"])
    assert granted["siteGrantAppId"] == set(PERMISSIONS["siteGrant"])
    assert "Sites.FullControl.All" not in granted["botAppId"]
    assert not any(n.startswith("Mail.") for names in granted.values() for n in names)


def test_private_channels_add_the_channel_member_permission(tmp_path):
    az = FakeAz()
    ids, _ = run_apps(az, params_file(tmp_path, m365TenantId=M365, allowPrivateChannels=True))
    names = {a["id"].removeprefix("role-") for a in az.access[ids["botAppId"]][0]["resourceAccess"]}
    assert "ChannelMember.ReadWrite.All" in names


def test_one_tenant_keeps_the_apps_single_tenant(tmp_path):
    for m365 in (AZURE, ""):
        az = FakeAz()
        run_apps(az, params_file(tmp_path, m365TenantId=m365))
        for call in az.find("ad app create") + az.find("ad app update"):
            assert call[call.index("--sign-in-audience") + 1] == "AzureADMyOrg"


def test_existing_apps_are_updated_not_recreated(tmp_path):
    az = FakeAz(existing_apps={"bot-1", "grant-1"})
    ids, _ = run_apps(az, params_file(tmp_path, m365TenantId=M365, botAppId="bot-1", siteGrantAppId="grant-1"))
    assert ids == {"botAppId": "bot-1", "siteGrantAppId": "grant-1"} and az.find("ad app create") == []


def test_an_app_in_the_wrong_tenant_stops_the_setup(tmp_path, capsys):
    az = FakeAz()
    path = params_file(tmp_path, m365TenantId=M365, botAppId="app-in-the-m365-tenant")
    assert setup_apps.main(["apps", str(path)], az=setup_apps.Az(az)) == 1
    assert "not found in the signed-in (Azure) tenant" in capsys.readouterr().err


def test_unknown_permission_names_stop_the_setup():
    with pytest.raises(setup_apps.SetupError, match="Not.A.Permission"):
        setup_apps.required_access(["Not.A.Permission"], {"Tasks.ReadWrite.All": "x"})


# ---------- finish: after the deploy ----------

def test_federated_credentials_trust_the_azure_tenant_identities(tmp_path):
    az = FakeAz(existing_apps={"bot-1", "grant-1"})
    clean, _ = run_finish(az, params_file(tmp_path, m365TenantId=M365, botAppId="bot-1", siteGrantAppId="grant-1"))
    assert clean
    created = az.fic_bodies
    assert len(az.find("ad app federated-credential create")) == len(created) == 2
    assert created["bot-1"]["subject"] == "bot-mi" and created["grant-1"]["subject"] == "grant-mi"
    for fic in created.values():
        assert fic["issuer"] == f"https://login.microsoftonline.com/{AZURE}/v2.0"  # not the M365 tenant
        assert fic["audiences"] == ["api://AzureADTokenExchange"]


def test_consent_links_are_for_the_microsoft_365_tenant_and_land_on_the_done_page(tmp_path):
    az = FakeAz(existing_apps={"bot-1", "grant-1"}, redirects={"bot-1": ["https://keep.example/cb"]})
    _, printed = run_finish(az, params_file(tmp_path, m365TenantId=M365, botAppId="bot-1", siteGrantAppId="grant-1"))
    page = f"https://{HOST}{setup_pages.PATH}"
    for app_id in ("bot-1", "grant-1"):
        link = f"https://login.microsoftonline.com/{M365}/adminconsent?client_id={app_id}&redirect_uri={quote(page, safe='')}"
        assert link in printed
        assert page in az.redirects[app_id]
    assert az.redirects["bot-1"] == ["https://keep.example/cb", page]  # other reply addresses are kept


def test_the_mailbox_command_is_for_miles_and_the_intake_mailbox(tmp_path):
    az = FakeAz(existing_apps={"bot-1", "grant-1"})
    _, printed = run_finish(az, params_file(tmp_path, m365TenantId=M365, botAppId="bot-1", siteGrantAppId="grant-1"))
    assert f"setup_mailbox.ps1 -TenantId {M365} -AppId bot-1 -Mailbox miles-intake@contoso.com -ObjectId <" in printed
    assert "-AppId grant-1" not in printed  # the site-grant app gets no mail access


def test_the_teams_app_commands_are_filled_in(tmp_path):
    az = FakeAz(existing_apps={"bot-1", "grant-1"})
    _, printed = run_finish(az, params_file(tmp_path, m365TenantId=M365, botAppId="bot-1", siteGrantAppId="grant-1"))
    assert f"build_app_package.py --bot-id bot-1 --hostname {HOST}\n" in printed
    assert printed.endswith(f"upload_teams_app.ps1 -TenantId {M365}")


def test_federated_credentials_are_repointed_after_a_move_and_left_alone_otherwise(tmp_path):
    issuer = f"https://login.microsoftonline.com/{AZURE}/v2.0"
    az = FakeAz(existing_apps={"bot-1", "grant-1"}, fics={
        "bot-1": [{"id": "f1", "name": setup_apps.BOT_FIC, "subject": "old-mi", "issuer": issuer}],
        "grant-1": [{"id": "f2", "name": setup_apps.SITE_GRANT_FIC, "subject": "grant-mi", "issuer": issuer}],
    })
    run_finish(az, params_file(tmp_path, botAppId="bot-1", siteGrantAppId="grant-1"), bot="new-mi")
    assert [c[c.index("--id") + 1] for c in az.find("ad app federated-credential update")] == ["bot-1"]
    assert az.find("ad app federated-credential create") == []


def test_no_argument_can_break_the_windows_batch_file(tmp_path):
    """On Windows az is a batch file that puts our arguments inside IF ( ... ): a bracket, a double
    quote or any of & | < > ^ % in one of them breaks it."""
    az, path = FakeAz(), params_file(tmp_path, m365TenantId=M365, namePrefix="demo", allowPrivateChannels=True)
    run_apps(az, path)
    run_finish(az, path)
    assert az.find("ad app federated-credential create")
    assert [a for call in az.calls for a in call if set(a) & set('()"&|<>^%')] == []


def test_a_client_secret_is_reported(tmp_path):
    az = FakeAz(existing_apps={"bot-1", "grant-1"}, secrets={"bot-1"})
    clean, printed = run_finish(az, params_file(tmp_path, botAppId="bot-1", siteGrantAppId="grant-1"))
    assert clean is False and "WARNING: botAppId bot-1 has a client secret" in printed


def test_the_script_never_creates_a_secret():
    source = (ROOT / "scripts" / "setup_apps.py").read_text(encoding="utf-8")
    for creates_a_secret in ("credential reset", "--password", "--create-cert", "--append"):
        assert creates_a_secret not in source


def test_the_done_page_says_whether_consent_was_given():
    assert setup_pages.consent_message({"admin_consent": "True", "tenant": M365})[0] == 200
    status, text = setup_pages.consent_message({"error": "access_denied<script>", "error_description": "<b>x</b>"})
    assert status == 400 and "access_deniedscript" in text and "<" not in text


def test_the_permission_file_matches_the_plan():
    """infra/graph-permissions.json is what the admin consents to; the plan's table says why each is needed."""
    plan = (ROOT / "specs" / "000-platform" / "plan.md").read_text(encoding="utf-8")
    table = plan.split("## Microsoft Graph and Teams permissions", 1)[1].split("\n## ", 1)[0]
    miles, site_grant = set(), set()
    for row in table.splitlines():
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[1].startswith("Application"):
            continue
        names = set(re.findall(r"`([\w.]+)`", cells[0]))
        (site_grant if "site-grant" in cells[1] else miles).update(names)
    assert set(PERMISSIONS["siteGrant"]) == site_grant
    assert set(PERMISSIONS["miles"]) | set(PERMISSIONS["milesPrivateChannels"]) == miles
    assert not any(n.startswith("Mail.") for n in ALL_NAMES)
