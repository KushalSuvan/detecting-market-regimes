"""An in-memory exchange with the ccxt methods the bot uses."""

import pandas as pd


class FakeExchange:
    def __init__(self, closes: list[float], start: str, balances: dict[str, float],
                 timeframe_s: int = 3600, min_cost: float = 5.0):
        """
        Args:
            closes: Hourly closes; the last one is the bar still forming.
            start: Open time of the first bar (UTC).
        """
        self.start = pd.Timestamp(start, tz="UTC")
        self.closes = closes
        self.tf = pd.Timedelta(seconds=timeframe_s)
        self.balances = dict(balances)
        self.min_cost = min_cost
        self.orders = []
        self.urls = {"api": {"public": "fake"}}

    @property
    def price(self) -> float:
        return self.closes[-1]

    def fetch_ohlcv(self, symbol, timeframe, limit=None):
        rows = [[int((self.start + i * self.tf).timestamp() * 1000), c, c, c, c, 1.0]
                for i, c in enumerate(self.closes)]
        return rows[-limit:] if limit else rows

    def fetch_ticker(self, symbol):
        return {"last": self.price}

    def fetch_balance(self):
        return {"total": dict(self.balances), "free": dict(self.balances)}

    def market(self, symbol):
        base, quote = symbol.split("/")
        return {"base": base, "quote": quote,
                "limits": {"amount": {"min": 0.00001}, "cost": {"min": self.min_cost}}}

    def amount_to_precision(self, symbol, amount):
        return f"{int(amount * 1e5) / 1e5:.5f}"            # truncate to 5 decimals

    def create_market_order(self, symbol, side, amount, params=None):
        base, quote = symbol.split("/")
        sign = 1 if side == "buy" else -1
        self.balances[base] = self.balances.get(base, 0.0) + sign * amount
        self.balances[quote] = self.balances.get(quote, 0.0) - sign * amount * self.price
        order = {"id": str(len(self.orders) + 1), "symbol": symbol, "side": side,
                 "filled": amount, "average": self.price, "cost": amount * self.price,
                 "status": "closed", "fee": None, "clientOrderId": (params or {}).get("newClientOrderId")}
        self.orders.append(order)
        return order
