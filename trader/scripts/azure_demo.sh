#!/usr/bin/env bash
# Deploy to Azure Functions, run one cycle right away, and save the evidence.
# Usage: bash scripts/azure_demo.sh            (asks for your testnet keys)
# Tear down afterwards with: bash scripts/azure_teardown.sh
set -euo pipefail

LOC="${LOC:-centralindia}"            # must be a Flex Consumption region: az functionapp list-flexconsumption-locations -o table
SUFFIX="$RANDOM$RANDOM"
RG="trader-demo-rg"
ST="traderst${SUFFIX:0:10}"           # lowercase, 3-24 chars, globally unique
APP="trader-demo-${SUFFIX:0:10}"
OUT="evidence/azure-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT"
printf 'RG=%s\nST=%s\nAPP=%s\nLOC=%s\n' "$RG" "$ST" "$APP" "$LOC" > .azure-demo.env

read -rp  "Binance TESTNET API key: " KEY
read -rsp "Binance TESTNET secret: " SECRET; echo

echo "== creating resources in $LOC"
az group create -n "$RG" -l "$LOC" -o none
az storage account create -n "$ST" -g "$RG" -l "$LOC" --sku Standard_LRS -o none
az functionapp create -g "$RG" -n "$APP" --storage-account "$ST" \
  --flexconsumption-location "$LOC" --runtime python --runtime-version 3.14 -o none

CONN=$(az storage account show-connection-string -n "$ST" -g "$RG" -o tsv)
az functionapp config appsettings set -g "$RG" -n "$APP" -o none --settings \
  TRADER_MODE=test BINANCE_API_KEY="$KEY" BINANCE_SECRET="$SECRET" \
  TRADER_STORAGE_CONNECTION="$CONN" TRADER_CONTAINER=trader-state

echo "== publishing"
uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt -q
func azure functionapp publish "$APP" | tee "$OUT/publish.log"

echo "== triggering one run now"
HOST=$(az functionapp show -g "$RG" -n "$APP" --query defaultHostName -o tsv)
MASTER=$(az functionapp keys list -g "$RG" -n "$APP" --query masterKey -o tsv)
sleep 30   # give the new deployment a moment to load
curl -sS -X POST "https://$HOST/admin/functions/hourly_cycle" \
  -H "x-functions-key: $MASTER" -H "Content-Type: application/json" -d '{"input":""}' \
  -w "trigger HTTP %{http_code}\n" | tee "$OUT/trigger.log"

echo "== waiting for the run, then downloading state and trades"
sleep 60
az functionapp show -g "$RG" -n "$APP" \
  --query "{name:name, region:location, state:state, host:defaultHostName, kind:kind}" -o json > "$OUT/function_app.json"
az storage blob list --connection-string "$CONN" -c trader-state -o table | tee "$OUT/blobs.txt"
for b in state/test/state.json state/test/trades.csv; do
  az storage blob download --connection-string "$CONN" -c trader-state -n "$b" \
    -f "$OUT/$(basename "$b")" -o none 2>/dev/null && echo "saved $b" || echo "no $b yet"
done

echo
echo "Evidence saved in $OUT. Now take screenshots in the Azure portal:"
echo "  Function App '$APP' -> Overview, and -> hourly_cycle -> Invocations (open the run's log)"
echo "Then delete everything: bash scripts/azure_teardown.sh"
