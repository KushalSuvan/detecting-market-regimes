"""The data types passed between the pipeline stages."""

from dataclasses import dataclass

import pandas as pd

EPS = 1e-9

try:
    frozendict  # built in from Python 3.15
except NameError:  # 3.14 and earlier: a read-only view over a private dict
    from types import MappingProxyType

    def frozendict(*args, **kwargs):  # noqa: D103
        return MappingProxyType(dict(*args, **kwargs))


def validate_spot_weights(w: pd.DataFrame) -> pd.DataFrame:
    """Validate a matrix of spot portfolio weights.

    Each row is one decision time and each column one instrument. A row's
    weights are the fractions of equity to hold in each instrument; whatever
    is left (1 - row sum) stays in the quote asset. Spot cannot short, so
    weights must be non-negative and each row must sum to at most 1.

    Args:
        w: Weights indexed by timestamp, with instrument symbols
            (e.g. "BTC/USDT") as columns.

    Returns:
        The same DataFrame, unchanged, if every row is valid.

    Raises:
        ValueError: If the frame is empty, or any row contains NaN, a weight
            below -EPS, or weights summing to more than 1 + EPS.
    """
    if w.empty:
        raise ValueError("[SPOT PORTFOLIO] empty weights")

    problems = []
    nan_rows = w.index[w.isna().any(axis=1)]
    if len(nan_rows):
        problems.append(f"NaN weights at {list(nan_rows)}")
    neg_rows = w.index[(w < -EPS).any(axis=1)]
    if len(neg_rows):
        problems.append(f"negative weights at {list(neg_rows)}")
    over_rows = w.index[w.sum(axis=1) > 1 + EPS]
    if len(over_rows):
        problems.append(f"weights sum > 1 at {list(over_rows)}")

    if problems:
        raise ValueError("[SPOT PORTFOLIO] " + "; ".join(problems))
    return w


class SpotPortfolioTarget:
    """What a spot strategy returns: a validated, immutable weight matrix.

    Built from a DataFrame (rows = timestamps, columns = symbols). The frame
    is validated, then copied into immutable storage: tuples of frozendicts.
    The DataFrame itself is not kept, so nothing can reach it afterwards, and
    every attribute assignment raises. Only read access is offered:

        t[time]            -> frozendict {symbol: weight} for that row
        t[time, symbol]    -> float
        t.latest           -> frozendict for the last row
        t.asof             -> timestamp of the last row
        t.index, t.symbols -> tuples

    Raises:
        ValueError: If the weights are invalid (see validate_spot_weights) or
            the index is not unique, increasing, timezone-aware timestamps.
    """

    __slots__ = ("_index", "_symbols", "_rows", "_pos")

    def __init__(self, weights: pd.DataFrame):
        validate_spot_weights(weights)
        idx = weights.index
        if not isinstance(idx, pd.DatetimeIndex) or idx.tz is None:
            raise ValueError("[SPOT PORTFOLIO] index must be timezone-aware timestamps")
        if not (idx.is_unique and idx.is_monotonic_increasing):
            raise ValueError("[SPOT PORTFOLIO] index must be unique and increasing")
        if not weights.columns.is_unique:
            raise ValueError("[SPOT PORTFOLIO] duplicate symbols")

        symbols = tuple(str(c) for c in weights.columns)
        rows = tuple(frozendict(zip(symbols, map(float, values)))
                     for values in weights.to_numpy(dtype=float))
        index = tuple(idx)
        set_ = object.__setattr__                     # the only writes, during construction
        set_(self, "_symbols", symbols)
        set_(self, "_rows", rows)
        set_(self, "_index", index)
        set_(self, "_pos", frozendict({t: i for i, t in enumerate(index)}))

    def __setattr__(self, name, value):
        raise AttributeError("SpotPortfolioTarget is immutable")

    def __delattr__(self, name):
        raise AttributeError("SpotPortfolioTarget is immutable")

    def __getitem__(self, key):
        if isinstance(key, tuple):
            time, symbol = key
            return self._rows[self._pos[pd.Timestamp(time)]][symbol]
        return self._rows[self._pos[pd.Timestamp(key)]]

    def __len__(self) -> int:
        return len(self._rows)

    def __repr__(self) -> str:
        return f"SpotPortfolioTarget(asof={self.asof}, latest={dict(self.latest)}, rows={len(self)})"

    @property
    def latest(self) -> frozendict:
        """The last row: {symbol: weight}."""
        return self._rows[-1]

    @property
    def asof(self) -> pd.Timestamp:
        """Timestamp of the last row (open time of the last closed bar)."""
        return self._index[-1]

    @property
    def index(self) -> tuple:
        return self._index

    @property
    def symbols(self) -> tuple:
        return self._symbols


@dataclass(frozen=True)
class OrderIntent:
    """An order we would like to send. Plain data: no exchange objects.

    Attributes:
        venue: Exchange name, e.g. "binance".
        symbol: Market, e.g. "BTC/USDT".
        side: "buy" or "sell".
        amount: Quantity in the base asset (BTC). The gateway rounds it.
        price: Current price in the quote asset, used for value checks and
            as the reference for slippage.
    """

    venue: str
    symbol: str
    side: str
    amount: float
    price: float
