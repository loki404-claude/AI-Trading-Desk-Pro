"""Risk calculator. Uses contract specs supplied by the user (tick size/value) - results are ESTIMATES."""
import math


def _num(d, k, required=True, positive=True):
    v = d.get(k)
    if v in (None, ""):
        if required:
            raise ValueError(f"'{k}' is required.")
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"'{k}' must be a number.")
    if not math.isfinite(v) or (positive and v <= 0):
        raise ValueError(f"'{k}' must be a positive number.")
    return v


def calculate(d, max_risk_pct=2.0):
    bal, risk, entry, sl = _num(d, "balance"), _num(d, "risk_pct"), _num(d, "entry"), _num(d, "stop_loss")
    tp, tick, tval = _num(d, "take_profit", False), _num(d, "tick_size"), _num(d, "tick_value")
    step = _num(d, "lot_step", False) or 0.01
    direction = d.get("direction")
    if direction not in ("long", "short"):
        raise ValueError("Direction must be long or short.")
    if risk > 100:
        raise ValueError("Risk % cannot exceed 100.")
    if (direction == "long" and sl >= entry) or (direction == "short" and sl <= entry):
        raise ValueError("Stop loss must be below entry for long trades and above entry for short trades.")
    if tp is not None and ((direction == "long" and tp <= entry) or (direction == "short" and tp >= entry)):
        raise ValueError("Target must be above entry for long trades and below entry for short trades.")
    warnings = ["Estimate only: depends on the contract size, tick value and exchange rate you entered."]
    risk_amt = bal * risk / 100
    sl_dist = abs(entry - sl)
    loss_per_lot = sl_dist / tick * tval
    raw_lots = risk_amt / loss_per_lot
    lots = math.floor(raw_lots / step + 1e-9) * step
    lots = round(lots, 8)
    if lots <= 0:
        warnings.append(f"Position size rounds down to 0 (minimum lot step {step}). Even the smallest size risks more than your limit.")
    actual_loss = lots * loss_per_lot
    if risk > max_risk_pct:
        warnings.append(f"Risk of {risk:g}% is above your risk limit of {max_risk_pct:g}% (change it in Settings).")
    out = {"risk_amount": risk_amt, "sl_distance": sl_dist, "sl_ticks": sl_dist / tick, "loss_per_lot": loss_per_lot,
           "lots_exact": raw_lots, "lots": lots, "potential_loss": actual_loss, "actual_risk_pct": actual_loss / bal * 100,
           "tp_distance": None, "rr": None, "potential_gain": None}
    if tp is not None:
        out["tp_distance"] = abs(tp - entry)
        out["rr"] = out["tp_distance"] / sl_dist
        out["potential_gain"] = lots * out["tp_distance"] / tick * tval
        if out["rr"] < 1:
            warnings.append("Risk/reward is below 1:1.")
    out["warnings"] = warnings
    return out
