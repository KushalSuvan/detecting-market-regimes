"""The only code that sends orders."""

from dataclasses import replace

from trader.guards import GuardError, pre_trade
from trader.models import OrderIntent


class Gateway:
    """Checks each OrderIntent against the guards, then sends it via ccxt.

    The gateway fetches the real balance and market limits itself rather
    than trusting the caller.
    """

    def __init__(self, exchanges: dict, limits: dict):
        """
        Args:
            exchanges: {"binance": <ccxt exchange with markets loaded>}.
            limits: The [limits] section of config.toml.
        """
        self._exchanges = exchanges
        self._limits = limits

    def send(self, intent: OrderIntent, client_order_id: str | None = None) -> dict | None:
        """Check and send one order.

        Returns:
            The ccxt order dict, or None if the order was dust and skipped.

        Raises:
            GuardError: If a check fails. Nothing is sent.
        """
        if intent.venue not in self._exchanges:
            raise GuardError(f"unknown venue {intent.venue!r}")
        ex = self._exchanges[intent.venue]

        market = ex.market(intent.symbol)
        intent = replace(intent, amount=float(ex.amount_to_precision(intent.symbol, intent.amount)))

        balance = ex.fetch_balance()
        base = market["base"]
        base_held = balance["total"].get(base) or 0.0
        base_free = balance["free"].get(base) or 0.0

        if not pre_trade(intent, market, base_held, base_free, self._limits):
            return None

        params = {"newClientOrderId": client_order_id} if client_order_id else {}
        return ex.create_market_order(intent.symbol, intent.side, intent.amount, params=params)
