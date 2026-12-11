# ADR-0003: Write landing files straight to ADLS, without Event Hubs
Status: Accepted · 2026-11-27
**Context:** We're on an Azure for Students budget.
**Decision:** The ingestor writes rotating gzip JSONL files (fsynced every 1 s), and an uploader copies them to ADLS Gen2.
**Consequences:** About $0 for transport. A crash can lose up to about 1 s of data, and the gap is visible downstream. Event Hubs can be added later without changing bronze.
