# Spec 003: Bronze (landing → bronze Parquet)

Status: **NOT STARTED** · Constitution: [../constitution.md](../constitution.md)

## Purpose
Append every landing envelope to a bronze Parquet table without changes, adding only lineage columns (source file, load time).

## Questions to resolve when we write this spec
- Auto Loader (Databricks) or a plain file stream (local)? We need one abstraction that covers both.
- Partition by ingest_date and kind?
- How do we handle unreadable gzip files: quarantine them, while still recording them?
- Retention: keep forever (yes, by P1), but which storage tier?
