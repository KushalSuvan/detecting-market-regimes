# Spec 002: Fake Binance (test harness)

Status: **NOT STARTED** · Constitution: [../constitution.md](../constitution.md)

## Purpose
A local WebSocket and REST server that imitates Binance's depth stream and snapshot endpoint, with faults we can trigger on purpose. All the ingestor's acceptance criteria are tested against it.

## Questions to resolve when we write this spec
- Which fault scenarios do we need: disconnect, skipped IDs, 429/418, malformed frames, slow responses?
- Do we generate a synthetic book, or replay a recorded real session?
- How does a test control it: a control endpoint, or scripted scenarios?
