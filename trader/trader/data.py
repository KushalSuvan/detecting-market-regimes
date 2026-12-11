"""Market data handed to strategies.

Strategies only ever see a data object with a `bars()` method, never the
exchange itself. A backtest version with the same method can later read
from parquet instead.
"""

import ccxt
import pandas as pd


class LiveData:
    """Closed OHLCV bars fetched from an exchange."""

    def __init__(self, ex, now: pd.Timestamp | None = None):
        self._ex = ex
        self._now = now

    def bars(self, symbol: str, timeframe: str, n: int) -> pd.DataFrame:
        """Return the last `n` closed bars.

        The bar that is still forming is dropped, so the result matches what
        a backtest would have seen.

        Returns:
            DataFrame indexed by bar open time (UTC) with columns
            open, high, low, close, volume.
        """
        raw = self._ex.fetch_ohlcv(symbol, timeframe, limit=n + 1)
        df = pd.DataFrame(raw, columns=["open_time", "open", "high", "low", "close", "volume"])
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        df = df.set_index("open_time")

        now = self._now or pd.Timestamp.now(tz="UTC")
        bar_len = pd.Timedelta(seconds=ccxt.Exchange.parse_timeframe(timeframe))
        closed = df[df.index + bar_len <= now]
        return closed.tail(n)
