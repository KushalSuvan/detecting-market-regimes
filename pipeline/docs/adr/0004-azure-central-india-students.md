# ADR-0004: Azure for Students in Central India
Status: Accepted · 2026-11-27
**Context:** The subscription restricts regions and credit. Binance blocks US IP addresses but serves India.
**Decision:** Use Central India. The ingestor runs on a B1s VM, and Spark runs locally first, moving to Databricks on a schedule later.
**Consequences:** About 100 ms of latency to Binance in Tokyo, which is acceptable for historical capture. The always-on footprint must fit in 1 vCPU and 1 GB of RAM.
