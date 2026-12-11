"""Point-in-time analog memory (method of analogues / k-nearest-neighbour forecasting).

At date t we may only retrieve past date i if its outcome y[i] (which spans i+1 .. i+h)
was fully observed by t, i.e. i <= t - h - 1. Anything looser leaks the future.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def knn_forecast(keys: np.ndarray, y: pd.Series, k: int = 50, h: int = 21,
                 min_memory: int = 504, return_idx: bool = False):
    """Forecast y[t] as the mean of y over the k nearest *visible* past keys (Euclidean).

    keys: (N, d) array aligned with y.index. Normalise rows first if you want cosine.
    min_memory: no forecast until this many past states are visible (~2 years).
    """
    K = np.asarray(keys, float)
    Y = y.to_numpy(float)
    out = np.full(len(Y), np.nan)
    neighbours = {}
    for t in range(len(Y)):
        last = t - h - 1                      # newest visible memory
        if last + 1 < min_memory:
            continue
        d = ((K[: last + 1] - K[t]) ** 2).sum(1)
        nn = np.argpartition(d, k)[:k]
        out[t] = Y[nn].mean()
        if return_idx:
            neighbours[y.index[t]] = y.index[nn[np.argsort(d[nn])]]
    pred = pd.Series(out, index=y.index)
    return (pred, neighbours) if return_idx else pred
