"""Small Binance spot kline (OHLCV candle) loader over the public REST API. No key needed.

GET /api/v3/klines?symbol=BTCUSDT&interval=1h&startTime=..&limit=1000
Each row: [open_time, open, high, low, close, volume, close_time, quote_volume,
           n_trades, taker_buy_base, taker_buy_quote, ignore]
"""
from __future__ import annotations

import time

import pandas as pd
import requests

from .data import DATA_DIR

# data-api.binance.vision is Binance's public market-data-only mirror (works where api.binance.com is geo-blocked).
HOSTS = ["https://api.binance.com", "https://data-api.binance.vision"]
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume",
        "n_trades", "taker_buy_base", "taker_buy_quote", "ignore"]


def _get(path, params):
    last = None
    for host in HOSTS:
        try:
            r = requests.get(host + path, params=params, timeout=15)
            if r.status_code == 200:
                return r.json()
            last = f"{host}: HTTP {r.status_code} {r.text[:120]}"
        except requests.RequestException as e:
            last = f"{host}: {e}"
    raise RuntimeError(last)


def klines(symbol="BTCUSDT", interval="1h", days=180) -> pd.DataFrame:
    """Most recent `days` of candles, paging 1000 at a time."""
    end = int(time.time() * 1000)
    start = end - days * 86_400_000
    rows = []
    while start < end:
        batch = _get("/api/v3/klines", {"symbol": symbol, "interval": interval,
                                        "startTime": start, "limit": 1000})
        if not batch:
            break
        rows += batch
        start = batch[-1][0] + 1
        time.sleep(0.2)  # be polite to the rate limiter
    df = pd.DataFrame(rows, columns=COLS).drop(columns="ignore")
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df = df.set_index("open_time").drop(columns="close_time").astype(float)
    return df[~df.index.duplicated()].iloc[:-1]  # drop the still-forming last candle


def load(symbols=("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"), interval="1h", days=180, refresh=False):
    """Dict symbol -> OHLCV frame, cached to data/binance_{interval}_{days}d.parquet."""
    path = DATA_DIR / f"binance_{interval}_{days}d.parquet"
    if path.exists() and not refresh:
        wide = pd.read_parquet(path)
        return {s: wide[s] for s in wide.columns.levels[0]}
    out = {s: klines(s, interval, days) for s in symbols}
    DATA_DIR.mkdir(exist_ok=True)
    pd.concat(out, axis=1).to_parquet(path)
    return out
