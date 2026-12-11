"""Regime-detection methods, run causally in fixed chunks.

Why chunks: the same bar must get the same numbers whether it is computed from history or
arrives live. So time is cut into chunks anchored to the clock (10s bars: UTC hours; 1m bars:
UTC days; 1h bars: 30-day blocks since the epoch). At each chunk start every model is refit on
data strictly before it, and every stateful thing (the HMM filter, the regime latch) restarts
from a fixed warm-up point before the chunk. Inside a chunk nothing is refit. A bar's output
therefore depends only on bars up to and including it, and on nothing about how you asked.

Methods (from ~/ssir; one lane each in the observatory):
  hmm       2-state Gaussian HMM on returns, forward filter only -> p = P(turbulent), and a
            latched regime that flips past 0.8 / back below 0.2           (notebook 01)
  shape     1-D Wasserstein k-means on sorted 30-bar windows -> calm / normal / wild (notebook 02)
  memory    point-in-time kNN over a state key; a past bar is only visible once its forward
            outcome is complete. -> novelty (how far today is from anything remembered),
            an analog forecast of forward vol, and the closest past moments   (notebook 03)
  baseline  realized-vol ratio, 10 bars vs 240 bars. The dumb method to beat.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import multivariate_normal
from sklearn.cluster import KMeans

from ..regimes import fit_hmm, hmm_filter
from .bars import LENS_MS

CFG = {   # bars per chunk (= refit cadence), bars to fit on, bars of memory, extra HMM options
    # 10s: quiet hours have many zero-return bars; a mild prior on each state's variance keeps
    # EM from spending the calm state on that point mass (sigma -> 0), which makes any move at
    # all read as turbulent. Tested on BTC: ~8 latched flips/h in the Dec 3 crash hour, ~25/h
    # in a quiet hour. (On 1s bars no setting gave persistent states.)
    "10s": dict(chunk=360, fit=1080, mem=2_160, hmm=dict(covars_prior=10.0, covars_weight=1.0)),
    "1m": dict(chunk=1440, fit=2880, mem=20_160, hmm={}),
    "1h": dict(chunk=720, fit=2160, mem=8_760, hmm={}),
}
H = 30           # forward horizon of the memory's outcome, bars
WIN = 30         # Wasserstein window, bars
FEAT = 240       # longest feature window, bars
K_NN = 20        # neighbours
HMM_WARM = 600   # bars of filtering before a chunk starts
NOV_REF = 300    # bars before a chunk used to set the novelty scale
P_UP, P_DOWN = 0.8, 0.2
NOV_ALARM = 2.5  # novelty ratio that counts as an alarm
RVR_ALARM = 2.5  # baseline: short vol / long vol ratio that counts as an alarm
REP_FIT = 600    # bars before a chunk the representation's projection is learned on
JUMP = 1.0       # faster than its 99th-percentile move before the chunk = a jump (Dec 3: ~6x a normal day)
VERSION = "v5"

COLUMNS = ["t", "o", "h", "l", "c", "v", "n", "buy", "r", "p", "reg", "w", "ws",
           "nov", "fc", "lrv", "rvr", "nn1", "nn2", "nn3", "e1", "e2", "e3", "jump",
           "x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "x9"]
# x1..x9: the 9 raw numbers the methods produce per bar, before any per-chunk scaling. The map
# view projects these in one fixed frame (engine.frame), so positions compare across chunks.
XCOLS = [f"x{i}" for i in range(1, 10)]
XNAMES = ["HMM P(turbulent)", "dist. to calm shape", "dist. to normal shape", "dist. to wild shape",
          "vol, 10 bars", "vol, 60 bars", "vol, 240 bars", "return, 60 bars", "drawdown, 240 bars"]


def warmup(lens: str) -> int:
    c = CFG[lens]
    # + NOV_REF: fit_models measures typical novelty on the bars just before the chunk
    return max(c["fit"] + WIN, c["mem"] + H + 1 + NOV_REF, HMM_WARM + REP_FIT + 1) + FEAT + 2


def chunk_start(lens: str, t: int) -> int:
    step, n = LENS_MS[lens], CFG[lens]["chunk"]
    return (t // step // n) * n * step


def chunk_ms(lens: str) -> int:
    return CFG[lens]["chunk"] * LENS_MS[lens]


# ---------- features ----------

@dataclass
class Arrays:
    t: np.ndarray
    c: np.ndarray
    r: np.ndarray      # r[i] = log c[i] / c[i-1]
    keys: np.ndarray   # memory state key per bar
    fwd: np.ndarray    # log rms of returns i+1 .. i+H: read only for i <= now - H - 1
    lrv: np.ndarray    # log rms over the last 10 bars
    rvr: np.ndarray    # baseline ratio


def arrays(bars: pd.DataFrame) -> Arrays:
    c = bars["c"].to_numpy(float)
    r = np.diff(np.log(c), prepend=np.nan)
    s2 = pd.Series(r * r)
    lrv = {w: np.log(np.sqrt(s2.rolling(w).mean().to_numpy()) + 1e-7) for w in (10, 60, FEAT)}
    ret60 = pd.Series(r).rolling(60).sum().to_numpy()
    dd = np.log(c / pd.Series(c).rolling(FEAT).max().to_numpy())
    keys = np.column_stack([lrv[10], lrv[60], lrv[FEAT], ret60 * 30, dd * 10])
    fwd = np.log(np.sqrt(s2[::-1].rolling(H).mean()[::-1].shift(-1).to_numpy()) + 1e-7)
    return Arrays(bars.index.to_numpy("int64"), c, r, keys, fwd, lrv[10], np.exp(lrv[10] - lrv[FEAT]))


# ---------- models fitted at a chunk start ----------

@dataclass
class Models:
    s: int                 # chunk start time
    hmm: object
    scale: float           # returns are divided by this before the HMM sees them
    centroids: np.ndarray  # (3, WIN), calm -> wild
    key_mu: np.ndarray
    key_sd: np.ndarray
    nov_ref: float         # typical neighbour distance just before the chunk
    rep_mu: np.ndarray | None = None   # representation: standardizer,
    rep_sd: np.ndarray | None = None
    comps: np.ndarray | None = None    # 3 principal directions (3, 9),
    comp_sd: np.ndarray | None = None  # their spread,
    speed_ref: float = 1.0             # and its 99th-percentile move per bar


def fit_models(lens: str, A: Arrays, si: int) -> Models:
    """Fit everything on bars strictly before index si (the chunk's first bar)."""
    c = CFG[lens]
    tr = A.r[si - c["fit"]: si]
    scale = float(np.std(tr)) or 1e-9
    hmm = fit_hmm((tr / scale)[:, None], k=2, seeds=range(3), **c["hmm"])

    win = np.sort(sliding_window_view(A.r[si - c["fit"] - WIN + 1: si], WIN), axis=1)
    km = KMeans(3, n_init=10, random_state=0).fit(win)
    cent = km.cluster_centers_[np.argsort(km.cluster_centers_.std(1))]

    K = A.keys[si - c["fit"]: si]
    m = Models(s=int(A.t[si]), hmm=hmm, scale=scale, centroids=cent,
               key_mu=K.mean(0), key_sd=K.std(0) + 1e-8, nov_ref=1.0)
    raw, _, _ = memory_rows(lens, m, A, np.arange(si - NOV_REF, si))
    m.nov_ref = float(np.median(raw)) or 1.0

    # the representation: learn a 3-D projection on the REP_FIT bars before the chunk
    rows = np.arange(si - REP_FIT, si)
    x = A.r[si - REP_FIT - HMM_WARM: si] / scale
    p = hmm_filter(hmm, x[:, None])[-REP_FIT:, 1]
    X = rep_matrix(m, A, rows, p)
    m.rep_mu, m.rep_sd = X.mean(0), X.std(0) + 1e-8
    Xs = (X - m.rep_mu) / m.rep_sd
    _, _, vt = np.linalg.svd(Xs, full_matrices=False)
    comps = vt[:3]
    # PCA's signs are arbitrary: fix them so the largest loading is positive, so the
    # same structure keeps the same orientation from one chunk to the next
    comps *= np.sign(comps[np.arange(3), np.abs(comps).argmax(1)])[:, None]
    Y = Xs @ comps.T
    m.comps, m.comp_sd = comps, Y.std(0) + 1e-8
    # moves are heavy-tailed: measure against the 99th percentile, not the median
    m.speed_ref = float(np.quantile(np.linalg.norm(np.diff(Y / m.comp_sd, axis=0), axis=1), 0.99)) or 1.0
    return m


def rep_matrix(m: Models, A: Arrays, rows: np.ndarray, p: np.ndarray) -> np.ndarray:
    """What the methods produce for each bar, side by side (9 numbers): the HMM's
    P(turbulent), the distance to each Wasserstein centroid, and the memory's state key."""
    X = inputs(m, A, rows, p)
    X[:, 4:] = (X[:, 4:] - m.key_mu) / m.key_sd
    return X


def inputs(m: Models, A: Arrays, rows: np.ndarray, p: np.ndarray) -> np.ndarray:
    """The same 9 numbers, with the memory key unscaled (x1..x9)."""
    _, _, d = shape_rows(m, A, rows)
    return np.column_stack([p, np.log(d + 1e-9), A.keys[rows]])


def project(m: Models, X: np.ndarray) -> np.ndarray:
    """Representation -> 3 numbers, each squashed into 0..1 (0.5 = typical)."""
    return ((X - m.rep_mu) / m.rep_sd) @ m.comps.T / m.comp_sd


# ---------- per-row methods ----------

def hmm_step(m: Models, a: np.ndarray | None, x: float) -> np.ndarray:
    """One step of ssir.regimes.hmm_filter (same arithmetic), carrying the state vector."""
    h = m.hmm
    logb = np.array([multivariate_normal(h.means_[j], h.covars_[j]).logpdf([x]) for j in range(h.n_components)])
    a = h.startprob_.copy() if a is None else a @ h.transmat_
    a = a * np.exp(logb - logb.max())
    return a / a.sum()


def latch(state: int | None, p: float) -> int:
    if state is None:
        return int(p >= 0.5)
    if state == 0 and p > P_UP:
        return 1
    if state == 1 and p < P_DOWN:
        return 0
    return state


def memory_rows(lens: str, m: Models, A: Arrays, rows: np.ndarray):
    """Novelty, analog forecast and the 3 closest well-separated past bars, per row.

    Bar i is visible from row t only if its outcome (returns i+1..i+H) finished by t,
    i.e. i <= t - H - 1, and only the last `mem` such bars are kept."""
    mem = CFG[lens]["mem"]
    Z = (A.keys - m.key_mu) / m.key_sd
    raw = np.empty(len(rows)); fc = np.empty(len(rows)); nn = np.full((len(rows), 3), -1, dtype="int64")
    for b0 in range(0, len(rows), 256):
        q = rows[b0: b0 + 256]
        p0, p1 = q[0] - H - mem, q[-1] - H          # pool indices [p0, p1)
        pool, qz = Z[p0:p1], Z[q]
        d = (qz * qz).sum(1)[:, None] + (pool * pool).sum(1)[None, :] - 2.0 * qz @ pool.T
        np.maximum(d, 0.0, out=d)
        lo = (q - H - mem) - p0                    # each row's visible window in pool coords
        hi = (q - H - 1) - p0
        j = np.arange(p1 - p0)
        d[(j[None, :] < lo[:, None]) | (j[None, :] > hi[:, None])] = np.inf
        d[~np.isfinite(d)] = np.inf
        part = np.argpartition(d, K_NN, axis=1)[:, :K_NN]
        dk = np.take_along_axis(d, part, 1)
        order = np.argsort(dk, axis=1)
        part, dk = np.take_along_axis(part, order, 1), np.take_along_axis(dk, order, 1)
        raw[b0: b0 + len(q)] = np.sqrt(dk).mean(1)
        fc[b0: b0 + len(q)] = A.fwd[part + p0].mean(1)
        for i in range(len(q)):           # echoes: closest neighbours at least H bars apart
            picked = []
            for idx in part[i] + p0:
                if all(abs(idx - p) > H for p in picked):
                    picked.append(idx)
                if len(picked) == 3:
                    break
            nn[b0 + i, : len(picked)] = A.t[picked]
    return raw, fc, nn


def shape_rows(m: Models, A: Arrays, rows: np.ndarray):
    win = np.sort(sliding_window_view(A.r, WIN)[rows - WIN + 1], axis=1)
    d = np.sqrt(((win[:, None, :] - m.centroids[None]) ** 2).mean(-1))
    return d.argmin(1), d[:, 0] / (d[:, 0] + d[:, 2] + 1e-12), d


# ---------- the one function both history and live call ----------

@dataclass
class Carry:
    a: np.ndarray | None = None
    state: int | None = None
    prev: np.ndarray | None = None   # last projected representation, for the jump speed


def apply(lens: str, m: Models, A: Arrays, bars: pd.DataFrame, si: int, i0: int, i1: int,
          carry: Carry | None) -> tuple[pd.DataFrame, Carry]:
    """Outputs for rows [max(i0, si), i1). With carry=None the filter and latch start fresh at
    si - HMM_WARM, exactly as history does; with a carry they continue from row i0."""
    if carry is None:
        start = si - HMM_WARM
        x = A.r[start:i1] / m.scale
        p_all = hmm_filter(m.hmm, x[:, None])                # ssir's own causal filter
        carry = Carry(a=p_all[-1].copy(), state=None)
        st, regs = None, []
        for p in p_all[:, 1]:
            st = latch(st, p)
            regs.append(st)
        carry.state = st
        lo = max(i0, si)
        p = p_all[lo - start:, 1]
        reg = np.array(regs[lo - start:])
        prev_row = np.array([lo - 1])
        carry.prev = project(m, rep_matrix(m, A, prev_row, p_all[lo - 1 - start: lo - start, 1]))[0]
    else:
        lo = i0
        ps, regs = [], []
        a, st = carry.a, carry.state
        for i in range(i0, i1):
            a = hmm_step(m, a, A.r[i] / m.scale)
            st = latch(st, a[1])
            ps.append(a[1]); regs.append(st)
        carry = Carry(a=a, state=st, prev=carry.prev)
        p, reg = np.array(ps), np.array(regs)

    rows = np.arange(lo, i1)
    if not len(rows):
        return pd.DataFrame(columns=COLUMNS), carry
    w, ws, _ = shape_rows(m, A, rows)
    raw, fc, nn = memory_rows(lens, m, A, rows)
    Xr = inputs(m, A, rows, p)
    X = Xr.copy()
    X[:, 4:] = (X[:, 4:] - m.key_mu) / m.key_sd
    Y = project(m, X)
    speed = np.linalg.norm(np.diff(np.vstack([carry.prev[None], Y]), axis=0), axis=1) / m.speed_ref
    carry.prev = Y[-1]
    # squash into 0..1; a crash sits many s.d. from the bars the projection was learned on,
    # so the squash is gentle (tanh(y/4)) or a whole crash day pins at the edge
    e = 0.5 + 0.5 * np.tanh(Y / 4)
    b = bars.iloc[lo:i1]
    out = pd.DataFrame({
        "t": A.t[rows], "o": b["o"].to_numpy(), "h": b["h"].to_numpy(), "l": b["l"].to_numpy(),
        "c": A.c[rows], "v": b["v"].to_numpy(), "n": b["n"].to_numpy(), "buy": b["buy"].to_numpy(),
        "r": A.r[rows], "p": p, "reg": reg, "w": w, "ws": ws, "nov": raw / m.nov_ref, "fc": fc,
        "lrv": A.lrv[rows], "rvr": A.rvr[rows], "nn1": nn[:, 0], "nn2": nn[:, 1], "nn3": nn[:, 2],
        "e1": e[:, 0], "e2": e[:, 1], "e3": e[:, 2], "jump": speed,
        **{k: Xr[:, j] for j, k in enumerate(XCOLS)},
    })
    return out, carry


def compute_chunk(lens: str, bars: pd.DataFrame, s: int) -> tuple[pd.DataFrame, Models, Carry, Arrays]:
    """All outputs for the chunk starting at s. `bars` must start warmup(lens) bars before s
    and may end anywhere inside the chunk (a partial chunk, while it is still live)."""
    si = int(np.searchsorted(bars.index.to_numpy(), s))
    if si < warmup(lens):
        raise ValueError(f"need {warmup(lens)} bars before the chunk, got {si}")
    A = arrays(bars)
    m = fit_models(lens, A, si)
    out, carry = apply(lens, m, A, bars, si, si, len(bars), None)
    return out, m, carry, A
