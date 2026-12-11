"""Out-of-sample evaluation shared by every experiment.

- Linear models are fit on the training period only and scored on the test period.
- OOS R² is measured against a point-in-time expanding mean (Campbell & Thompson, 2008):
  R² > 0 means the model beats "predict the historical average known at the time".
- Diebold-Mariano test with Newey-West variance, lag = h, because h-day-ahead targets
  overlap and their forecast errors are autocorrelated (naive t-stats would be inflated).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LinearRegression


def expanding_benchmark(y: pd.Series, h: int) -> pd.Series:
    return y.shift(h + 1).expanding(min_periods=252).mean()


def dm_test(y, f_base, f_new, lag):
    """t > 0 (and small p) means f_new has lower squared error than f_base."""
    d = ((y - f_base) ** 2 - (y - f_new) ** 2).to_numpy()
    n, dbar = len(d), d.mean()
    u = d - dbar
    var = u @ u / n
    for L in range(1, lag + 1):
        var += 2 * (1 - L / (lag + 1)) * (u[L:] @ u[:-L]) / n
    t = dbar / np.sqrt(var / n)
    return t, 2 * (1 - norm.cdf(abs(t)))


def compare(df: pd.DataFrame, target: str, specs: dict, train_end: str, h: int = 21,
            base: str | None = None, eval_start: str | None = None):
    """Fit each spec (name -> list of columns) by OLS on train, score on test.

    Returns (table, test predictions). `base` names the spec the DM test compares against.
    """
    cols = sorted({c for v in specs.values() for c in v})
    d = df.dropna(subset=cols + [target]).copy()
    if eval_start:
        d = d.loc[eval_start:]
    d["_bench"] = expanding_benchmark(df[target], h).reindex(d.index)
    d = d.dropna(subset=["_bench"])
    # purge: drop the last h training rows, whose targets reach into the test period
    tr, te = d.loc[:train_end].iloc[:-h], d.loc[train_end:].iloc[1:]
    preds = pd.DataFrame({"y": te[target], "bench": te["_bench"]})
    for name, xs in specs.items():
        m = LinearRegression().fit(tr[xs], tr[target])
        preds[name] = m.predict(te[xs])
    sse_b = ((preds.y - preds.bench) ** 2).sum()
    rows = {}
    for name in specs:
        row = {"oos_r2": 1 - ((preds.y - preds[name]) ** 2).sum() / sse_b,
               "rmse": np.sqrt(((preds.y - preds[name]) ** 2).mean())}
        if base and name != base:
            row["dm_t_vs_" + base], row["p"] = dm_test(preds.y, preds[base], preds[name], h)
        rows[name] = row
    print(f"train {tr.index[0].date()}..{tr.index[-1].date()} (n={len(tr)}) | "
          f"test {te.index[0].date()}..{te.index[-1].date()} (n={len(te)})")
    return pd.DataFrame(rows).T.round(4), preds
