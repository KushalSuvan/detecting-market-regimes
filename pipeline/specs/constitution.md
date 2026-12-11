# Project Constitution

Rules that apply to every spec, plan and line of code in this repo.
A spec that breaks one of these rules is wrong, even if it has been approved. To change a rule, edit this file first, and say why.

## P1. Bronze is ground truth
- Bronze is append-only. Nothing is ever updated, deleted or "fixed".
- The raw payload is stored **byte-for-byte as received**, as a string. It is never re-serialized.
- Metadata is added only in an **envelope** around the payload, never inside it.

## P2. Everything downstream can be rebuilt
- Silver must be fully rebuildable from bronze, and gold from silver.
- Each job must give the same output when run twice on the same input (idempotent).
- Fixing a bug means changing the code and replaying, never patching data by hand.

## P3. Separation of concerns
- Ingestors have **no Spark dependency**. Spark jobs **never open websockets**.
- An ingestor only does three things: receive, wrap in an envelope, and persist durably. It may *read* fields of a message to make control decisions (for example, to trigger a resync), but it never changes what it stores.

## P4. Numbers are exact
- Prices and quantities are never stored or computed as floating point.
- Use the original string in bronze and `Decimal` / `DECIMAL(38,18)` in silver and gold.

## P5. Gaps are data, not secrets
- Every gap in the update-ID sequence, reconnect, duplicate and malformed record is detected and **recorded in a queryable table**.
- No layer silently fills or hides a gap.

## P6. Time has two clocks
- Every record keeps the exchange time (`E`) **and** our receive time (`ingest_ts`, UTC).
- Neither clock may be replaced with the other.

## P7. Local first, cloud second
- Every component runs end to end on a laptop, writing to local disk, before it is deployed.
- Cloud-specific code sits behind a thin storage interface.

## P8. Fits Azure for Students
- Region: **Central India**.
- The always-on parts must fit on a B1s VM (1 vCPU, 1 GB RAM).
- Spark runs on a schedule, not 24/7, unless a spec explicitly justifies the cost.

## P9. Spec-driven
- No code without an approved spec.
- Behaviour changes go into the spec first, then the code.
- Every acceptance criterion has an automated test, or a written manual check.
