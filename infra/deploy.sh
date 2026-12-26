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
# (quickstart §3).
#
# SKIP_APP_SETUP=1 uses botAppId and siteGrantAppId from the parameters file as they are
# (for when someone else manages the app registrations).
set -euo pipefail

PARAMS="${1:?usage: deploy.sh <parameters.json> [--infra]}"
MODE="${2:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

meta() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['metadata'][sys.argv[2]])" "$PARAMS" "$1"; }
param() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['parameters'].get(sys.argv[2], {}).get('value', ''))" "$PARAMS" "$1"; }

SUBSCRIPTION="$(meta subscriptionId)"
RG="$(meta resourceGroup)"
LOCATION="$(param location)"

az account set --subscription "$SUBSCRIPTION"
AZURE_TENANT="$(az account show --query tenantId --output tsv)"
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
  # Creates "<prefix>-miles" and "<prefix>-miles-site-grant" if their IDs are empty and writes
  # the IDs into $PARAMS; sets the sign-in audience, api:// URI and Graph permission list.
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

out() { python3 -c "import json,sys; print(json.loads(sys.argv[1])[sys.argv[2]]['value'])" "$OUT" "$1"; }
WEB_APP="$(out webAppName)"
SITE_GRANT_APP="$(out siteGrantWebAppName)"
echo "Web app:           $(out webAppHostName)"
echo "Foundry project:   $(out foundryProjectEndpoint)"
echo "SQL server:        $(out sqlServerFqdn)"
echo "Search:            $(out searchEndpoint)"
echo "Web app identity:  $(out webAppPrincipalId)   <- grant SQL roles (quickstart §4)"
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
( cd "$ROOT" && git ls-files -z src agent specs/000-platform/contracts pyproject.toml \
    | xargs -0 -I{} cp --parents {} "$STAGE" )
# App Service's Oryx build installs from requirements.txt; derive it from pyproject.toml.
python3 - "$ROOT/pyproject.toml" > "$STAGE/requirements.txt" <<'PY'
import sys, tomllib
for dep in tomllib.load(open(sys.argv[1], "rb"))["project"]["dependencies"]:
    print(dep)
PY
( cd "$STAGE" && zip -qr "$STAGE/app.zip" . -x app.zip )
# One package, two apps: the Miles service, and the site-grant service with its own identity.
az webapp deploy --resource-group "$RG" --name "$WEB_APP" --src-path "$STAGE/app.zip" --type zip --output none
if [ -n "$SITE_GRANT_APP" ]; then
  az webapp deploy --resource-group "$RG" --name "$SITE_GRANT_APP" --src-path "$STAGE/app.zip" --type zip --output none
fi
echo "Done. Next: the Microsoft 365 admins follow the NEXT steps printed above (quickstart §3),"
echo "      then python scripts/db_apply.py db/schema.sql, scripts/seed.py, scripts/publish_agent.py"
echo "      (and scripts/publish_agent.py --fast if fastModelName is set)."
