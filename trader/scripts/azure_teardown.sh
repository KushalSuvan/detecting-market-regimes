#!/usr/bin/env bash
# Delete everything azure_demo.sh created (one resource group). Irreversible.
set -euo pipefail
source .azure-demo.env
read -rp "Delete resource group $RG and everything in it? [y/N] " ok
[[ "$ok" == "y" ]] || { echo "cancelled"; exit 1; }
az group delete -n "$RG" --yes
echo "deleted $RG"
az group exists -n "$RG"   # prints false once it's gone
