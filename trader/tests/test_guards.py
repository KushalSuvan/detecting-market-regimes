import pytest

from trader.guards import GuardError, HaltError, check_drawdown, limit, pre_trade
from trader.models import OrderIntent

LIMITS = {
    "default": {"max_order_usdt": 50, "max_position_usdt": 100},
    "symbols": {"ETH/USDT": {"max_position_usdt": 20}},
    "account": {"max_drawdown_pct": 10},
}
MARKET = {"limits": {"amount": {"min": 0.00001}, "cost": {"min": 5.0}}}
PRICE = 80_000.0


def buy(amount):
    return OrderIntent("binance", "BTC/USDT", "buy", amount, PRICE)


def sell(amount):
    return OrderIntent("binance", "BTC/USDT", "sell", amount, PRICE)


def test_normal_buy_passes():
    assert pre_trade(buy(0.0005), MARKET, 0.0, 0.0, LIMITS) is True        # 40 USDT


def test_dust_is_skipped_not_error():
    assert pre_trade(buy(0.00005), MARKET, 0.0, 0.0, LIMITS) is False      # 4 USDT < 5 min


def test_max_order():
    with pytest.raises(GuardError, match="max_order"):
        pre_trade(buy(0.001), MARKET, 0.0, 0.0, LIMITS)                    # 80 > 50


def test_max_position():
    with pytest.raises(GuardError, match="max_position"):
        pre_trade(buy(0.0005), MARKET, 0.001, 0.001, LIMITS)               # 120 > 100


def test_symbol_override():
    assert limit(LIMITS, "max_position_usdt", "ETH/USDT") == 20
    assert limit(LIMITS, "max_position_usdt", "BTC/USDT") == 100


def test_no_oversell():
    with pytest.raises(GuardError, match="free"):
        pre_trade(sell(0.0005), MARKET, 0.0005, 0.0002, LIMITS)


def test_drawdown():
    assert check_drawdown(110, 100, LIMITS) == 110
    assert check_drawdown(95, 100, LIMITS) == 100
    with pytest.raises(HaltError):
        check_drawdown(85, 100, LIMITS)
