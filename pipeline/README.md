# Binance Order Book Lakehouse

Continuously captures the full Binance spot order book (BTCUSDT, ETHUSDT) and refines it through bronze, silver and gold Parquet tables with PySpark (Delta deferred, see ADR-0006).

```
Binance ──WS/REST──▶ ingestor ──jsonl.gz──▶ landing/ ──Spark──▶ bronze ──▶ silver ──▶ gold
                     (Docker, always on)                (Docker, every 15 min)
                          │                                     │
                          └──── metrics ──▶ Prometheus ◀── push ┘ ──▶ Grafana :3000
```

## Run it
```bash
docker compose up -d --build                   # everything: ingestor, lakehouse loop, Prometheus, Grafana
git push                                       # deploys the same thing to the Azure VM (see infra/)
```
Dashboard: **http://localhost:3000** (uptime %, throughput, gaps, pipeline runs, lake size)

## Repository map
| Path | What |
|---|---|
| `ingestor/ingestor.py` | One-file service: WebSocket + REST → envelopes → one `.jsonl.gz` per minute. No Spark |
| `lakehouse/` | One PySpark job per layer: `bronze.py`, `silver.py`, `gold.py`, `maintenance.py` |
| `tools/scripts/run_pipeline.sh` | Runs the jobs in order, pushes metrics. Looped every 15 min by the `lakehouse` container |
| `infra/`, `.github/workflows/` | Azure VM creation + deploy on every push to `main` |
| `ops/monitoring/` | Prometheus config + Grafana dashboard (provisioned automatically) |
| `specs/` | Spec-driven development: constitution + one spec per component |
| `docs/adr/` | Architecture decisions and their reasons |
| `data/` | Local lake (git-ignored). **Storage-saving mode keeps only the last 2 h** ([ADR-0005](docs/adr/0005-rolling-retention.md)) |

## Tables
| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze/depth` | Raw envelopes, payload untouched, plus `_source_file` |
| Silver | `silver/diffs` | Typed, deduplicated diffs with `is_gap` and `segment_id` |
| Silver | `silver/snapshots` | Typed snapshots, linked to the segment they anchor |
| Gold | `gold/top_of_book_1s` | Best bid/ask and their sizes, spread (bps), crossed-book flag, every second |

## Planned
ADLS uploader and Azure VM deployment (spec 006) · fake-Binance test harness (spec 002) · 23 h connection rollover · checking the rebuilt book against later snapshots · depth bands · incremental silver/gold
