# Spec 005: Gold (reconstructed book and features)

Status: **NOT STARTED** · Constitution: [../constitution.md](../constitution.md)

## Purpose
Reconstruct the order book inside each valid segment, then publish top of book, spread, mid price, depth within N basis points, order book imbalance, and full book snapshots every 1 s.

## Questions to resolve when we write this spec
- How deep should the stored snapshots be: full book or top N levels?
- What output frequency: 1 s, 100 ms?
- Which features do consumers actually need?
- Cost: how often should the Spark schedule run?
