#!/usr/bin/env bash
# Deploy Miles into ONE resource group and push the service code (FR-PLT-014, FR-PLT-017).
#
#   ./infra/deploy.sh infra/main.parameters.json            # app registrations + infra + code
#   ./infra/deploy.sh infra/main.parameters.json --infra    # app registrations + infra only
#
# Sign in first with `az login --tenant <Azure tenant ID>`. The subscription, the managed
# identities and Miles's two app registrations all live in the Azure tenant. Teams, Planner,
# Exchange, SharePoint and the users are in `m365TenantId`, which may be the same tenant or
# another one (R-24). One run does everything here; the Microsoft 365 admins then follow
# the next steps it prints: two consent links and the intake mailbox's Exchange commands
# (quickstart §3). It ends with the database and agent commands, values filled in (§4, §5).
#
# Runs in bash on Linux and macOS, and in Git Bash on Windows.
#
# SKIP_APP_SETUP=1 uses botAppId and siteGrantAppId from the parameters file as they are
# (for when someone else manages the app registrations).
set -euo pipefail

PARAMS="${1:?usage: deploy.sh <parameters.json> [--infra]}"
MODE="${2:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# On Windows, Python and az end each line they print with \r\n, and Git Bash keeps the \r:
# strip it, or the subscription ID and every other value carry it into the next command.
nocr() { tr -d '\r'; }
meta() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['metadata'][sys.argv[2]])" "$PARAMS" "$1" | nocr; }
param() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['parameters'].get(sys.argv[2], {}).get('value', ''))" "$PARAMS" "$1" | nocr; }

SUBSCRIPTION="$(meta subscriptionId)"
RG="$(meta resourceGroup)"
LOCATION="$(param location)"

az account set --subscription "$SUBSCRIPTION"
AZURE_TENANT="$(az account show --query tenantId --output tsv | nocr)"
M365_TENANT="$(param m365TenantId)"
M365_TENANT="${M365_TENANT:-$AZURE_TENANT}"
lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
if [ "$(lower "$M365_TENANT")" = "$(lower "$AZURE_TENANT")" ]; then
  echo "One tenant: $AZURE_TENANT"
else
  echo "Azure tenant:          $AZURE_TENANT   (subscription, identities, app registrations)"
  echo "Microsoft 365 tenant:  $M365_TENANT   (Teams, Planner, Exchange, SharePoint, users)"
fi

if [ "${SKIP_APP_SETUP:-0}" != "1" ]; then
  echo "App registrations (in the Azure tenant) ..."
  # Creates "Miles" and "Miles site grant" ("Miles <prefix>" and "Miles <prefix> site grant"
  # for another namePrefix) if their IDs are empty and writes the IDs into $PARAMS; sets the
  # sign-in audience, api:// URI and Graph permission list.
  python3 "$ROOT/scripts/setup_apps.py" apps "$PARAMS"
fi

az group create --name "$RG" --location "$LOCATION" --output none

echo "Deploying infrastructure to $RG ..."
OUT="$(az deployment group create \
  --resource-group "$RG" \
  --name "miles-$(date +%Y%m%d%H%M%S)" \
  --template-file "$ROOT/infra/main.bicep" \
  --parameters "@$PARAMS" \
  --query properties.outputs --output json)"

out() { printf '%s' "$OUT" | python3 -c "import json,sys; print(json.load(sys.stdin)[sys.argv[1]]['value'])" "$1" | nocr; }
WEB_APP="$(out webAppName)"
SITE_GRANT_APP="$(out siteGrantWebAppName)"
echo "Web app:           $(out webAppHostName)"
echo "Foundry project:   $(out foundryProjectEndpoint)"
echo "SQL server:        $(out sqlServerFqdn)   (database: $(out sqlDatabaseName))"
echo "Search:            $(out searchEndpoint)"
echo "Web app identity:  $WEB_APP ($(out webAppPrincipalId))   <- SQL roles in quickstart §4"
echo "Scheduler identity: $(out schedulerPrincipalId)"
echo "Bot identity:      $(out botIdentityClientId)   <- the bot app trusts it; no client secret (R-18)"
echo "Site-grant app:    ${SITE_GRANT_APP:-(not yet: needs botAppId and siteGrantAppId)}"

