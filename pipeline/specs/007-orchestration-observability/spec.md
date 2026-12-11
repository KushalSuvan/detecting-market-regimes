# Spec 007: Orchestration and observability

Status: **NOT STARTED** · Constitution: [../constitution.md](../constitution.md)

## Purpose
Scheduling the Spark jobs, table maintenance (OPTIMIZE and VACUUM, but never VACUUM bronze below retention), health checks and alerting within free-tier limits.

## Questions to resolve when we write this spec
- Scheduler: cron on the VM, Databricks Jobs, or GitHub Actions?
- Alerting: Azure Monitor free tier, or a simple uptime ping service?
- Which data freshness and quality SLOs do we commit to?
