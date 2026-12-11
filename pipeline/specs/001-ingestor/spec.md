# Spec 001: Binance Spot Order Book Ingestor

Status: **APPROVED, using the §9 defaults** · v0 built, simplified for teaching (2026-12-01): FR-1–5, 7, 9–10 as one synchronous file, one gzip per minute. Dropped for simplicity: fsync, crash recovery of `.part` files (FR-11), retry/backoff. Still to build: FR-6, 8, 11–13 and the NFRs.
Owner: you · Constitution: [../constitution.md](../constitution.md)

## 1. Why
We need a continuous, complete and unaltered record of the Binance spot order book for a set of symbols. Without it, bronze, silver and gold cannot exist.

Market data that isn't captured live is lost for good. Every downstream layer can be replayed; this one cannot. So the ingestor's priorities, in order, are:

1. Don't lose data.
2. Don't alter data.
3. Make every loss visible.

## 2. Scope
**In scope**
- The diff depth WebSocket stream (`<symbol>@depth@100ms`).
- REST depth snapshots (`/api/v3/depth`, `limit=5000`).
- Exchange server-time probes.
- Durable local files, and uploading them to ADLS Gen2.

**Out of scope** (handled by later specs)
- Parsing into typed columns, validation, deduplication and order book reconstruction (Spark).
- Futures, trades and klines.
- Alerting infrastructure.

## 3. Definitions
- **Frame**: one WebSocket text message, exactly as received.
- **Snapshot**: one REST depth response body, exactly as received.
- **Envelope**: our JSON wrapper around a frame or a snapshot (see section 6).
- **Connection (`conn_id`)**: one WebSocket session, from open to close.
- **Gap**: two consecutive diff events for a symbol where `next.U != prev.u + 1`.

## 4. Functional requirements

### Receiving data
| ID | Requirement |
|---|---|
| FR-1 | Subscribe to the combined stream `wss://stream.binance.com:9443/stream?streams=<s1>@depth@100ms/<s2>@depth@100ms...` for the configured symbols. |
| FR-2 | Store every frame received, of any type, including ones we don't recognise. Never drop a frame because it failed to parse. |
| FR-3 | Take a REST snapshot for a symbol when that symbol's first diff frame arrives on a new connection. This guarantees the diff buffer overlaps the snapshot. |
| FR-4 | Take a REST snapshot for each symbol every `SNAPSHOT_INTERVAL` (default 10 min). These are resync anchors for downstream reconstruction. |
| FR-5 | *Control-only parse:* read `U` and `u` from each diff. If a gap is seen, trigger a snapshot for that symbol within 5 s. Never change the stored frame. Log and count the gap. |
| FR-6 | Every `TIME_PROBE_INTERVAL` (default 60 s), call `GET /api/v3/time` and store the result as an envelope (`kind=server_time`). This lets us measure clock offset. |

### Staying connected
| ID | Requirement |
|---|---|
| FR-7 | Reply to server pings (the library does this). On disconnect, reconnect with exponential backoff and jitter: 0.5 s, then 1 s, 2 s, and so on, capped at 30 s. |
| FR-8 | Binance closes connections after 24 h. Before that, at `ROLLOVER_AFTER` (default 23 h), open a new connection **before** closing the old one. The two will overlap and produce duplicate frames; that's expected, and silver removes them. |

### Writing files
| ID | Requirement |
|---|---|
| FR-9 | Append envelopes as JSON Lines to a local `.jsonl.part` file, then flush and `fsync` it at least every `FSYNC_INTERVAL` (default 1 s). |
| FR-10 | Close the current file every `ROTATE_INTERVAL` (default 60 s) or when it reaches 64 MB, whichever comes first. On close, gzip it to `.jsonl.gz` atomically (write to a temp name, then rename) and delete the `.part` file. |
| FR-11 | On startup, close and gzip any leftover `.part` files from a previous crash. Keep them as they are, even if the last line is cut off. Silver will quarantine broken lines. |
| FR-12 | **Uploader:** a separate async task uploads closed `.gz` files to ADLS under the same relative path. It verifies size or MD5 after upload, then moves the local file to `uploaded/`, which is purged after `LOCAL_RETENTION` (default 24 h). It retries indefinitely; a network outage must not stop ingestion. |

### Rate limits
| ID | Requirement |
|---|---|
| FR-13 | Stay within REST limits: track the `X-MBX-USED-WEIGHT-1M` response header and never go above 50% of the limit. On HTTP 429, honour `Retry-After`. On HTTP 418 (IP banned), stop REST calls, log a critical error and keep the WebSocket running. |

