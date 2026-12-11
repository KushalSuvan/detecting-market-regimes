"""Moving-average crossover, long/flat, one symbol."""

import numpy as np
import pandas as pd

from trader.models import SpotPortfolioTarget


def mac(data, symbol: str = "BTC/USDT", timeframe: str = "1h",
        slow: int = 100, fast: int = 10, weight: float = 0.99) -> SpotPortfolioTarget:
    """Hold `weight` of equity in `symbol` while the fast MA is above the slow MA.

    Each row's weight is decided from bars up to and including that row's
    bar. Live, the last row is traded right away (at the start of the next
    bar). A backtest must shift the weights by one bar before applying
    returns.

    Args:
        data: Anything with a .bars(symbol, timeframe, n) method.
        weight: Weight when long. Slightly below 1 leaves room for fees.
    """
    bars = data.bars(symbol, timeframe, slow + 1)
    close = bars["close"]
    fast_ma = close.rolling(fast).mean()
    slow_ma = close.rolling(slow).mean()

    long = np.where(slow_ma.isna(), 0.0, np.where(fast_ma > slow_ma, weight, 0.0))
    return SpotPortfolioTarget(pd.DataFrame({symbol: long}, index=bars.index))
