"""Bars for any time range, from Binance's public REST API, cached as parquet.

Finished periods (a UTC day for 1s/1m bars, a UTC month for 1h bars) are cached for good;
the period containing "now" is always fetched fresh. Bars come back on a complete grid:
a bar Binance didn't send (no trades in that second) is filled with the previous close and
zero volume, so index arithmetic (bar i = t // lens_ms) always holds.
"""
from __future__ import annotations

import threading
import time

import numpy as np
import pandas as pd
import requests

from ..data import DATA_DIR

LENS_MS = {"1s": 1_000, "10s": 10_000, "1m": 60_000, "1h": 3_600_000}
# 10s bars don't exist on Binance: they are built here from 1s bars, history and live alike.
# (On 1s bars a returns-HMM has no persistent states: a state lasts a few seconds.)
DERIVED = {"10s": ("1s", 10)}
HOSTS = ["https://api.binance.com", "https://data-api.binance.vision"]
CACHE = DATA_DIR / "observatory" / "bars"
COLS = ["o", "h", "l", "c", "v", "n", "buy"]   # buy = taker-buy share of volume

_session = requests.Session()
_hot: dict[str, pd.DataFrame] = {}     # the period containing "now", per cache path
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock(key: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


def get_json(path: str, params: dict):
    last = None
    for attempt in range(3):
        for host in HOSTS:
            try:
                r = _session.get(host + path, params=params, timeout=15)
                if r.status_code == 200:
                    return r.json()
                last = f"{host}: HTTP {r.status_code} {r.text[:120]}"
                if r.status_code in (418, 429):          # rate limited: back off
                    time.sleep(2 + 3 * attempt)
            except requests.RequestException as e:
                last = f"{host}: {e}"
        time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(last)


def fetch_klines(symbol: str, lens: str, start: int, end: int) -> pd.DataFrame:
    """Raw klines with open time in [start, end), paging 1000 at a time."""
    rows = []
    cur = start
    while cur < end:
        batch = get_json("/api/v3/klines", {"symbol": symbol, "interval": lens,
                                            "startTime": cur, "endTime": end - 1, "limit": 1000})
        if not batch:
            break
        rows += batch
        cur = batch[-1][0] + LENS_MS[lens]
        if len(batch) < 1000:
            break
    if not rows:
        return pd.DataFrame(columns=COLS, index=pd.Index([], name="t", dtype="int64"))
    a = np.array([[r[0], r[1], r[2], r[3], r[4], r[5], r[8], r[9]] for r in rows], dtype=float)
    v = a[:, 5]
    df = pd.DataFrame({"o": a[:, 1], "h": a[:, 2], "l": a[:, 3], "c": a[:, 4], "v": v, "n": a[:, 6],
                       "buy": np.where(v > 0, a[:, 7] / np.maximum(v, 1e-300), 0.5)},
                      index=pd.Index(a[:, 0].astype("int64"), name="t"))
    return df[~df.index.duplicated()]


def complete_grid(df: pd.DataFrame, lens: str, start: int, end: int, prev_close: float | None = None) -> pd.DataFrame:
    """Reindex onto every bar in [start, end); empty bars carry the previous close."""
    step = LENS_MS[lens]
    grid = pd.Index(np.arange(start, end, step, dtype="int64"), name="t")
    out = df.reindex(grid)
    missing = out["c"].isna()
    if missing.any():
        c = out["c"].ffill()
        if prev_close is not None:
            c = c.fillna(prev_close)
        c = c.bfill()
        for k in ("o", "h", "l", "c"):
            out[k] = out[k].fillna(c)
        out["v"] = out["v"].fillna(0.0)
        out["n"] = out["n"].fillna(0.0)
        out["buy"] = out["buy"].fillna(0.5)
    return out


def _period(lens: str, t: int) -> tuple[int, int, str]:
    """The cache period containing t: (start, end, name)."""
    ts = pd.Timestamp(t, unit="ms", tz="UTC")
    if lens == "1h":
        s = ts.normalize().replace(day=1)
        e = s + pd.offsets.MonthBegin(1)
        name = s.strftime("%Y-%m")
    else:
        s = ts.normalize()
        e = s + pd.Timedelta(days=1)
        name = s.strftime("%Y-%m-%d")
    return int(s.value // 1_000_000), int(e.value // 1_000_000), name


def _load_period(symbol: str, lens: str, ps: int, pe: int, name: str, now: int) -> pd.DataFrame:
    path = CACHE / symbol / lens / f"{name}.parquet"
    finished = pe <= now - LENS_MS[lens]
    with _lock(str(path)):
        if finished and path.exists():
            return pd.read_parquet(path)
        last_closed = (now // LENS_MS[lens]) * LENS_MS[lens]      # open time of the forming bar
        end = min(pe, last_closed)
        # the unfinished period is kept in memory and only extended with the bars that are new
        hot = _hot.get(str(path))
        if hot is not None and len(hot):
            nxt = int(hot.index[-1]) + LENS_MS[lens]
            if nxt >= end:
                return hot[hot.index < end]
            new = fetch_klines(symbol, lens, nxt, end)
            if len(new):
                new = complete_grid(new, lens, nxt, end, prev_close=float(hot["c"].iloc[-1]))
            df = pd.concat([hot, new])
        else:
            df = fetch_klines(symbol, lens, ps, end)
            if len(df):
                df = complete_grid(df, lens, int(df.index[0]), end)
        if finished and len(df):
            path.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(path)
            _hot.pop(str(path), None)
        else:
            _hot[str(path)] = df
        return df


def aggregate(df: pd.DataFrame, lens: str) -> pd.DataFrame:
    """Combine base bars into `lens` bars (only whole bars: a partial last one is dropped)."""
    base, k = DERIVED[lens]
    step = LENS_MS[lens]
    if not len(df):
        return df
    g = (df.index.to_numpy() // step) * step
    bv = df["v"] * df["buy"]
    out = pd.DataFrame({
        "o": df["o"].groupby(g).first(), "h": df["h"].groupby(g).max(), "l": df["l"].groupby(g).min(),
        "c": df["c"].groupby(g).last(), "v": df["v"].groupby(g).sum(), "n": df["n"].groupby(g).sum(),
        "buy": bv.groupby(g).sum(), "_k": df["c"].groupby(g).size(),
    })
    out["buy"] = np.where(out["v"] > 0, out["buy"] / out["v"].where(out["v"] > 0, 1), 0.5)
    out = out[out["_k"] == k].drop(columns="_k")
    out.index = pd.Index(out.index.astype("int64"), name="t")
    return out


def get_bars(symbol: str, lens: str, start: int, end: int, now: int | None = None) -> pd.DataFrame:
    """Closed bars with open time in [start, end), on a complete grid. `end` is clipped to now."""
    now = now or int(time.time() * 1000)
    if lens in DERIVED:
        step = LENS_MS[lens]
        start, end = (start // step) * step, min(end, (now // step) * step)
        base = get_bars(symbol, DERIVED[lens][0], start, end, now)
        return aggregate(base, lens)
    step = LENS_MS[lens]
    start = (start // step) * step
    end = min(end, (now // step) * step)
    if end <= start:
        return pd.DataFrame(columns=COLS, index=pd.Index([], name="t", dtype="int64"))
    parts = []
    t = start
    while t < end:
        ps, pe, name = _period(lens, t)
        parts.append(_load_period(symbol, lens, ps, pe, name, now))
        t = pe
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated()]
    df = df[(df.index >= start) & (df.index < end)]
    if len(df) and (len(df) != (end - start) // step):
        df = complete_grid(df, lens, start, end)
    return df
