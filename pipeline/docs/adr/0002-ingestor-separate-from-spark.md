# ADR-0002: Run the ingestor as a separate process from Spark
Status: Accepted · 2026-11-27
**Context:** Market data has to be captured live. Processing can catch up later.
**Decision:** A small asyncio service, with no Spark dependency, writes raw envelopes to files.
**Consequences:** Ingestion stays always on and cheap, and Spark can run on a schedule. Two codebases with a data contract between them (`contracts/`).
