"""The properties the observatory relies on: history and live agree, nothing looks ahead,
and the order book follows Binance's sync rules (as ~/pipeline's silver/gold jobs do)."""
import logging

import numpy as np
import pandas as pd
import pytest

from ssir.observatory import methods as M
from ssir.observatory.bars import LENS_MS, aggregate, complete_grid

logging.getLogger("hmmlearn").setLevel(logging.ERROR)
LENS = "10s"
STEP = LENS_MS[LENS]


def synthetic_bars(n, seed=1, t0=1_700_000_000_000):
    """Bars with planted volatility regimes, on the 10s grid, starting at a chunk boundary."""
    rng = np.random.default_rng(seed)
    t0 = M.chunk_start(LENS, t0)
    state, r = 0, np.empty(n)
    for i in range(n):
        if rng.random() > (0.995 if state == 0 else 0.98):
            state = 1 - state
        r[i] = rng.normal(0, 3e-4 if state else 1e-4)
    c = 50_000 * np.exp(np.cumsum(r))
    idx = pd.Index(t0 + STEP * np.arange(n, dtype="int64"), name="t")
    return pd.DataFrame({"o": c, "h": c * 1.0001, "l": c * 0.9999, "c": c, "v": 1.0, "n": 10.0, "buy": 0.5}, index=idx)


@pytest.fixture(scope="module")
def setup():
    w, chunk = M.warmup(LENS), M.CFG[LENS]["chunk"]
    bars = synthetic_bars(w + 2 * chunk + 50)
    s = int(bars.index[w + chunk])           # a chunk start with enough warm-up before it
    s = M.chunk_start(LENS, s)
    lo = int(np.searchsorted(bars.index, s)) - w
    return bars.iloc[lo:], s


def test_live_increments_equal_history(setup):
    bars, s = setup
    si = int(np.searchsorted(bars.index, s))
    end = si + 120
    hist, *_ = M.compute_chunk(LENS, bars.iloc[:end], s)
    # live: start with the first 40 bars of the chunk, then feed bars one by one with the carry
    live, m, carry, _ = M.compute_chunk(LENS, bars.iloc[: si + 40], s)
    rows = [live]
    for i in range(si + 40, end):
        A = M.arrays(bars.iloc[: i + 1])
        out, carry = M.apply(LENS, m, A, bars.iloc[: i + 1], si, i, i + 1, carry)
        rows.append(out)
    live = pd.concat(rows, ignore_index=True)
    pd.testing.assert_frame_equal(hist.reset_index(drop=True), live, check_dtype=False, rtol=1e-9)


def test_outputs_ignore_the_future(setup):
    bars, s = setup
    si = int(np.searchsorted(bars.index, s))
    a, *_ = M.compute_chunk(LENS, bars.iloc[: si + 200], s)
    shocked = bars.iloc[: si + 200].copy()
    shocked.iloc[si + 100:, shocked.columns.get_loc("c")] *= np.exp(np.cumsum(np.full(100, 0.01)))
    b, *_ = M.compute_chunk(LENS, shocked, s)
    pd.testing.assert_frame_equal(a.iloc[:100], b.iloc[:100])
    assert not np.allclose(a["p"].iloc[150:], b["p"].iloc[150:])  # and the shock does show up later


def test_memory_only_sees_finished_outcomes(setup):
    bars, s = setup
    si = int(np.searchsorted(bars.index, s))
    out, *_ = M.compute_chunk(LENS, bars.iloc[: si + 100], s)
    for col in ("nn1", "nn2", "nn3"):
        seen = out[out[col] >= 0]
        assert (seen[col] <= seen["t"] - (M.H + 1) * STEP).all()
        assert (seen[col] >= seen["t"] - (M.H + M.CFG[LENS]["mem"]) * STEP).all()


def test_hmm_finds_planted_turbulence(setup):
    bars, s = setup
    si = int(np.searchsorted(bars.index, s))
    out, *_ = M.compute_chunk(LENS, bars.iloc[: si + M.CFG[LENS]["chunk"]], s)
    hi = np.abs(out["r"]) > 4e-4          # only the turbulent state makes moves this big
    assert out["p"][hi].mean() > out["p"][~hi].mean() + 0.3


def test_aggregate_and_grid():
    t = 1_700_000_000_000 // 10_000 * 10_000
    base = pd.DataFrame({"o": np.arange(25.0), "h": np.arange(25.0) + 1, "l": np.arange(25.0) - 1,
                         "c": np.arange(25.0) + 0.5, "v": 1.0, "n": 2.0, "buy": 0.25},
                        index=pd.Index(t + 1000 * np.arange(25, dtype="int64"), name="t"))
    out = aggregate(base, "10s")
    assert len(out) == 2                          # the partial third bar is dropped
    first = out.iloc[0]
    assert (first.o, first.h, first.l, first.c, first.v, first.n) == (0, 10, -1, 9.5, 10, 20)
    assert first.buy == pytest.approx(0.25)
    holes = base.drop(base.index[[3, 4]])
    filled = complete_grid(holes, "1s", t, t + 25_000)
    assert len(filled) == 25 and filled["v"].iloc[3] == 0 and filled["c"].iloc[3] == base["c"].iloc[2]


def test_representation_is_bounded_and_jumps_on_a_shock(setup):
    bars, s = setup
    si = int(np.searchsorted(bars.index, s))
    shocked = bars.iloc[: si + 200].copy()
    shocked.iloc[si + 100:, shocked.columns.get_loc("c")] *= np.exp(np.cumsum(np.random.default_rng(0).normal(0, 3e-3, 100)))
    out, *_ = M.compute_chunk(LENS, shocked, s)
    for c in ("e1", "e2", "e3"):
        assert out[c].between(0, 1).all()
    assert out["jump"].iloc[100:110].max() > M.JUMP > out["jump"].iloc[:100].median()
