import math

import pytest

from services import risk_calculator as rc

BASE = dict(balance=10000, risk_pct=1, entry=2350, stop_loss=2340, take_profit=2370, tick_size=0.01, tick_value=1)


def test_readme_gold_example():
    r = rc.calculate({**BASE, "direction": "long"})
    assert r["risk_amount"] == 100 and r["lots"] == 0.1 and r["rr"] == 2
    assert math.isclose(r["potential_loss"], 100) and math.isclose(r["potential_gain"], 200)


def test_short_trade():
    r = rc.calculate({**BASE, "direction": "short", "entry": 2340, "stop_loss": 2350, "take_profit": 2320})
    assert r["lots"] == 0.1 and r["rr"] == 2


@pytest.mark.parametrize("patch", [
    {"direction": "long", "stop_loss": 2360},                    # SL on the wrong side
    {"direction": "short", "take_profit": 2400},                 # TP on the wrong side
    {"direction": "up"},                                         # bad direction
    {"direction": "long", "balance": "abc"},
    {"direction": "long", "balance": float("nan")},
    {"direction": "long", "entry": float("inf")},
    {"direction": "long", "risk_pct": 150},
    {"direction": "long", "tick_size": 0},
    {"direction": "long", "balance": -5},
])
def test_invalid_input_is_rejected(patch):
    with pytest.raises(ValueError):
        rc.calculate({**BASE, **patch})


def test_warnings_for_high_risk_and_zero_lots():
    r = rc.calculate({**BASE, "direction": "long", "risk_pct": 5}, max_risk_pct=2)
    assert any("above your risk limit" in w for w in r["warnings"])
    tiny = rc.calculate({**BASE, "direction": "long", "balance": 10}, max_risk_pct=2)
    assert tiny["lots"] == 0 and any("rounds down to 0" in w for w in tiny["warnings"])


def test_lots_never_round_up_past_the_risk_limit():
    r = rc.calculate({**BASE, "direction": "long", "balance": 12345, "risk_pct": 0.77})
    assert r["potential_loss"] <= r["risk_amount"] + 1e-9
