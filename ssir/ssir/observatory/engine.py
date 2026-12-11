"""The engine: chunk cache, range queries, live tracks, and the detection race.

History and live share one code path (methods.compute_chunk / methods.apply), so a bar's
numbers don't depend on whether you watched it happen or scrolled back to it.
"""
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import methods as M
from .bars import CACHE as BAR_CACHE
from .bars import DERIVED, LENS_MS, get_bars

logging.getLogger("hmmlearn").setLevel(logging.ERROR)
ROOT = BAR_CACHE.parent
CHUNKS = ROOT / "chunks"
MARKERS = ROOT / "markers.json"
MAX_CHUNKS = {"10s": 48, "1m": 120, "1h": 40}    # per range request: 2 days / 4 months / 3 years
RACE = {  # lookback for the false-alarm rate, window before / after the marker
    "10s": dict(lookback=24 * 3600_000, pre=30 * 60_000, post=2 * 3600_000),
    "1m": dict(lookback=7 * 86_400_000, pre=3 * 3600_000, post=12 * 3600_000),
    "1h": dict(lookback=90 * 86_400_000, pre=2 * 86_400_000, post=7 * 86_400_000),
}
ALARMS = {   # method -> (label, rule as text, function of a chunk frame -> bool array)
    "hmm": ("HMM", "latched regime = turbulent", lambda d: d["reg"].to_numpy() == 1),
    "shape": ("Shape", "Wasserstein cluster = wild", lambda d: d["w"].to_numpy() == 2),
    "memory": ("Memory", f"novelty > {M.NOV_ALARM}", lambda d: d["nov"].to_numpy() > M.NOV_ALARM),
    "baseline": ("Baseline", f"vol ratio 10/240 > {M.RVR_ALARM}", lambda d: d["rvr"].to_numpy() > M.RVR_ALARM),
    "jump": ("Representation", f"moves > {M.JUMP}x its usual speed", lambda d: d["jump"].to_numpy() > M.JUMP),
}

pool = ThreadPoolExecutor(max_workers=4)


def now_ms() -> int:
    return int(time.time() * 1000)


