"""End-to-end: run_cycle against the fake exchange."""

import json

import pandas as pd
import pytest

from tests.fakes import FakeExchange
from trader.cycle import run_cycle
from trader.guards import GuardError, HaltError

START = "2025-03-01 00:00"
UP = [100.0 + i for i in range(102)] + [80_000.0]       # rising, so fast MA > slow MA → long
DOWN = [300.0 - i for i in range(102)] + [80_000.0]     # falling → flat
# The last value is the forming bar; it is dropped from the signal but used as the ticker price.


def settings(tmp_path, max_order=200, max_position=200):
    return {
        "strategy": {"name": "mac", "params": {"symbol": "BTC/USDT", "timeframe": "1h",
                                               "slow": 100, "fast": 10, "weight": 0.99}},
        "market": {"venue": "binance", "quote": "USDT", "symbols": ["BTC/USDT"]},
        "cycle": {"max_signal_age_minutes": 130, "max_tracking_error_pct": 2},
        "paths": {"state": str(tmp_path / "state.json"), "trades": str(tmp_path / "trades.csv")},
        "limits": {"default": {"max_order_usdt": max_order, "max_position_usdt": max_position},
                   "account": {"max_drawdown_pct": 10}},
    }


def now_for(closes):
    """Ten seconds into the forming bar."""
    return pd.Timestamp(START, tz="UTC") + pd.Timedelta(hours=len(closes) - 1, seconds=10)


def test_buys_when_long(tmp_path):
    ex = FakeExchange(UP, START, {"USDT": 100.0})
    rows = run_cycle(settings(tmp_path), ex, now_for(UP))
    assert [r["side"] for r in rows] == ["buy"]
    assert ex.balances["BTC"] * 80_000 == pytest.approx(99, abs=1)
    assert (tmp_path / "trades.csv").exists()


def test_same_bar_twice_does_nothing(tmp_path):
    ex = FakeExchange(UP, START, {"USDT": 100.0})
    run_cycle(settings(tmp_path), ex, now_for(UP))
    assert run_cycle(settings(tmp_path), ex, now_for(UP)) == []
    assert len(ex.orders) == 1


def test_sells_when_flat(tmp_path):
    ex = FakeExchange(DOWN, START, {"USDT": 20.0, "BTC": 0.001})     # holding 80 USDT of BTC
    rows = run_cycle(settings(tmp_path), ex, now_for(DOWN))
    assert [r["side"] for r in rows] == ["sell"]
    assert ex.balances["BTC"] == 0


def test_already_at_target_sends_nothing(tmp_path):
    ex = FakeExchange(DOWN, START, {"USDT": 100.0})
    assert run_cycle(settings(tmp_path), ex, now_for(DOWN)) == []


def test_stale_signal_blocked(tmp_path):
    ex = FakeExchange(UP, START, {"USDT": 100.0})
    late = now_for(UP) + pd.Timedelta(hours=3)
    with pytest.raises(GuardError, match="stale"):
        run_cycle(settings(tmp_path), ex, late)
    assert ex.orders == []


def test_order_limit_blocks(tmp_path):
    ex = FakeExchange(UP, START, {"USDT": 100.0})                     # would buy ~99 USDT
    with pytest.raises(GuardError, match="max_order"):
        run_cycle(settings(tmp_path, max_order=50), ex, now_for(UP))
    assert ex.orders == []


def test_drawdown_halts_and_stays_halted(tmp_path):
    s = settings(tmp_path)
    (tmp_path / "state.json").write_text(json.dumps(
        {"last_asof": None, "high_water": 200.0, "halted": False}))
    ex = FakeExchange(UP, START, {"USDT": 100.0})                     # 50% below high-water
    with pytest.raises(HaltError):
        run_cycle(s, ex, now_for(UP))
    assert json.loads((tmp_path / "state.json").read_text())["halted"] is True
    assert run_cycle(s, ex, now_for(UP)) == []                        # halted: does nothing
    assert ex.orders == []
