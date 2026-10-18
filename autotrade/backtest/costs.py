"""
Estimated trading charges for NSE index options (per fill).

Rates are approximate and change over time - check your ICICI contract note and edit
BACKTEST_CHARGES in settings.py. All percentages are of premium turnover (price x qty).
"""
from __future__ import annotations

DEFAULT_CHARGES = {
    "brokerage_per_order": 20.0,   # Rs per executed order
    "stt_sell_pct": 0.1,           # STT on the sell side of options
    "stt_buy_pct": 0.0,            # STT on the buy side (equity delivery only)
    "exchange_pct": 0.0355,        # NSE transaction charge
    "sebi_pct": 0.0001,            # SEBI fee (Rs 10 per crore)
    "stamp_buy_pct": 0.003,        # stamp duty on the buy side
    "gst_pct": 18.0,               # GST on brokerage + exchange + SEBI
}


def fill_charges(side: str, price: float, qty: int, rates: dict | None = None) -> float:
    r = {**DEFAULT_CHARGES, **(rates or {})}
    turnover = price * qty
    brokerage = r["brokerage_per_order"]
    exchange = turnover * r["exchange_pct"] / 100
    sebi = turnover * r["sebi_pct"] / 100
    stt = turnover * (r["stt_sell_pct"] if side == "sell" else r.get("stt_buy_pct", 0.0)) / 100
    stamp = turnover * r["stamp_buy_pct"] / 100 if side == "buy" else 0.0
    gst = (brokerage + exchange + sebi) * r["gst_pct"] / 100
    return round(brokerage + exchange + sebi + stt + stamp + gst, 2)


# Per-fill charge profiles for bar strategies (approximate - verify against a contract note)
COST_PROFILES = {
    "futures": {"brokerage_per_order": 20.0, "stt_sell_pct": 0.02, "stt_buy_pct": 0.0,
                "exchange_pct": 0.00173, "sebi_pct": 0.0001, "stamp_buy_pct": 0.002, "gst_pct": 18.0},
    "equity_delivery": {"brokerage_per_order": 20.0, "stt_sell_pct": 0.1, "stt_buy_pct": 0.1,
                        "exchange_pct": 0.00297, "sebi_pct": 0.0001, "stamp_buy_pct": 0.015, "gst_pct": 18.0},
    "equity_intraday": {"brokerage_per_order": 20.0, "stt_sell_pct": 0.025, "stt_buy_pct": 0.0,
                        "exchange_pct": 0.00297, "sebi_pct": 0.0001, "stamp_buy_pct": 0.003, "gst_pct": 18.0},
    "none": {"brokerage_per_order": 0.0, "stt_sell_pct": 0.0, "stt_buy_pct": 0.0, "exchange_pct": 0.0,
             "sebi_pct": 0.0, "stamp_buy_pct": 0.0, "gst_pct": 0.0},
}
