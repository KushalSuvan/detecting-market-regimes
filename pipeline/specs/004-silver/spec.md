# Spec 004: Silver (parse, deduplicate, sequence check, segments)

Status: **NOT STARTED** · Constitution: [../constitution.md](../constitution.md)

## Purpose
Turn raw envelopes into typed, deduplicated diff events and snapshots, using DECIMAL types. Check U/u continuity, and assign segment IDs to each gap-free stretch anchored by a snapshot. Record every quality issue in a table.

## Questions to resolve when we write this spec
- Deduplication key: (symbol, U, u)?
- Should bids and asks be exploded into one row per level, or kept as arrays?
- Late data: how long should the watermark be?
- What does the quality table contain: gaps, duplicates, crossed books, latency?
