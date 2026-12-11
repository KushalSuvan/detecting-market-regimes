"""The little state that survives between runs, and the trade log."""

import csv
import io
import json
from dataclasses import asdict, dataclass


@dataclass
class State:
    """What the exchange cannot tell us.

    Attributes:
        last_asof: ISO timestamp of the last bar acted on, or None.
        high_water: Highest equity seen, for the drawdown check.
        halted: If True, every run exits until a human sets it back to false.
    """

    last_asof: str | None = None
    high_water: float | None = None
    halted: bool = False


def load_state(store, name: str) -> State:
    text = store.read(name)
    return State() if text is None else State(**json.loads(text))


def save_state(state: State, store, name: str) -> None:
    store.write(name, json.dumps(asdict(state), indent=2))


TRADE_FIELDS = ["time", "asof", "symbol", "side", "amount", "ref_price", "avg_price",
                "cost", "fee", "fee_currency", "order_id", "client_order_id", "slippage_bps"]


def append_trade(store, name: str, row: dict) -> None:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=TRADE_FIELDS)
    if store.read(name) is None:
        writer.writeheader()
    writer.writerow({k: row.get(k) for k in TRADE_FIELDS})
    store.append(name, buf.getvalue())