if [ -n "$(param botAppId)" ]; then
  # Each app registration trusts its managed identity (issuer: the Azure tenant), so Teams,
  # Graph and the site grant need no secret (FR-PLT-014, R-18, R-24). Idempotent; repoints
  # the credentials after a move to a new resource group. Warns if an app has a secret.
  # Also prints the two admin-consent links and the Exchange commands for the intake mailbox.
  python3 "$ROOT/scripts/setup_apps.py" finish "$PARAMS" \
    --bot-identity "$(out botIdentityPrincipalId)" \
    --site-grant-identity "$(out siteGrantIdentityPrincipalId)" \
    --web-host "$(out webAppHostName)"
else
  echo "NOTE: botAppId is empty, so the bot, its Teams channel, the scheduler and the site-grant"
  echo "      service were not deployed. Run without SKIP_APP_SETUP, or set the app IDs."
fi

[ "$MODE" = "--infra" ] && exit 0

echo "Deploying service code ..."
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir "$STAGE/app"
( cd "$ROOT" && git ls-files -z src agent specs/000-platform/contracts pyproject.toml \
    | xargs -0 -I{} cp --parents {} "$STAGE/app" )
# App Service's Oryx build installs from requirements.txt; derive it from pyproject.toml.
python3 - "$ROOT/pyproject.toml" "$STAGE/app/requirements.txt" <<'PY'
import sys, tomllib
deps = tomllib.load(open(sys.argv[1], "rb"))["project"]["dependencies"]
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(deps) + "\n")
PY
# Each app answers GET /healthz with this version once the new code runs.
VERSION="$(git -C "$ROOT" describe --always --dirty --exclude '*')-$(date -u +%Y%m%d%H%M%S)"
echo "$VERSION" > "$STAGE/app/build.txt"
# Zipped by Python, not zip: Git Bash on Windows has no zip.
( cd "$STAGE/app" && python3 -m zipfile -c ../app.zip . )
# --async: installing the packages can take longer than the 4 minutes App Service gives one request.
# So az uploads, then watches until the app has started.
push_code() {
  echo "Uploading $VERSION to $1 (App Service installs the packages, then starts it; allow about 5 minutes) ..."
  if az webapp deploy --resource-group "$RG" --name "$1" --src-path "$STAGE/app.zip" --type zip \
    --async true --track-status true --output none; then return; fi
  # az also gives up on an app that starts late, as a new one can: App Service holds an app back
  # for a while when it crashed before it had any code. So ask the app itself.
  echo "az reported a problem. Asking $1 itself whether it runs $VERSION (up to 5 minutes) ..."
  for _ in $(seq 30); do
    if [ "$(curl --silent --max-time 10 "https://$1.azurewebsites.net/healthz")" = "ok $VERSION" ]; then
      echo "It does, so the deploy goes on."
      return
    fi
    sleep 10
  done
  echo "It doesn't. See why: az webapp log startup show --resource-group $RG --name $1" >&2
  return 1
}
# One package, two apps: the Miles service, and the site-grant service with its own identity.
push_code "$WEB_APP"
if [ -n "$SITE_GRANT_APP" ]; then push_code "$SITE_GRANT_APP"; fi

SQL_SERVER="$(out sqlServerName)"
FAST="$(out fastDeploymentName)"
cat <<EOF
Done. Next:
  1. The Microsoft 365 admins follow the NEXT steps printed above (quickstart §3).
  2. The database (quickstart §4), signed in to the Azure tenant as a member of the SQL
     admin group:
       export MILES_SQL_SERVER=$(out sqlServerFqdn) MILES_SQL_DATABASE=$(out sqlDatabaseName) MILES_RESOURCE_GROUP=$RG
       python scripts/db_apply.py db/schema.sql
       python scripts/db_apply.py --grant $WEB_APP
     If the database's firewall refuses this computer, db_apply.py prints the command that
     lets it in. When you're done, close it again:
       az sql server firewall-rule delete --resource-group $RG --server $SQL_SERVER --name deploy-computer
  3. The agent (quickstart §5):
       export FOUNDRY_PROJECT_ENDPOINT=$(out foundryProjectEndpoint) FOUNDRY_CHAT_DEPLOYMENT=$(out chatDeploymentName)
       python scripts/publish_agent.py
EOF
if [ -n "$FAST" ]; then
  echo "       FOUNDRY_FAST_DEPLOYMENT=$FAST python scripts/publish_agent.py --fast"
fi
