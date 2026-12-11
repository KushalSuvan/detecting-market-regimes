# ADR-0001: Spark (PySpark + Delta), not Flink
Status: Accepted · 2026-11-27
**Context:** We need a medallion lakehouse that can replay from bronze, on Azure, using Python.
**Decision:** Use Spark Structured Streaming and Delta Lake.
**Why:** Delta is native to Spark, replaying data is just a batch job, and PySpark is a first-class API. Azure has no managed Flink service since HDInsight on AKS was retired.
**Consequences:** Order book reconstruction, which is sequential and stateful, runs as a grouped pandas function for each (symbol, segment) rather than as true per-event streaming.
