# lakehouse

One Spark job per layer. Read them in this order:

| File | Does |
|---|---|
| [common.py](common.py) | Table paths and the Spark session |
| [bronze.py](bronze.py) | Landing files → `bronze/depth` (append only, payload stays a raw string), then delete them from landing |
| [silver.py](silver.py) | Parse → `silver/diffs` (with `is_gap`, `segment_id`) and `silver/snapshots` |
| [gold.py](gold.py) | Replay the book per segment → `gold/top_of_book_1s` |
| [maintenance.py](maintenance.py) | Delete bronze hour-folders older than 2 h (laptop disk-saving mode). No Spark |

```bash
.venv/bin/python lakehouse/bronze.py    # run from the repo root; or all four: tools/scripts/run_pipeline.sh
```
