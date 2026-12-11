"""HTTP + websocket API for the observatory page, and the page itself.

Run:  cd ~/ssir && uv run python -m ssir.observatory          (http://127.0.0.1:8765)
"""
from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import engine as E
from . import methods as M
from .bars import LENS_MS

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
STATIC = Path.home() / "fe"


@asynccontextmanager
async def lifespan(app):
    reaper = asyncio.create_task(E.reaper())
    yield
    reaper.cancel()


app = FastAPI(title="ssir observatory", lifespan=lifespan)


def check(symbol: str, lens: str | None = None):
    if symbol not in SYMBOLS:
        raise HTTPException(400, f"symbol must be one of {SYMBOLS}")
    if lens is not None and lens not in M.CFG:
        raise HTTPException(400, f"lens must be one of {list(M.CFG)}")


async def run(fn, *args):
    try:
        return await asyncio.get_running_loop().run_in_executor(E.pool, fn, *args)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:                      # Binance unreachable
        raise HTTPException(502, str(e))


@app.get("/api/meta")
def meta():
    return {
        "now": E.now_ms(), "symbols": SYMBOLS, "version": M.VERSION,
        "lenses": {k: {"ms": LENS_MS[k], "chunk": v["chunk"], "fit": v["fit"], "mem": v["mem"],
                       "max_span": E.MAX_CHUNKS[k] * M.chunk_ms(k)} for k, v in M.CFG.items()},
        "thresholds": {"p_up": M.P_UP, "p_down": M.P_DOWN, "nov": M.NOV_ALARM, "rvr": M.RVR_ALARM, "jump": M.JUMP},
        "alarms": {k: {"label": v[0], "rule": v[1]} for k, v in E.ALARMS.items()},
        "horizon": M.H, "window": M.WIN,
    }


@app.get("/api/series")
async def series(symbol: str, lens: str, start: int, end: int, n: int = Query(1200, le=5000)):
    check(symbol, lens)
    return await run(E.series, symbol, lens, start, end, n)


@app.get("/api/markers")
def markers():
    return E.load_markers()


@app.post("/api/markers")
async def add_marker(m: dict):
    if "t" not in m:
        raise HTTPException(400, "marker needs t (ms)")
    return E.save_marker(m)


@app.delete("/api/markers/{mid}")
def del_marker(mid: str):
    E.delete_marker(mid)
    return {"ok": True}


@app.get("/api/race")
async def race(symbol: str, lens: str, t: int):
    check(symbol, lens)
    return await run(E.race, symbol, lens, t)


@app.websocket("/ws")
async def live(ws: WebSocket, symbol: str, lens: str):
    if symbol not in SYMBOLS or lens not in M.CFG:
        await ws.close(code=1008)
        return
    await ws.accept()
    q: asyncio.Queue = asyncio.Queue()
    track = await E.subscribe(symbol, lens, q)
    await ws.send_text(json.dumps({"type": "hello", "symbol": symbol, "lens": lens, "ready": track.ready,
                                   "chunk": track.s, "now": E.now_ms()}))
    try:
        while True:
            await ws.send_text(await q.get())
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        E.unsubscribe(track, q)


@app.exception_handler(Exception)
async def errors(request, exc):
    return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"}, status_code=500)


if STATIC.exists():
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
