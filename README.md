# Detecting market regimes

Project Elective, December 2026. Kushal Suvan Jenamani (IMT2022057). Instructor: Prof. Vivek Yadav.

| Folder | What it is |
| --- | --- |
| `trader/` | Paper-trading bot (MA crossover, Binance testnet) built around reconciliation with the exchange |
| `pipeline/` | Binance order-book lakehouse: live ingestor, PySpark bronze / silver / gold, Azure deployment, Prometheus + Grafana |
| `ssir/` | Regime-detection research: HMM and Wasserstein k-means notebooks, evaluation harness, observatory engine |
| `ssir/notebooks/kv_bounds/` | KV-bounds notebook (research direction) |
| `ssir/presentation/` | The report (`regime_detection_report.pdf`) and the deck (`regime_detection.pptx`), with their build scripts |

Data, virtual environments and API keys are not included. The trader reads its keys from a `.env` file (see `trader/local.settings.example.json` for the variable names).
