import gzip
import json
import os
import signal
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import httpx
from prometheus_client import Counter, Gauge, start_http_server
from websockets.sync.client import connect

symbols = os.getenv("SYMBOLS", "BTCUSDT,ETHUSDT").upper().split(",")
landing = Path(os.getenv("DATA_DIR", "data")) / "landing" / "binance_spot"
ws_url = "wss://stream.binance.com:9443/stream?streams=" + "/".join(s.lower() + "@depth@100ms" for s in symbols)
rest_url = "https://api.binance.com/api/v3/depth?limit=5000&symbol="
run_id = str(uuid.uuid4())
frames = Counter("ingestor_frames", "frames", ["symbol", "kind"])
snapshots = Counter("ingestor_snapshots", "snapshots", ["symbol", "status"])
gaps = Counter("ingestor_gaps", "gaps", ["symbol"])
connections = Counter("ingestor_connections", "connections")
last_frame = Gauge("ingestor_last_frame_timestamp_seconds", "last frame", ["symbol"])


f = None
f_path = None
f_minute = None



def write(line):
    global f, f_path, f_minute
    now = datetime.now(timezone.utc)
    if now.strftime("%Y-%m-%d %H%M") != f_minute:
        close()
        f_minute = now.strftime("%Y-%m-%d %H%M")
        f_path = landing / f"date={now:%Y-%m-%d}" / f"{now:%H%M}_{run_id[:8]}.jsonl.gz"
        f_path.parent.mkdir(parents=True, exist_ok=True)
        f = gzip.open(str(f_path) + ".part", "wt")
    f.write(line + "\n")


def close():
    global f
    if f:
        f.close()
        os.rename(str(f_path) + ".part", f_path)
        f = None

def store(kind, payload, symbol, conn_id=None, conn_seq=None, http_status=None):
    write(json.dumps({
        "schema_version": 2,
        "kind": kind,
        "ingest_ts": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "conn_id": conn_id,
        "conn_seq": conn_seq,
        "symbol": symbol,
        "http_status": http_status,
        "payload": payload,
    }))


# def store(kind, payload, symbol, conn_id=None, conn_seq=None, http_status=None):
#     write(json.dumps({
#         "schema_version": 1,
#         "kind": kind,
#         "ingest_ts": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
#         "ingest_mono_ns": time.monotonic_ns(),
#         "ingestor_id": os.getenv("INGESTOR_ID", "local"),
#         "run_id": run_id,
#         "conn_id": conn_id,
#         "conn_seq": conn_seq,
#         "symbol": symbol,
#         "source": ws_url,
#         "http_status": http_status,
#         "payload": payload,
#     }))


def snapshot(symbol):
    try:
        r = httpx.get(rest_url + symbol, timeout=10)
    except httpx.HTTPError as e:
        print("snapshot failed", symbol, repr(e))
        return
    store("depth_snapshot", r.text, symbol, http_status=r.status_code)
    snapshots.labels(symbol, str(r.status_code)).inc()

def peek(raw):
    try:
        d = json.loads(raw)["data"]
        return d["s"], d["U"], d["u"]
    except (ValueError, KeyError, TypeError):
        return None, None, None


def listen(ws, conn_id):
    last_u = {}

    last_snap = {}
    for seq, raw in enumerate(ws):
        sym, U, u = peek(raw)
        kind = "depth_diff" if U is not None else "unknown_frame"

        store(kind, raw, sym, conn_id=conn_id, conn_seq=seq)
        frames.labels(sym or "none", kind).inc()
        last_frame.labels(sym or "none").set_to_current_time()
        if kind != "depth_diff":
            continue

        # data = json.loads(raw)["data"]
        # if data["U"] != last_u.get(sym, data["U"] - 1) + 1:
        #     snapshot(sym)
        gap = sym in last_u and U != last_u[sym] + 1
        if gap:
            print("GAP", sym, "expected", last_u[sym] + 1, "got", U)
            gaps.labels(sym).inc()
        if gap or time.time() - last_snap.get(sym, 0) > 600:
            snapshot(sym)
            last_snap[sym] = time.time()
        last_u[sym] = u


def main():
    start_http_server(int(os.getenv("METRICS_PORT", "8000")))
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))

    print("starting", symbols, run_id)
    n = 0
    try:
        while True:
            n += 1
            try:
                with connect(ws_url) as ws:
                    print("connected", n)
                    connections.inc()

                    listen(ws, n)
            except Exception as e:
                print("connection", n, "lost:", repr(e))
                time.sleep(5)
    finally:
        close()


if __name__ == "__main__":
    main()