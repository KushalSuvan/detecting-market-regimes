# ADR-0005: Rolling retention on the laptop (storage-saving mode)
Status: Accepted · 2026-11-30
**Context:** The laptop's disk is full. The goal for now is to show the pipeline *running*, not to build up a dataset.
**Decision:** Keep only the last `RETENTION_HOURS` (default 2) of data. Landing files are deleted 30 min after bronze loads them. Bronze rows older than the cutoff are deleted. Every table is VACUUMed to 0 hours after each cycle.
**Consequences:** This **knowingly breaks P1** (bronze kept forever): data can't be replayed beyond 2 h. No time travel. When this runs on Azure with cheap blob storage, set `RETENTION_HOURS=0` to go back to keeping everything.
