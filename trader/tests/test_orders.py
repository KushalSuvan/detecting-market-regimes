import pandas as pd
import pytest

from trader.models import SpotPortfolioTarget
from trader.orders import equity_of, to_order_intents

T = pd.date_range("2025-03-01", periods=1, freq="1h", tz="UTC")
PRICES = {"BTC/USDT": 80_000.0}


def target(w):
    return SpotPortfolioTarget(pd.DataFrame({"BTC/USDT": [w]}, index=T))


def test_equity_counts_base_holdings():
    assert equity_of({"USDT": 60, "BTC": 0.0005}, PRICES, "USDT") == 100


def test_buy_to_half():
    [i] = to_order_intents(target(0.5), "binance", {"USDT": 60, "BTC": 0.0005}, PRICES, "USDT")
    assert i.side == "buy"
    assert i.amount == pytest.approx(0.000125)          # 50 wanted - 40 held = 10 USDT


def test_sell_to_flat():
    [i] = to_order_intents(target(0.0), "binance", {"USDT": 60, "BTC": 0.0005}, PRICES, "USDT")
    assert (i.side, i.amount) == ("sell", 0.0005)


def test_untargeted_holding_is_sold_and_sells_come_first():
    prices = {"BTC/USDT": 80_000.0, "ETH/USDT": 4_000.0}
    intents = to_order_intents(target(0.5), "binance",
                               {"USDT": 50, "ETH": 0.01}, prices, "USDT")   # equity 90
    assert [(i.symbol, i.side) for i in intents] == [("ETH/USDT", "sell"), ("BTC/USDT", "buy")]


def test_missing_price_raises():
    with pytest.raises(ValueError, match="no price"):
        to_order_intents(target(0.5), "binance", {"USDT": 100}, {}, "USDT")
