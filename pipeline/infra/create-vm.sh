#!/usr/bin/env bash
set -euo pipefail
RG=pipeline-rg
VM=pipeline-vm
SIZE=${SIZE:-Standard_B2s}
DEPLOY_KEY=~/.ssh/pipeline_deploy
MY_KEY=${MY_KEY:-~/.ssh/id_rsa.pub}

[ -f "$DEPLOY_KEY" ] || ssh-keygen -t ed25519 -N "" -C pipeline-deploy -f "$DEPLOY_KEY"

az group create -n "$RG" -l centralindia -o none
az vm create -g "$RG" -n "$VM" --image Ubuntu2404 --size "$SIZE" \
  --admin-username azureuser --ssh-key-values "$MY_KEY" "$DEPLOY_KEY.pub" \
  --custom-data infra/cloud-init.yml --public-ip-sku Standard -o none
az vm open-port -g "$RG" -n "$VM" --port 3000 -o none

IP=$(az vm show -d -g "$RG" -n "$VM" --query publicIps -o tsv)
echo "VM ready at $IP. Set the GitHub secrets with:"
echo "  gh secret set VM_HOST --body $IP"
echo "  gh secret set VM_USER --body azureuser"
echo "  gh secret set VM_SSH_KEY < $DEPLOY_KEY"
echo "Delete everything later with:  az group delete -n $RG"
