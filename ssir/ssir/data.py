"""Market data: real (Yahoo) or synthetic regime-switching, cached to parquet."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Equities, tech, long bonds, gold, high yield credit, dollar, and implied vol.
DEFAULT_TICKERS = ["SPY", "QQQ", "TLT", "GLD", "HYG", "UUP", "^VIX"]


def load_yahoo(tickers=DEFAULT_TICKERS, start="2005-01-01", refresh=False) -> pd.DataFrame:
    """Adjusted close prices, one column per ticker, cached in data/prices.parquet."""
    path = DATA_DIR / "prices.parquet"
    if path.exists() and not refresh:
        return pd.read_parquet(path)
    import yfinance as yf

    px = yf.download(tickers, start=start, auto_adjust=True, progress=False)["Close"]
    px = px[tickers].dropna(how="any")
    px.columns = [c.replace("^", "") for c in px.columns]
    DATA_DIR.mkdir(exist_ok=True)
    px.to_parquet(path)
    return px


# --- synthetic market with known regimes (ground truth for sanity checks) ---

REGIMES = {
    # name: (annual drift per asset scale, annual vol scale, equity/bond correlation)
    "calm_bull": dict(mu=0.12, vol=0.6, rho_eb=-0.3),
    "choppy": dict(mu=0.00, vol=1.0, rho_eb=0.0),
    "crisis": dict(mu=-0.45, vol=2.8, rho_eb=-0.6),
    "inflation": dict(mu=-0.05, vol=1.3, rho_eb=0.5),  # stocks & bonds fall together
}
# rows: from, cols: to. Regimes are sticky; crisis is short.
TRANSITION = np.array([
    [0.990, 0.007, 0.002, 0.001],
    [0.010, 0.980, 0.006, 0.004],
    [0.020, 0.020, 0.960, 0.000],
    [0.004, 0.008, 0.003, 0.985],
])


def synthetic_market(n_days=5000, seed=7, start="2005-01-03"):
    """Six-asset (SPY, QQQ, TLT, GLD, HYG, UUP) plus a VIX-like series, Markov regime switching.

    Returns (prices DataFrame, regime Series of names).
    """
    rng = np.random.default_rng(seed)
    names = list(REGIMES)
    base_vol = np.array([0.16, 0.20, 0.13, 0.15, 0.08, 0.07]) / np.sqrt(252)
    # Per asset sensitivity to the regime drift: equities +, bonds/gold/dollar hedge-ish.
    drift_beta = np.array([1.0, 1.3, -0.3, -0.2, 0.6, -0.2])

    s = np.zeros(n_days, dtype=int)
    for t in range(1, n_days):
        s[t] = rng.choice(4, p=TRANSITION[s[t - 1]])

    rets = np.zeros((n_days, 6))
    for k, name in enumerate(names):
        p = REGIMES[name]
        corr = np.eye(6)
        corr[0, 1] = corr[1, 0] = 0.9           # SPY/QQQ
        corr[0, 4] = corr[4, 0] = 0.6           # SPY/HYG
        corr[1, 4] = corr[4, 1] = 0.55
        for eq in (0, 1, 4):                     # equity-ish vs TLT
            corr[eq, 2] = corr[2, eq] = p["rho_eb"] * (1 if eq != 4 else 0.5)
        corr[2, 3] = corr[3, 2] = 0.2
        sd = base_vol * p["vol"]
        cov = corr * np.outer(sd, sd)
        mu = drift_beta * p["mu"] / 252
        idx = np.where(s == k)[0]
        rets[idx] = rng.multivariate_normal(mu, cov, size=len(idx), method="eigh")

    # VIX-like: mean-reverting log level pulled toward a regime target.
    target = np.log(np.array([13, 19, 40, 24]))[s]
    lv = np.zeros(n_days)
    lv[0] = target[0]
    for t in range(1, n_days):
        lv[t] = lv[t - 1] + 0.08 * (target[t] - lv[t - 1]) - 4.0 * rets[t, 0] + rng.normal(0, 0.04)

    dates = pd.bdate_range(start, periods=n_days)
    px = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=dates,
                      columns=["SPY", "QQQ", "TLT", "GLD", "HYG", "UUP"])
    px["VIX"] = np.exp(lv)
    regime = pd.Series(np.array(names)[s], index=dates, name="true_regime")
    return px, regime


def load(source="yahoo", **kw):
    """Uniform entry point. Returns (prices, true_regime or None)."""
    if source == "synthetic":
        return synthetic_market(**kw)
    return load_yahoo(**kw), None
