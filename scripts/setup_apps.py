"""Create or update Miles's two app registrations, so setup needs no portal clicks (R-24).

    python scripts/setup_apps.py apps infra/main.parameters.json
    python scripts/setup_apps.py finish infra/main.parameters.json \\
        --bot-identity <principal id> --site-grant-identity <principal id> --web-host <host name>

`infra/deploy.sh` runs both: `apps` before the Bicep deployment, `finish` after it.
Run it with the Azure CLI signed in to the **Azure** tenant (`az login`): the app
registrations must live there, next to the managed identities they trust (a federated
credential only accepts an identity from the app's own tenant). Teams, Planner and the
users are in the **Microsoft 365** tenant (`m365TenantId`), which may be the same one.

`apps`:
1. Creates "Miles" (the bot and its Graph identity) and "Miles site grant" (the only
   identity that can grant sites; with another name prefix: "Miles <prefix>" and "Miles
   <prefix> site grant") if `botAppId` / `siteGrantAppId` are empty in the parameters
   file, and writes the new IDs back there.
2. Sets on both: multi-tenant when the Microsoft 365 tenant is another tenant
   (`AzureADMultipleOrgs`, so it can be consented there and used in its Teams), the
   Application ID URI `api://<app id>` (token audience of the scheduler and of the
   site-grant service), the Graph application permissions in infra/graph-permissions.json
   (the list the Microsoft 365 admin consents to), and a service principal in the Azure
   tenant (the Bot Service and the managed identities' tokens need one there).

`finish`:
1. Adds a federated credential to each app, trusting its managed identity (issuer: the
   Azure tenant), and repoints it after a move to a new resource group. It never creates
   a client secret, and warns if an app has one or a certificate (CHK-05).
2. Registers the Miles web app's consent page (`/setup/consented`) as each app's reply
   address, so the admin lands on a "done" page after accepting, not on an error.
3. Prints what the Microsoft 365 admins do next: the two admin-consent links, and the
   Exchange commands that let Miles read the intake mailbox and no other (R-03).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
PERMISSIONS_FILE = ROOT / "infra" / "graph-permissions.json"
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"
TOKEN_EXCHANGE = "api://AzureADTokenExchange"
BOT_FIC = "miles-bot-identity"
SITE_GRANT_FIC = "miles-site-grant-identity"
CONSENT_PATH = "/setup/consented"  # served by the Miles web app (setup_pages.py)


class SetupError(RuntimeError):
    pass


class AzNotFound(SetupError):
    pass


Runner = Callable[[Sequence[str]], tuple[int, str, str]]  # az arguments -> (exit code, stdout, stderr)


def run_az(args: Sequence[str]) -> tuple[int, str, str]:
    # On Windows the Azure CLI is az.cmd, which subprocess finds only by its full path.
    az = shutil.which("az")
    if az is None:
        raise AzNotFound("The Azure CLI (az) was not found. Install it (quickstart §0), open a new "
                         "terminal, and sign in with: az login --tenant <Azure tenant ID>")
    done = subprocess.run([az, *args], capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


class Az:
    def __init__(self, runner: Runner = run_az) -> None:
        self.runner = runner

    def text(self, *args: str) -> str:
        code, out, err = self.runner(list(args))
        if code != 0:
            raise SetupError(f"az {' '.join(args[:3])} failed: {err.strip() or out.strip()}")
        return out.strip()

    def json(self, *args: str) -> Any:
        out = self.text(*args, "--output", "json")
        return json.loads(out) if out else None

    def try_json(self, *args: str) -> Any:
        code, out, _ = self.runner([*args, "--output", "json"])
        return json.loads(out) if code == 0 and out.strip() else None


@contextmanager
def json_file(value: Any) -> Iterator[str]:
    """A JSON value as an `@file` argument. Never pass JSON itself: on Windows az is a batch file,
    and a bracket in the text ends its IF ( ... ) block."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "value.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        yield f"@{path}"


# ---------- parameters file ----------

