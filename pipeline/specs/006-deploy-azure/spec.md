# Spec 006: Azure deployment

Status: **NOT STARTED** · Constitution: [../constitution.md](../constitution.md)

## Purpose
Infrastructure as code for the resource group, ADLS Gen2 storage, a B1s VM running the ingestor container, and a managed identity. Later, Databricks jobs.

## Questions to resolve when we write this spec
- Bicep or Terraform? (Bicep for now: Azure-native, no state file to manage.)
- Container registry: GitHub Container Registry (free) or Azure Container Registry (paid)?
- How do we update the VM: pull a new image when a git tag is pushed?
- Which features does the Students subscription allow, and what are its quotas?