def ms(t) -> int:
    return int(pd.Timestamp(t).value // 1_000_000)


# ---------- chunks ----------

class ChunkStore:
    def __init__(self):
        self.mem: OrderedDict[tuple, pd.DataFrame] = OrderedDict()
        self.locks: dict[tuple, threading.Lock] = {}
        self.guard = threading.Lock()
        self.partial: dict[tuple, tuple[float, pd.DataFrame]] = {}
        self.live: dict[tuple, "LiveTrack"] = {}

    def _lock(self, key):
        with self.guard:
            return self.locks.setdefault(key, threading.Lock())

    def path(self, symbol, lens, s) -> Path:
        return CHUNKS / symbol / lens / M.VERSION / f"{s}.parquet"

    def get(self, symbol: str, lens: str, s: int) -> pd.DataFrame:
        """All rows of the chunk starting at s (a partial chunk if it is still running)."""
        step, size = LENS_MS[lens], M.CFG[lens]["chunk"]
        complete = s + size * step <= (now_ms() // step) * step
        key = (symbol, lens, s)
        if not complete:
            track = self.live.get((symbol, lens))
            if track is not None and track.s == s and track.ready:
                return track.frame()
            hit = self.partial.get(key)
            if hit and time.time() - hit[0] < 5:
                return hit[1]
        if key in self.mem:
            self.mem.move_to_end(key)
            return self.mem[key]
        with self._lock(key):
            if key in self.mem:
                return self.mem[key]
            p = self.path(symbol, lens, s)
            if complete and p.exists():
                df = pd.read_parquet(p)
            else:
                bars = get_bars(symbol, lens, s - M.warmup(lens) * step, s + size * step)
                if len(bars) < M.warmup(lens) + 1:
                    return pd.DataFrame(columns=M.COLUMNS)
                df, *_ = M.compute_chunk(lens, bars, s)
                if complete:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    df.to_parquet(p)
            if complete:
                self.mem[key] = df
                while len(self.mem) > 400:
                    self.mem.popitem(last=False)
            else:
                self.partial[key] = (time.time(), df)
            return df

    def range(self, symbol: str, lens: str, start: int, end: int) -> pd.DataFrame:
        cms = M.chunk_ms(lens)
        starts = list(range(M.chunk_start(lens, start), end, cms))
        if len(starts) > MAX_CHUNKS[lens]:
            raise ValueError(f"range too long for {lens} bars: pick a coarser lens")
        parts = [self.get(symbol, lens, s) for s in starts]
        parts = [p for p in parts if len(p)]
        if not parts:
            return pd.DataFrame(columns=M.COLUMNS)
        df = pd.concat(parts, ignore_index=True)
        return df[(df["t"] >= start) & (df["t"] < end)].reset_index(drop=True)


store = ChunkStore()


# ---------- shaping data for the browser ----------

def columns(df: pd.DataFrame, cols) -> dict:
    out = {}
    for c in cols:
        a = df[c].to_numpy()
        if a.dtype.kind == "f":
            a = np.where(np.isfinite(a), np.round(a, 8), None)
        out[c] = a.tolist()
    return out


def downsample(df: pd.DataFrame, start: int, end: int, n: int) -> tuple[pd.DataFrame, bool]:
    """At most ~n rows: raw bars if they fit, else one row per time bucket."""
    if len(df) <= n * 1.25:
        return df, True
    width = max(1, (end - start) // n)
    g = (df["t"].to_numpy() - start) // width
    agg = df.groupby(g).agg(
        t=("t", "first"), o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"),
        v=("v", "sum"), n=("n", "sum"), buy=("buy", "mean"), p=("p", "max"), pm=("p", "mean"),
        reg=("reg", "max"), w=("w", "max"), ws=("ws", "max"), nov=("nov", "max"), fc=("fc", "mean"),
        lrv=("lrv", "mean"), rvr=("rvr", "max"),
        e1=("e1", "mean"), e2=("e2", "mean"), e3=("e3", "mean"), jump=("jump", "max"),
        **{k: (k, "mean") for k in M.XCOLS})
    return agg.reset_index(drop=True), False


def events(df: pd.DataFrame, cap: int = 3000) -> list:
    """Alarm onsets and ends per method, and regime flips both ways."""
    out = []
    t = df["t"].to_numpy()
    for key, (_, _, rule) in ALARMS.items():
        a = rule(df).astype(int)
        d = np.diff(a, prepend=a[0] if len(a) else 0)
        for i in np.flatnonzero(d):
            out.append([int(t[i]), key, int(d[i] > 0)])
    out.sort()
    return out[-cap:]


# ---------- the map's fixed frame ----------

REF_BARS = {"10s": 1440, "1m": 2880, "1h": 1440}    # 4 hours / 2 days / 60 days
_frames: dict[tuple, dict] = {}


def frame(symbol: str, lens: str, before: int) -> dict:
    """One projection for every bar on screen, learned on a reference window that ends at or
    before `before` (snapped to a multiple of its own length, so it doesn't move while you
    scrub). Standardise the 9 inputs on that window, keep the top 3 principal axes. A bar's
    map position is in reference s.d. along each axis: 0 = the window's average."""
    ref = REF_BARS[lens] * LENS_MS[lens]
    b = (before // ref) * ref
    key = (symbol, lens, b, M.VERSION)
    if key in _frames:
        return _frames[key]
    df = store.range(symbol, lens, b - ref, b)
    X = df[M.XCOLS].to_numpy(float)
    X = X[np.isfinite(X).all(1)]
    if len(X) < 100:
        raise ValueError("not enough history before this range to fit the map frame")
    mu, sd = X.mean(0), X.std(0) + 1e-8
    Xs = (X - mu) / sd
    _, sv, vt = np.linalg.svd(Xs, full_matrices=False)
    comps = vt[:3]
    comps *= np.sign(comps[np.arange(3), np.abs(comps).argmax(1)])[:, None]   # largest loading +
    Y = Xs @ comps.T
    ysd = Y.std(0) + 1e-8
    Y /= ysd
    keep = np.linspace(0, len(Y) - 1, min(len(Y), 1500)).astype(int)
    out = {"start": b - ref, "end": b, "names": M.XNAMES, "mu": mu.tolist(), "sd": sd.tolist(),
           "comps": comps.tolist(), "ysd": ysd.tolist(),
           "explained": (sv[:3] ** 2 / (sv ** 2).sum()).round(4).tolist(),
           "ref": np.round(Y[keep], 3).tolist()}
    _frames[key] = out
    return out


def series(symbol: str, lens: str, start: int, end: int, n: int) -> dict:
    fr = frame(symbol, lens, start)
    df = store.range(symbol, lens, start, end)
    ev = events(df) if len(df) else []
    ds, raw = downsample(df, start, end, n)
    cols = M.COLUMNS if raw else [c for c in ds.columns]
    return {"symbol": symbol, "lens": lens, "start": start, "end": end, "raw": raw,
            "rows": len(ds), "cols": columns(ds, cols), "events": ev, "frame": fr,
            "live_from": store.live[(symbol, lens)].s if (symbol, lens) in store.live else None}


# ---------- markers and the detection race ----------

def default_markers() -> list:
    return [
        {"id": "dec3-leg1", "t": ms("2026-12-03T05:00Z"), "symbol": "BTCUSDT",
         "label": "Sell-off leg 1", "note": "1h bar: -3.2%, ~3x usual trade count (Binance data)"},
        {"id": "dec3-leg2", "t": ms("2026-12-03T09:00Z"), "symbol": "BTCUSDT",
         "label": "Sell-off leg 2", "note": "1h bar: -5.1%, 7.3% range, ~10x usual trade count (Binance data)"},
    ]


_markers_lock = threading.Lock()


def load_markers() -> list:
    with _markers_lock:
        if not MARKERS.exists():
            MARKERS.parent.mkdir(parents=True, exist_ok=True)
            MARKERS.write_text(json.dumps(default_markers(), indent=2))
        return json.loads(MARKERS.read_text())


def save_marker(m: dict) -> dict:
    ms_ = load_markers()
    m = {"id": m.get("id") or uuid.uuid4().hex[:8], "t": int(m["t"]), "symbol": m.get("symbol", "BTCUSDT"),
         "label": str(m.get("label", "marker"))[:80], "note": str(m.get("note", ""))[:400]}
    with _markers_lock:
        ms_ = [x for x in ms_ if x["id"] != m["id"]] + [m]
        MARKERS.write_text(json.dumps(sorted(ms_, key=lambda x: x["t"]), indent=2))
    return m


def delete_marker(mid: str) -> None:
    ms_ = load_markers()
    with _markers_lock:
        MARKERS.write_text(json.dumps([x for x in ms_ if x["id"] != mid], indent=2))


def race(symbol: str, lens: str, t: int) -> dict:
    """For each method: when did it first alarm around t, and how often does it alarm anyway?"""
    cfg = RACE[lens]
    df = store.range(symbol, lens, t - cfg["lookback"], t + cfg["post"])
    if df.empty:
        return {"rows": [], "error": "no data"}
    tt = df["t"].to_numpy()
    near = (tt >= t - cfg["pre"]) & (tt < t + cfg["post"])
    base = tt < t - cfg["pre"]
    days = max(1e-9, (min(t - cfg["pre"], tt[-1]) - tt[0]) / 86_400_000)
    rows = []
    for key, (label, rule_txt, rule) in ALARMS.items():
        a = rule(df)
        onset = a & ~np.r_[False, a[:-1]]
        first = np.flatnonzero(onset & near)
        already = bool(a[np.argmax(near)]) if near.any() else False
        rows.append({
            "method": key, "label": label, "rule": rule_txt,
            "first": int(tt[first[0]]) if len(first) else None,
            "offset_ms": int(tt[first[0]] - t) if len(first) else None,
            "already_on": already,
            "alarms_per_day": round(float(onset[base].sum()) / days, 2) if base.any() else None,
            # how likely an alarm in the pre-marker window is by chance, at the usual rate
            "chance_before": round(1 - float(np.exp(-onset[base].sum() / days * cfg["pre"] / 86_400_000)), 3)
            if base.any() else None,
            "time_in_alarm": round(float(a[base].mean()), 3) if base.any() else None,
        })
    w = df[near]
    return {"t": t, "lens": lens, "window": [t - cfg["pre"], t + cfg["post"]],
            "baseline_days": round(days, 2), "rows": rows,
            "price": {"first": float(w["c"].iloc[0]), "min": float(w["l"].min()),
                      "max": float(w["h"].max()), "last": float(w["c"].iloc[-1])} if len(w) else None}


# ---------- live ----------

class LiveTrack:
    """One symbol and lens: keeps the current chunk's outputs current, bar by bar."""

    def __init__(self, symbol: str, lens: str):
        self.symbol, self.lens = symbol, lens
        self.step = LENS_MS[lens]
        self.base = DERIVED.get(lens, (lens, 1))[0]
        self.s = None
        self.ready = False
        self.rows: list[pd.DataFrame] = []
        self.clients: set = set()
        self.task: asyncio.Task | None = None
        self.pending: dict[int, dict] = {}       # 10s bars being built from 1s bars
        self.flow = {"n": 0, "buy": 0.0, "sell": 0.0, "items": []}
        self.last_price = None
        self.idle_since = None

    def frame(self) -> pd.DataFrame:
        return pd.concat(self.rows, ignore_index=True) if self.rows else pd.DataFrame(columns=M.COLUMNS)

    def broadcast(self, msg: dict):
        data = json.dumps(msg, separators=(",", ":"))
        for q in list(self.clients):
            if q.qsize() < 500:
                q.put_nowait(data)

    async def start_chunk(self, s: int):
        self.ready = False
        bars = await asyncio.to_thread(get_bars, self.symbol, self.lens, s - M.warmup(self.lens) * self.step, now_ms())
        out, m, carry, _ = await asyncio.to_thread(M.compute_chunk, self.lens, bars, s)
        self.s, self.bars, self.m, self.carry = s, bars, m, carry
        self.si = int(np.searchsorted(bars.index.to_numpy(), s))
        self.rows = [out]
        self.ready = True
        # clients merge these by time: after a rollover they are the new chunk's first bars
        self.broadcast({"type": "chunk", "s": s, "rows": columns(out.tail(50), M.COLUMNS)})

    async def add_bar(self, bar: dict):
        t = bar["t"]
        last = int(self.bars.index[-1])
        if t <= last:
            return
        if t > last + self.step:                 # missed bars (reconnect): fill from REST first
            gap = await asyncio.to_thread(get_bars, self.symbol, self.lens, last + self.step, t)
            for gt, g in gap.iterrows():
                await self.add_bar({"t": int(gt), **{k: float(g[k]) for k in ("o", "h", "l", "c", "v", "n", "buy")}})
            last = int(self.bars.index[-1])
            if t != last + self.step:
                return
        if t >= self.s + M.chunk_ms(self.lens):  # new chunk: refit on everything before it
            done = self.frame()
            p = store.path(self.symbol, self.lens, self.s)
            if len(done) == M.CFG[self.lens]["chunk"]:
                p.parent.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(done.to_parquet, p)
            await self.start_chunk(M.chunk_start(self.lens, t))
            if int(self.bars.index[-1]) >= t:
                return
        row = pd.DataFrame([{k: bar[k] for k in ("o", "h", "l", "c", "v", "n", "buy")}],
                           index=pd.Index([t], name="t"))
        self.bars = pd.concat([self.bars, row])
        i = len(self.bars) - 1

        def compute(bars=self.bars, carry=self.carry):   # off the event loop: ~50-100 ms per bar
            return M.apply(self.lens, self.m, M.arrays(bars), bars, self.si, i, i + 1, carry)
        out, self.carry = await asyncio.to_thread(compute)
        self.rows.append(out)
        self.broadcast({"type": "bar", "row": columns(out, M.COLUMNS)})

    async def on_kline(self, k: dict):
        bar = {"t": k["t"], "o": float(k["o"]), "h": float(k["h"]), "l": float(k["l"]), "c": float(k["c"]),
               "v": float(k["v"]), "n": float(k["n"]), "buy": float(k["V"]) / float(k["v"]) if float(k["v"]) else 0.5}
        if self.base == self.lens:
            await self.add_bar(bar)
            return
        b0 = (bar["t"] // self.step) * self.step     # building a 10s bar from 1s bars
        p = self.pending.setdefault(b0, {"t": b0, "o": bar["o"], "h": bar["h"], "l": bar["l"], "c": bar["c"],
                                         "v": 0.0, "n": 0.0, "bv": 0.0, "k": 0})
        p["h"], p["l"], p["c"] = max(p["h"], bar["h"]), min(p["l"], bar["l"]), bar["c"]
        p["v"] += bar["v"]; p["n"] += bar["n"]; p["bv"] += bar["v"] * bar["buy"]; p["k"] += 1
        if bar["t"] == b0 + self.step - 1000:
            p = self.pending.pop(b0)
            for old in [x for x in self.pending if x < b0]:
                self.pending.pop(old)
            if p["k"] < self.step // 1000:       # some 1s bars were missed: use REST's version
                return await self.add_bar_rest(b0)
            await self.add_bar({"t": b0, "o": p["o"], "h": p["h"], "l": p["l"], "c": p["c"], "v": p["v"],
                                "n": p["n"], "buy": p["bv"] / p["v"] if p["v"] else 0.5})

    async def add_bar_rest(self, b0: int):
        g = await asyncio.to_thread(get_bars, self.symbol, self.lens, b0, b0 + self.step)
        if len(g):
            r = g.iloc[0]
            await self.add_bar({"t": b0, **{k: float(r[k]) for k in ("o", "h", "l", "c", "v", "n", "buy")}})

    def on_trade(self, d: dict):
        """Count trades; a sample of them is sent on as sparks every 100 ms (constant memory)."""
        notional = float(d["p"]) * float(d["q"])
        side = -1 if d["m"] else 1
        f = self.flow
        f["n"] += 1
        f["buy" if side > 0 else "sell"] += notional
        if len(f["items"]) < 60:
            f["items"].append([side, round(notional, 2)])
        self.last_price = float(d["p"])

    async def flush_trades(self):
        while True:
            await asyncio.sleep(0.1)
            f = self.flow
            if f["n"]:
                self.flow = {"n": 0, "buy": 0.0, "sell": 0.0, "items": []}
                self.broadcast({"type": "trades", "n": f["n"], "buy": round(f["buy"], 2),
                                "sell": round(f["sell"], 2), "items": f["items"], "price": self.last_price})

    async def run(self):
        import websockets
        await self.start_chunk(M.chunk_start(self.lens, now_ms() - self.step))
        flusher = asyncio.create_task(self.flush_trades())
        # the socket reader only queues closed klines; computing them happens in another task,
        # so a slow bar (or a chunk refit, seconds) never stops the reader. Otherwise trades
        # back up, the keepalive pong goes unread and Binance drops us ("ping timeout").
        klines: asyncio.Queue = asyncio.Queue()

        async def worker():
            while True:
                k = await klines.get()
                try:
                    await self.on_kline(k)
                except Exception as e:
                    print(f"live {self.symbol} {self.lens}: bar failed: {e!r}", flush=True)
        computer = asyncio.create_task(worker())
        s = self.symbol.lower()
        url = f"wss://stream.binance.com:9443/stream?streams={s}@aggTrade/{s}@kline_{self.base}"
        backoff = 1
        try:
            while True:
                try:
                    async with websockets.connect(url, ping_interval=20, max_size=2**22) as ws:
                        backoff = 1
                        self.broadcast({"type": "status", "state": "live"})
                        async for raw in ws:
                            msg = json.loads(raw)
                            d = msg["data"]
                            if msg["stream"].endswith("@aggTrade"):
                                self.on_trade(d)
                            elif d["k"]["x"]:
                                klines.put_nowait(d["k"])
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    print(f"live {self.symbol} {self.lens}: {e!r}; reconnecting", flush=True)
                    self.broadcast({"type": "status", "state": "reconnecting"})
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, 30)
        finally:
            flusher.cancel()
            computer.cancel()


async def subscribe(symbol: str, lens: str, queue: asyncio.Queue) -> LiveTrack:
    key = (symbol, lens)
    track = store.live.get(key)
    if track is None:
        track = LiveTrack(symbol, lens)
        store.live[key] = track
        track.task = asyncio.create_task(track.run())
    track.clients.add(queue)
    track.idle_since = None
    return track


def unsubscribe(track: LiveTrack, queue: asyncio.Queue):
    track.clients.discard(queue)
    if not track.clients:
        track.idle_since = time.time()


async def reaper():
    """Stop live tracks nobody has watched for 5 minutes."""
    while True:
        await asyncio.sleep(30)
        for key, tr in list(store.live.items()):
            if tr.idle_since and time.time() - tr.idle_since > 300:
                tr.task.cancel()
                store.live.pop(key, None)
