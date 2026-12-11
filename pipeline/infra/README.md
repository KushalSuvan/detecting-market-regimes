# infra

Minimal deployment: **one Azure VM running `docker compose`**, updated by GitHub Actions on every push to `main`.

```
git push ──► GitHub Actions (.github/workflows/deploy.yml)
               1. rsync the repo to the VM   (data/ and logs/ on the VM are left alone)
               2. ssh: docker compose up -d --build   (only changed services restart)
```

## One-time setup
```bash
az login
SIZE=Standard_B2s infra/create-vm.sh     # creates the VM, installs Docker, prints the 3 secrets to set
gh secret set VM_HOST ...                # copy the three lines it prints
git push                                 # first deploy
```
Grafana (the uptime dashboard): `http://<VM IP>:3000`

## Files
| File | What |
|---|---|
| [create-vm.sh](create-vm.sh) | Resource group + Ubuntu VM in Central India, SSH keys, port 3000 open |
| [cloud-init.yml](cloud-init.yml) | Runs on first boot: installs Docker |
| [../.github/workflows/deploy.yml](../.github/workflows/deploy.yml) | The deploy pipeline |

## Costs and cleanup
B2s (2 vCPU, 4 GB) is needed because Spark wants ~2 GB; the free B1s has 1 GB.
Stop paying for compute while not needed: `az vm deallocate -g pipeline-rg -n pipeline-vm`.
Delete everything: `az group delete -n pipeline-rg`.

## Not yet (spec 006)
ADLS Gen2 storage for the lake, managed identity, Bicep templates instead of the script.
