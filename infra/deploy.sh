#!/usr/bin/env bash
# Deploy Miles into ONE resource group and push the service code (FR-PLT-014, FR-PLT-017).
#
#   ./infra/deploy.sh infra/main.parameters.json            # infra + code
#   ./infra/deploy.sh infra/main.parameters.json --infra    # infra only
#
# Run it twice on a new environment: first with botAppId "", then again after the app
# registration exists (quickstart §3.1) to add the bot, its Teams channel and the scheduler.
set -euo pipefail

PARAMS="${1:?usage: deploy.sh <parameters.json> [--infra]}"
MODE="${2:-}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

meta() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['metadata'][sys.argv[2]])" "$PARAMS" "$1"; }
param() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['parameters'][sys.argv[2]]['value'])" "$PARAMS" "$1"; }

SUBSCRIPTION="$(meta subscriptionId)"
RG="$(meta resourceGroup)"
LOCATION="$(param location)"

az account set --subscription "$SUBSCRIPTION"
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
echo "Web app:           $(out webAppHostName)"
echo "Foundry project:   $(out foundryProjectEndpoint)"
echo "SQL server:        $(out sqlServerFqdn)"
echo "Search:            $(out searchEndpoint)"
echo "Key Vault:         $(out keyVaultName)"
echo "Web app identity:  $(out webAppPrincipalId)   <- grant Graph app permissions + SQL roles (quickstart §3, §4)"
echo "Scheduler identity: $(out schedulerPrincipalId)"
if [ "$(out botEnabled)" != "True" ] && [ "$(out botEnabled)" != "true" ]; then
  echo "NOTE: botAppId is empty. Create the app registration (quickstart §3.1), put its secret in"
  echo "      Key Vault as 'bot-client-secret', set botAppId and run this script again."
fi

[ "$MODE" = "--infra" ] && exit 0

echo "Deploying service code to $WEB_APP ..."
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
az webapp deploy --resource-group "$RG" --name "$WEB_APP" --src-path "$STAGE/app.zip" --type zip --output none
echo "Done. Next: python scripts/db_apply.py db/schema.sql, scripts/seed.py, scripts/publish_agent.py"