## 5. File layout (the landing zone)

```
{ROOT}/landing/binance_spot/date=YYYY-MM-DD/{HHMM}_{run_id[:8]}.jsonl.gz     (.part while open)
```

- One file per minute, all kinds together. `ROOT` is a local directory, or `abfss://<container>@<account>.dfs.core.windows.net`.
- Partitions use `ingest_ts` (UTC), because exchange time isn't known without parsing.

## 6. Envelope contract (schema_version = 2)

| Field | Type | Notes |
|---|---|---|
| `schema_version` | int | `2` |
| `kind` | string | `depth_diff` \| `depth_snapshot` \| `unknown_frame` |
| `ingest_ts` | string | UTC, ISO-8601, taken the moment the message is received |
| `run_id` | string | A new UUID each time the process starts |
| `conn_id` | int \| null | WebSocket connection counter within the run (null for REST) |
| `conn_seq` | int \| null | Frame number within the connection, starting at 0 (null for REST) |
| `symbol` | string \| null | From the payload, or from the request |
| `http_status` | int \| null | REST only |
| `payload` | string | **The raw text, byte-for-byte.** Never parsed JSON. |

v1 → v2 (2026-12-01, simplification): dropped `ingest_mono_ns`, `ingestor_id`, `source`, `http_headers`.
Add `ingestor_id` back when a second ingestor runs.

## 7. Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-1 | Steady-state memory under 250 MB, and under 20% of one vCPU for 2 symbols (target: B1s VM). |
| NFR-2 | Configured only through environment variables. No secrets in the repo. ADLS authentication uses a managed identity in Azure and Azurite or the local filesystem on a laptop. |
| NFR-3 | Structured JSON logs to stdout. Every 30 s, log a heartbeat with frames/s per symbol, gaps, reconnects, snapshot count, upload backlog and age of the last frame. |
| NFR-4 | `GET /healthz` returns 200 only if a frame arrived in the last 10 s and the upload backlog is under 15 min. |
| NFR-5 | Python 3.12+, plain synchronous code (asyncio dropped for readability, 2026-12-01), minimal dependencies: `websockets`, `aiohttp` or `httpx`, `azure-storage-file-datalake`. |
| NFR-6 | Runs as a Docker container with `restart=always` under systemd or Docker. |

## 8. Acceptance criteria
Tested against a **fake Binance server** (a local WebSocket + REST server that we control), unless marked "live".

| ID | Criterion |
|---|---|
| AC-1 | For N=10,000 frames sent by the fake server, the stored `payload` values are byte-identical to what was sent, in order, with no missing or extra frames (duplicates during rollover are allowed). |
| AC-2 | After `kill -9` mid-run and a restart, no more than `FSYNC_INTERVAL` + 1 s of frames are missing, and the leftover `.part` file is recovered (FR-11). |
| AC-3 | When the fake server drops the connection, a new connection is open within 5 s, `conn_id` goes up by one, and a snapshot is stored for every symbol. |
| AC-4 | When the fake server skips update IDs, a snapshot for that symbol is stored within 5 s, and the gap counter goes up by one. |
| AC-5 | During a forced rollover (with `ROLLOVER_AFTER=30s`), the update-ID sequence across the stored frames has no holes. |
| AC-6 | When the fake server returns 429 with `Retry-After: 3`, no REST call happens for 3 s. On 418, REST calls stop and frames keep arriving. |
| AC-7 | While ADLS is unreachable (Azurite stopped for 5 min), ingestion continues. After recovery, every file is uploaded and verified. |
| AC-8 | A frame that isn't JSON is stored with `kind=unknown_frame`, and the process keeps running. |
| AC-9 (live) | A 1-hour run against real Binance from Central India stays within NFR-1, shows 0 unexplained gaps, and passes `/healthz` throughout. |

## 9. Open questions (decide before planning)
1. **Symbols:** is `BTCUSDT, ETHUSDT` right for v1?
2. **FR-5:** is the control-only parse acceptable under P3? The alternative is a fully dumb ingestor that only snapshots on a timer. That's simpler, but gaps last longer.
3. **Snapshot interval:** 10 min uses about 250 weight × 2 symbols every 10 min, which is tiny against 6000/min. Should it be more frequent?
4. **Redundancy:** should a second ingestor run in v1? A student subscription only has one free B1s, so I suggest deferring it.
