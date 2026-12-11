"""One feature frame shared by every experiment.

Columns
-------
r            SPY daily log return
lrv_5/22/66  log annualised realized vol over 1 week / 1 month / 1 quarter (HAR-style horizons)
ret_22/66    SPY trailing 1m / 3m log return
drawdown     log distance from trailing 1y high
lvix         log VIX
corr_sb      63d SPY/TLT return correlation (sign flips mark inflation vs deflation regimes)
credit_22    1m HYG minus TLT return (credit stress)
y_vol        TARGET: log annualised realized vol over the NEXT h days
y_ret        PLACEBO TARGET: SPY log return over the NEXT h days (should be ~unpredictable)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ANN = np.sqrt(252)
STATE_COLS = ["lrv_5", "lrv_22", "lrv_66", "ret_22", "ret_66", "drawdown", "lvix", "corr_sb", "credit_22"]
HAR_COLS = ["lrv_5", "lrv_22", "lrv_66"]


def log_returns(px: pd.DataFrame) -> pd.DataFrame:
    return np.log(px).diff().dropna()


def build_frame(px: pd.DataFrame, h: int = 21) -> pd.DataFrame:
    r = log_returns(px)
    s = r["SPY"]
    f = pd.DataFrame(index=r.index)
    f["r"] = s
    for w in (5, 22, 66):
        f[f"lrv_{w}"] = np.log(s.rolling(w).std() * ANN)
    f["ret_22"] = s.rolling(22).sum()
    f["ret_66"] = s.rolling(66).sum()
    spy = px["SPY"].reindex(r.index)
    f["drawdown"] = np.log(spy / spy.rolling(252, min_periods=1).max())
    f["lvix"] = np.log(px["VIX"].reindex(r.index))
    f["corr_sb"] = s.rolling(63).corr(r["TLT"])
    f["credit_22"] = (r["HYG"] - r["TLT"]).rolling(22).sum()
    # forward targets: value at t uses returns t+1 .. t+h only
    f["y_vol"] = np.log(s[::-1].rolling(h).std()[::-1].shift(-1) * ANN)
    f["y_ret"] = s[::-1].rolling(h).sum()[::-1].shift(-1)
    return f.dropna(subset=STATE_COLS)


class Standardizer:
    """Fit on the training slice only."""

    def fit(self, x):
        x = np.asarray(x, float)
        self.mu, self.sd = x.mean(0), x.std(0) + 1e-8
        return self

    def __call__(self, x):
        return (np.asarray(x, float) - self.mu) / self.sd


def make_windows(r: pd.DataFrame, window=60):
    """(N, window, C) trailing windows; dates[i] is the last day inside window i."""
    a = r.to_numpy(np.float32)
    ends = np.arange(window, len(a) + 1)
    return np.stack([a[e - window:e] for e in ends]), r.index[ends - 1]