def load_params(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def param(params: dict[str, Any], name: str, default: Any = "") -> Any:
    return params.get("parameters", {}).get(name, {}).get("value", default)


def set_param(params: dict[str, Any], name: str, value: Any) -> None:
    params.setdefault("parameters", {})[name] = {"value": value}


def save_params(path: Path, params: dict[str, Any]) -> None:
    path.write_text(json.dumps(params, indent=2) + "\n", encoding="utf-8")


# ---------- the pieces ----------

def tenants(az: Az, params: dict[str, Any]) -> tuple[str, str]:
    """(Azure tenant of the signed-in CLI, Microsoft 365 tenant from the parameters)."""
    azure = az.text("account", "show", "--query", "tenantId", "--output", "tsv").lower()
    m365 = (param(params, "m365TenantId") or azure).strip().lower()
    return azure, m365


def display_names(params: dict[str, Any]) -> tuple[str, str]:
    """What admins see in Entra (App registrations, Enterprise applications)."""
    prefix = str(param(params, "namePrefix", "miles") or "miles").strip()
    label = "Miles" if prefix.lower() == "miles" else f"Miles {prefix}"
    return label, f"{label} site grant"


def sign_in_audience(azure_tenant: str, m365_tenant: str) -> str:
    return "AzureADMyOrg" if azure_tenant == m365_tenant else "AzureADMultipleOrgs"


def permissions(include_private_channels: bool, path: Path = PERMISSIONS_FILE) -> dict[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    miles = list(data["miles"]) + (list(data["milesPrivateChannels"]) if include_private_channels else [])
    return {"miles": miles, "siteGrant": list(data["siteGrant"])}


def graph_role_ids(az: Az) -> dict[str, str]:
    roles = az.json("ad", "sp", "show", "--id", GRAPH_APP_ID, "--query", "appRoles") or []
    return {role["value"]: role["id"] for role in roles if role.get("value") and role.get("id")}


def required_access(names: Sequence[str], role_ids: dict[str, str]) -> list[dict[str, Any]]:
    unknown = [n for n in names if n not in role_ids]
    if unknown:
        raise SetupError(f"Unknown Microsoft Graph application permission(s): {', '.join(unknown)}")
    return [{"resourceAppId": GRAPH_APP_ID,
             "resourceAccess": [{"id": role_ids[n], "type": "Role"} for n in dict.fromkeys(names)]}]


def ensure_app(az: Az, app_id: str, display_name: str, audience: str) -> tuple[str, bool]:
    """(app ID, created?)."""
    if app_id:
        if az.try_json("ad", "app", "show", "--id", app_id) is None:
            raise SetupError(f"App registration {app_id} was not found in the signed-in (Azure) tenant. "
                             "Register it there, or leave its ID empty so this script creates it.")
        return app_id, False
    created = az.json("ad", "app", "create", "--display-name", display_name, "--sign-in-audience", audience)
    return created["appId"], True


def configure_app(az: Az, app_id: str, audience: str, access: list[dict[str, Any]]) -> None:
    with json_file(access) as manifest:
        az.text("ad", "app", "update", "--id", app_id, "--sign-in-audience", audience,
                "--identifier-uris", f"api://{app_id}", "--required-resource-accesses", manifest)


def ensure_service_principal(az: Az, app_id: str) -> bool:
    """True if it had to be created."""
    if az.try_json("ad", "sp", "show", "--id", app_id) is not None:
        return False
    az.json("ad", "sp", "create", "--id", app_id)
    return True


def fic_parameters(name: str, azure_tenant: str, subject: str, description: str) -> dict[str, Any]:
    return {"name": name, "issuer": f"https://login.microsoftonline.com/{azure_tenant}/v2.0",
            "subject": subject, "audiences": [TOKEN_EXCHANGE], "description": description}


def ensure_fic(az: Az, app_id: str, wanted: dict[str, Any]) -> str:
    """'added', 'updated' or 'unchanged'."""
    current = next((f for f in az.json("ad", "app", "federated-credential", "list", "--id", app_id) or []
                    if f.get("name") == wanted["name"]), None)
    if current and (current.get("subject"), current.get("issuer")) == (wanted["subject"], wanted["issuer"]):
        return "unchanged"
    with json_file(wanted) as body:
        if current is None:
            az.text("ad", "app", "federated-credential", "create", "--id", app_id, "--parameters", body)
            return "added"
        # A new resource group or subscription means new identities: point the credential at them.
        az.text("ad", "app", "federated-credential", "update", "--id", app_id,
                "--federated-credential-id", current.get("id") or wanted["name"], "--parameters", body)
        return "updated"


def has_secret_or_certificate(az: Az, app_id: str) -> bool:
    passwords = az.json("ad", "app", "credential", "list", "--id", app_id) or []
    certificates = az.json("ad", "app", "credential", "list", "--id", app_id, "--cert") or []
    return bool(passwords or certificates)


def ensure_redirect(az: Az, app_id: str, redirect_uri: str) -> None:
    """Add the consent page to the app's web reply addresses, keeping any others."""
    current = az.json("ad", "app", "show", "--id", app_id, "--query", "web.redirectUris") or []
    if redirect_uri not in current:
        az.text("ad", "app", "update", "--id", app_id, "--web-redirect-uris", *current, redirect_uri)


def consent_url(m365_tenant: str, app_id: str, redirect_uri: str = "") -> str:
    url = f"https://login.microsoftonline.com/{m365_tenant}/adminconsent?client_id={app_id}"
    return url + (f"&redirect_uri={quote(redirect_uri, safe='')}" if redirect_uri else "")


def exchange_commands(app_id: str, mailbox: str, name: str = "Miles") -> list[str]:
    """Exchange RBAC for Applications: Miles may read and move mail in the intake mailbox only.
    The object ID is the Miles app's in the Microsoft 365 tenant, which exists after consent."""
    scope = "Miles intake mailbox"
    return [
        "Connect-ExchangeOnline",
        f'New-ServicePrincipal -AppId {app_id} -ObjectId <Object ID of "{name}" in Enterprise applications, '
        f'Microsoft 365 tenant> -DisplayName "{name}"',
        f'New-ManagementScope -Name "{scope}" -RecipientRestrictionFilter "PrimarySmtpAddress -eq \'{mailbox}\'"',
        f'New-ManagementRoleAssignment -App {app_id} -Role "Application Mail.ReadWrite" -CustomResourceScope "{scope}"',
        f"Test-ServicePrincipalAuthorization -Identity {app_id} -Resource {mailbox}",
    ]


# ---------- commands ----------

def cmd_apps(az: Az, params_path: Path, out: Callable[[str], None] = print) -> dict[str, str]:
    params = load_params(params_path)
    azure, m365 = tenants(az, params)
    audience = sign_in_audience(azure, m365)
    miles_name, grant_name = display_names(params)
    wanted = permissions(bool(param(params, "allowPrivateChannels", False)))
    role_ids = graph_role_ids(az)
    apps = {
        "botAppId": (miles_name, wanted["miles"]),
        "siteGrantAppId": (grant_name, wanted["siteGrant"]),
    }
    ids: dict[str, str] = {}
    changed = False
    for key, (name, names) in apps.items():
        app_id, created = ensure_app(az, str(param(params, key) or "").strip(), name, audience)
        configure_app(az, app_id, audience, required_access(names, role_ids))
        sp_created = ensure_service_principal(az, app_id)
        ids[key] = app_id
        if created:
            set_param(params, key, app_id)
            changed = True
        out(f"{name}: {app_id} ({'created' if created else 'updated'}; {audience}"
            f"{'; service principal created' if sp_created else ''})")
    if changed:
        save_params(params_path, params)
        out(f"Saved the new app IDs to {params_path}.")
    out("The admin-consent links are printed at the end of the deploy.")
    return ids


def cmd_finish(az: Az, params_path: Path, bot_identity: str, site_grant_identity: str, web_host: str = "",
               out: Callable[[str], None] = print) -> bool:
    """False if an app still has a secret or certificate."""
    params = load_params(params_path)
    azure, m365 = tenants(az, params)
    redirect = f"https://{web_host}{CONSENT_PATH}" if web_host else ""
    clean = True
    pairs = [
        ("botAppId", BOT_FIC, bot_identity, "Miles web app bot identity (no client secret)"),
        ("siteGrantAppId", SITE_GRANT_FIC, site_grant_identity, "Miles site-grant service identity (no client secret)"),
    ]
    for key, name, subject, description in pairs:
        app_id = str(param(params, key) or "").strip()
        if not app_id or not subject:
            out(f"{key}: skipped (no app ID or identity yet).")
            continue
        outcome = ensure_fic(az, app_id, fic_parameters(name, azure, subject, description))
        out(f"{key}: federated credential '{name}' {outcome}.")
        if redirect:
            ensure_redirect(az, app_id, redirect)
        if has_secret_or_certificate(az, app_id):
            clean = False
            out(f"WARNING: {key} {app_id} has a client secret or certificate. Remove it (CHK-05).")

    bot_app, grant_app = (str(param(params, k) or "").strip() for k in ("botAppId", "siteGrantAppId"))
    if bot_app:
        where = "the Microsoft 365 tenant" if azure != m365 else "your tenant"
        out(f"\nNEXT, in {where}:")
        out("1. A Global Administrator (or Privileged Role Administrator) opens each link and accepts.")
        out("   Open them again whenever the Graph permission list changes (e.g. private channels on).")
        miles_name, grant_name = display_names(params)
        width = len(grant_name) + 1
        out(f"   {miles_name + ':':<{width}} {consent_url(m365, bot_app, redirect)}")
        if grant_app:
            out(f"   {grant_name + ':':<{width}} {consent_url(m365, grant_app, redirect)}")
        mailbox = str(param(params, "intakeMailbox") or "<intake mailbox>")
        out("2. An Exchange admin then runs, in PowerShell (takes up to 2 hours to apply):")
        for line in exchange_commands(bot_app, mailbox, miles_name):
            out(f"   {line}")
    return clean


def main(argv: Sequence[str] | None = None, az: Az | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    apps = sub.add_parser("apps", help="create or update the app registrations (before the deploy)")
    apps.add_argument("params", type=Path)
    finish = sub.add_parser("finish", help="trust the managed identities and print the next steps (after the deploy)")
    finish.add_argument("params", type=Path)
    finish.add_argument("--bot-identity", required=True, help="principal ID of the bot managed identity")
    finish.add_argument("--site-grant-identity", default="", help="principal ID of the site-grant managed identity")
    finish.add_argument("--web-host", default="", help="host name of the Miles web app (for the consent page)")
    args = parser.parse_args(argv)
    az = az or Az()
    try:
        if args.command == "apps":
            cmd_apps(az, args.params)
        else:
            cmd_finish(az, args.params, args.bot_identity, args.site_grant_identity, args.web_host)
    except SetupError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        if not isinstance(error, AzNotFound):
            print("If you may not create app registrations in the Azure tenant, ask an admin to run this "
                  "script, or to give you the Application Developer role.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
