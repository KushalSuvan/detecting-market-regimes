# ingestor

One file: [ingestor.py](ingestor.py). It listens to Binance's order-book diffs (WebSocket), takes REST snapshots, and stores every message **untouched**, wrapped in an envelope, in one gzip file per minute:

```
data/landing/binance_spot/date=2026-12-01/1621_1969ae9f.jsonl.gz       (.part while still being written)
```

Read it top to bottom: storage → snapshots → diffs → main.

```bash
python ingestor.py                     # locally (SYMBOLS, DATA_DIR, METRICS_PORT env vars)
docker compose up -d --build ingestor  # always-on
```

Metrics: http://localhost:8000/metrics
