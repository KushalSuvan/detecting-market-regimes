"""Turning a portfolio target into orders. Pure: no I/O."""

from trader.models import OrderIntent, SpotPortfolioTarget


def base_of(symbol: str) -> str:
    """"BTC/USDT" → "BTC"."""
    return symbol.split("/")[0]


def equity_of(balances: dict[str, float], prices: dict[str, float], quote: str) -> float:
    """Account value in the quote asset: quote balance plus every base held, at current prices."""
    return balances.get(quote, 0.0) + sum(
        balances.get(base_of(s), 0.0) * p for s, p in prices.items())


def to_order_intents(target: SpotPortfolioTarget, venue: str,
                     balances: dict[str, float], prices: dict[str, float],
                     quote: str) -> list[OrderIntent]:
    """Compute the orders that move the account to the target's latest weights.

    Args:
        target: The strategy's validated weights; only the latest row is used.
        venue: Exchange name the orders are for.
        balances: Total balance per asset, e.g. {"USDT": 60, "BTC": 0.0005}.
        prices: Current price per symbol, in the quote asset. Must cover every
            symbol in the target and every symbol whose base you hold;
            symbols missing from the target are treated as weight 0 (sold).
        quote: The quote asset, e.g. "USDT".

    Returns:
        One intent per symbol whose holding differs from its target, sells
        first so they free up quote for the buys. Tiny differences are kept;
        the gateway skips anything below the exchange minimum.
    """
    w = target.latest
    missing = set(w) - set(prices)
    if missing:
        raise ValueError(f"no price for target symbols {sorted(missing)}")

    equity = equity_of(balances, prices, quote)
    intents = []
    for symbol, price in prices.items():
        held_value = balances.get(base_of(symbol), 0.0) * price
        delta_value = w.get(symbol, 0.0) * equity - held_value
        if delta_value == 0:
            continue
        side = "buy" if delta_value > 0 else "sell"
        intents.append(OrderIntent(venue, symbol, side, abs(delta_value) / price, price))

    return sorted(intents, key=lambda i: i.side != "sell")
