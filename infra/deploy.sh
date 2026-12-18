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
echo "Web app identity:  $(out webAppPrincipalId)   <- grant SQL roles (quickstart §4)"
echo "Scheduler identity: $(out schedulerPrincipalId)"
echo "Bot identity:      $(out botIdentityClientId)   <- the bot app trusts it; no client secret (R-18)"
BOT_APP_ID="$(param botAppId)"
if [ -z "$BOT_APP_ID" ]; then
  echo "NOTE: botAppId is empty. Create the app registration (quickstart §3.1) with NO client"
  echo "      secret, set botAppId and run this script again."
else
  # Federated identity credential: the bot app registration trusts the bot managed identity,
  # so the Agents SDK and Graph calls need no secret (FR-PLT-014, R-18). Idempotent.
  TENANT="$(param tenantId)"
  FIC_NAME="miles-bot-identity"
  SUBJECT="$(out botIdentityPrincipalId)"
  FIC_JSON="$(python3 - "$TENANT" "$SUBJECT" "$FIC_NAME" <<'PY'
import json, sys
tenant, subject, name = sys.argv[1:]
print(json.dumps({"name": name, "issuer": f"https://login.microsoftonline.com/{tenant}/v2.0",
                  "subject": subject, "audiences": ["api://AzureADTokenExchange"],
                  "description": "Miles web app bot identity (no client secret)"}))
PY
)"
  CURRENT="$(az ad app federated-credential list --id "$BOT_APP_ID" --query "[?name=='$FIC_NAME'].subject" -o tsv)"
  if [ -z "$CURRENT" ]; then
    az ad app federated-credential create --id "$BOT_APP_ID" --parameters "$FIC_JSON" --output none
    echo "Federated credential '$FIC_NAME' added to the bot app."
  elif [ "$CURRENT" != "$SUBJECT" ]; then
    # A new resource group or subscription means a new bot identity: point the credential at it.
    az ad app federated-credential update --id "$BOT_APP_ID" --federated-credential-id "$FIC_NAME" \
      --parameters "$FIC_JSON" --output none
    echo "Federated credential '$FIC_NAME' now trusts the new bot identity."
  fi
  if [ -n "$(az ad app credential list --id "$BOT_APP_ID" --query '[].keyId' -o tsv)" ]; then
    echo "WARNING: the bot app registration still has a client secret or certificate. Remove it (CHK-05)."
  fi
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
echo "      (and scripts/publish_agent.py --fast if fastModelName is set)."
