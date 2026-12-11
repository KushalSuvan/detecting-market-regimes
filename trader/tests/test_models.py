import numpy as np
import pandas as pd
import pytest

from trader.models import SpotPortfolioTarget

T = pd.date_range("2025-03-01", periods=2, freq="1h", tz="UTC")


def target(**cols):
    return SpotPortfolioTarget(pd.DataFrame(cols, index=T))


def test_read_access():
    t = target(**{"BTC/USDT": [0.6, 0.0], "ETH/USDT": [0.3, 0.5]})
    assert t.asof == T[-1]
    assert t.latest == {"BTC/USDT": 0.0, "ETH/USDT": 0.5}
    assert t[T[0]] == {"BTC/USDT": 0.6, "ETH/USDT": 0.3}
    assert t[T[0], "BTC/USDT"] == 0.6
    assert t.symbols == ("BTC/USDT", "ETH/USDT")
    assert len(t) == 2


def test_float_rounding_tolerated():
    target(**{"A/USDT": [0.1, 0.1], "B/USDT": [0.2, 0.2], "C/USDT": [0.7, 0.7]})   # sums to 1.0000000000000002


@pytest.mark.parametrize("cols, msg", [
    ({"BTC/USDT": [0.6, np.nan]}, "NaN"),
    ({"BTC/USDT": [0.6, -0.1]}, "negative"),
    ({"BTC/USDT": [0.6, 0.7], "ETH/USDT": [0.3, 0.4]}, "sum > 1"),
])
def test_invalid_weights(cols, msg):
    with pytest.raises(ValueError, match=msg):
        target(**cols)


def test_invalid_index():
    with pytest.raises(ValueError, match="timezone"):
        SpotPortfolioTarget(pd.DataFrame({"BTC/USDT": [0.5]}, index=[pd.Timestamp("2025-03-01")]))
    with pytest.raises(ValueError, match="increasing"):
        SpotPortfolioTarget(pd.DataFrame({"BTC/USDT": [0.5, 0.5]}, index=T[::-1]))


def test_later_changes_to_the_frame_have_no_effect():
    df = pd.DataFrame({"BTC/USDT": [0.5, 0.5]}, index=T)
    t = SpotPortfolioTarget(df)
    df.iloc[-1, 0] = 5.0
    assert t.latest["BTC/USDT"] == 0.5


@pytest.mark.parametrize("mutate", [
    lambda t: setattr(t, "_rows", ()),
    lambda t: setattr(t, "anything", 1),
    lambda t: delattr(t, "_rows"),
    lambda t: t.latest.__setitem__("BTC/USDT", 5.0),
    lambda t: t.__setitem__(T[-1], {}),
])
def test_immutable(mutate):
    t = target(**{"BTC/USDT": [0.5, 0.5]})
    with pytest.raises((AttributeError, TypeError)):
        mutate(t)
    assert t.latest["BTC/USDT"] == 0.5
