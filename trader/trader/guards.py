"""Pre-trade checks. Pure functions: numbers and dicts in, return or raise.

Limits come from the [limits] section of config.toml: a `default` table,
optional per-symbol overrides under `symbols`, and an `account` table.
"""

from trader.models import OrderIntent


class GuardError(Exception):
    """This order must not be sent."""


class HaltError(GuardError):
    """Stop trading entirely until a human clears the halt."""


def limit(limits: dict, name: str, symbol: str) -> float:
    """Per-symbol override if present, else the default."""
    override = limits.get("symbols", {}).get(symbol, {})
    return override[name] if name in override else limits["default"][name]


def is_dust(intent: OrderIntent, market: dict) -> bool:
    """True if the order is below the exchange's minimum amount or value.

    Args:
        market: ex.market(symbol), which carries the exchange's limits.
    """
    min_amount = market["limits"]["amount"]["min"] or 0.0
    min_cost = market["limits"]["cost"]["min"] or 0.0
    return intent.amount < min_amount or intent.amount * intent.price < min_cost


def pre_trade(intent: OrderIntent, market: dict, base_held: float,
              base_free: float, limits: dict) -> bool:
    """Run all order-level checks.

    Returns:
        False if the order is dust (skip it), True if it may be sent.

    Raises:
        GuardError: If the order must not be sent.
    """
    if intent.side not in ("buy", "sell"):
        raise GuardError(f"bad side {intent.side!r}")
    if intent.amount <= 0 or intent.price <= 0:
        raise GuardError(f"non-positive amount or price: {intent}")
    if is_dust(intent, market):
        return False

    value = intent.amount * intent.price
    cap = limit(limits, "max_order_usdt", intent.symbol)
    if value > cap:
        raise GuardError(f"{intent.symbol}: order value {value:.2f} > max_order_usdt {cap}")

    signed = intent.amount if intent.side == "buy" else -intent.amount
    after = (base_held + signed) * intent.price
    cap = limit(limits, "max_position_usdt", intent.symbol)
    if after > cap:
        raise GuardError(f"{intent.symbol}: position after order {after:.2f} > max_position_usdt {cap}")

    if intent.side == "sell" and intent.amount > base_free:
        raise GuardError(f"{intent.symbol}: sell {intent.amount} > free {base_free}")
    return True


def check_drawdown(equity: float, high_water: float | None, limits: dict) -> float:
    """Halt if equity is too far below its high-water mark.

    Returns:
        The updated high-water mark, to be saved in state.

    Raises:
        HaltError: If the drawdown exceeds account.max_drawdown_pct.
    """
    hw = equity if high_water is None else max(high_water, equity)
    max_dd = limits["account"]["max_drawdown_pct"] / 100
    if hw > 0 and (hw - equity) / hw > max_dd:
        raise HaltError(f"drawdown {(hw - equity) / hw:.1%} > {max_dd:.0%} "
                        f"(equity {equity:.2f}, high-water {hw:.2f})")
    return hw
