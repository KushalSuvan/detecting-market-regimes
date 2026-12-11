"""One trading cycle: data → strategy → orders → gateway → log."""

import pandas as pd

from strategies import STRATEGIES
from trader.data import LiveData
from trader.gateway import Gateway
from trader.guards import GuardError, HaltError, check_drawdown
from trader.orders import base_of, equity_of, to_order_intents
from trader.state import append_trade, load_state, save_state
from trader.storage import LocalStore


def run_cycle(settings: dict, ex, now: pd.Timestamp | None = None, store=None) -> list[dict]:
    """Run one cycle against one exchange.

    Safe to run twice for the same bar: the second run sees the same `asof`
    and does nothing. Safe after a crash: orders are always computed from the
    real balance, so whatever already happened is accounted for.

    Args:
        settings: Contents of config.toml.
        ex: A ccxt exchange (or a fake with the same methods), markets loaded.
        now: Current time; defaults to the real clock. Tests pass a fixed time.
        store: Where state and trades are kept; defaults to local files.

    Returns:
        The trade-log rows for orders sent this cycle.

    Raises:
        GuardError: If a check fails (stale data, a limit, ...).
        HaltError: If the account must stop trading; state is saved as halted.
    """
    venue = settings["market"]["venue"]
    quote = settings["market"]["quote"]
    limits = settings["limits"]
    state_path = settings["paths"]["state"]
    trades_path = settings["paths"]["trades"]
    name = settings["strategy"]["name"]
    now = now or pd.Timestamp.now(tz="UTC")
    store = store or LocalStore()

    state = load_state(store, state_path)
    if state.halted:
        print("halted: set \"halted\": false in the state file to resume")
        return []

    # 1. strategy
    strategy = STRATEGIES[name]
    target = strategy(LiveData(ex, now), **settings["strategy"].get("params", {}))
    asof = target.asof

    if state.last_asof is not None and pd.Timestamp(state.last_asof) == asof:
        print(f"already acted on {asof}; nothing to do")
        return []
    max_age = pd.Timedelta(minutes=settings["cycle"]["max_signal_age_minutes"])
    if now - asof > max_age:
        raise GuardError(f"stale signal: asof {asof} is {now - asof} old")

    # 2. account
    symbols = sorted(set(settings["market"]["symbols"]) | set(target.latest))
    prices = {s: ex.fetch_ticker(s)["last"] for s in symbols}
    balances = ex.fetch_balance()["total"]
    equity = equity_of(balances, prices, quote)

    try:
        state.high_water = check_drawdown(equity, state.high_water, limits)
    except HaltError:
        state.halted = True
        save_state(state, store, state_path)
        raise

    # 3. orders
    gateway = Gateway({venue: ex}, limits)
    rows = []
    for intent in to_order_intents(target, venue, balances, prices, quote):
        client_id = f"{name}-{int(asof.timestamp())}-{base_of(intent.symbol)}"[:36]
        order = gateway.send(intent, client_id)
        if order is None:
            continue
        row = _trade_row(order, intent.price, asof, now, client_id)
        append_trade(store, trades_path, row)
        rows.append(row)
        print(f"{row['side']} {row['amount']} {row['symbol']} @ {row['avg_price']} "
              f"(ref {row['ref_price']}, slippage {row['slippage_bps']} bps)")

    # 4. verify: holdings should now be close to the target
    _verify(ex, target, prices, equity, settings, state, store, state_path)

    state.last_asof = asof.isoformat()
    save_state(state, store, state_path)
    print(f"done: asof {asof}, equity {equity:.2f} {quote}, {len(rows)} orders")
    return rows


def _trade_row(order: dict, ref_price: float, asof, now, client_id: str) -> dict:
    filled = order.get("filled") or 0.0
    avg = order.get("average")
    if avg is None and order.get("cost") and filled:
        avg = order["cost"] / filled
    slippage = None
    if avg:
        sign = 1 if order["side"] == "buy" else -1        # positive = worse than reference
        slippage = round(sign * (avg - ref_price) / ref_price * 1e4, 2)
    fee = order.get("fee") or {}
    return {
        "time": now.isoformat(), "asof": asof.isoformat(), "symbol": order.get("symbol"),
        "side": order.get("side"), "amount": filled, "ref_price": ref_price,
        "avg_price": avg, "cost": order.get("cost"), "fee": fee.get("cost"),
        "fee_currency": fee.get("currency"), "order_id": order.get("id"),
        "client_order_id": client_id, "slippage_bps": slippage,
    }


def _verify(ex, target, prices, equity, settings, state, store, state_path) -> None:
    """Halt if any holding is far from its target after trading.

    The allowed gap is the larger of a percentage of equity and twice the
    exchange's minimum order value, since gaps below the minimum can't be
    traded away.
    """
    w = target.latest
    balances = ex.fetch_balance()["total"]
    pct = settings["cycle"]["max_tracking_error_pct"] / 100
    for symbol, price in prices.items():
        held = (balances.get(base_of(symbol)) or 0.0) * price
        want = w.get(symbol, 0.0) * equity
        min_cost = ex.market(symbol)["limits"]["cost"]["min"] or 0.0
        allowed = max(pct * equity, 2 * min_cost)
        if abs(held - want) > allowed:
            state.halted = True
            save_state(state, store, state_path)
            raise HaltError(f"{symbol}: holding {held:.2f} vs target {want:.2f} "
                            f"(allowed gap {allowed:.2f})")
