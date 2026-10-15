# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import time
import math
import json
import traceback
from dataclasses import dataclass, asdict
from datetime import datetime, date, time as dtime, timedelta

import pandas as pd
import importlib

import srv_ic_breeze as ic
importlib.reload(ic)

# -----------------------------------------------------------------------------
# CONFIG
# -----------------------------------------------------------------------------

@dataclass
class StrategyConfig:
    symbol: str = "NIFTY"                  # "NIFTY" or "CNXBAN"
    exchange: str = "NFO"
    product: str = "Options"
    qty: int = 65                          # NIFTY lot example from your setup
    entry_start: str = "09:31:00"
    entry_end: str = "10:30:00"
    range_start: str = "09:15:00"
    range_end: str = "09:30:00"
    exit_time: str = "15:10:00"
    poll_seconds: int = 10
    max_trades_per_day: int = 1

    # Range breakout logic
    breakout_buffer_points: int = 5       # enter only after small confirmation
    strike_step: int = 50                 # NIFTY 50, BankNifty 100
    short_distance_points: int = 100      # short strike away from spot
    hedge_width_points: int = 100         # wing width

    # Risk / reward
    target_pct_on_credit: float = 0.35    # book at 35% credit capture
    stop_mult_on_credit: float = 1.8      # stop if spread expands to 1.8x entry credit
    max_spread_credit_check: float = 200  # sanity check
    min_spread_credit_check: float = 5    # sanity check

    # Expiry and order behavior
    expiry: str = "13-Apr-2026"           # must be updated daily/weekly by you
    order_type: str = "limit"
    order_tag_prefix: str = "ORCS"

    # Capital protection
    max_daily_loss_rupees: float = 25000
    dry_run: bool = True                  # set False only after testing


CFG = StrategyConfig()

# -----------------------------------------------------------------------------
# STATE
# -----------------------------------------------------------------------------

STATE = {
    "trade_taken": False,
    "trade_date": None,
    "trade_side": None,           # "put" or "call"
    "entry_credit": None,
    "short_strike": None,
    "long_strike": None,
    "short_order_id": None,
    "long_order_id": None,
    "entry_time": None,
    "tag": None,
    "exit_done": False,
    "realized_pnl": 0.0,
}

# -----------------------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------------------

def now_dt():
    return datetime.now()

def today_str():
    return now_dt().strftime("%Y-%m-%d")

def parse_hms(hms: str) -> dtime:
    return datetime.strptime(hms, "%H:%M:%S").time()

def in_time_window(start_hms: str, end_hms: str, ts: datetime | None = None) -> bool:
    ts = ts or now_dt()
    t = ts.time()
    return parse_hms(start_hms) <= t <= parse_hms(end_hms)

def after_time(hms: str, ts: datetime | None = None) -> bool:
    ts = ts or now_dt()
    return ts.time() >= parse_hms(hms)

def round_to_step(x: float, step: int) -> int:
    return int(round(x / step) * step)

def floor_to_step(x: float, step: int) -> int:
    return int(math.floor(x / step) * step)

def ceil_to_step(x: float, step: int) -> int:
    return int(math.ceil(x / step) * step)

def reset_state_for_new_day():
    global STATE
    STATE = {
        "trade_taken": False,
        "trade_date": today_str(),
        "trade_side": None,
        "entry_credit": None,
        "short_strike": None,
        "long_strike": None,
        "short_order_id": None,
        "long_order_id": None,
        "entry_time": None,
        "tag": None,
        "exit_done": False,
        "realized_pnl": 0.0,
    }

def log(msg: str):
    print(f"[{now_dt().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)

def safe_float(x, default=None):
    try:
        if x is None or x == "":
            return default
        return float(x)
    except Exception:
        return default

# -----------------------------------------------------------------------------
# MARKET DATA LAYER
# -----------------------------------------------------------------------------

def get_spot_hist_df(symbol: str, day_yyyy_mm_dd: str) -> pd.DataFrame:
    """
    Pull 1-minute cash candles for the index proxy.
    You may need to adapt symbol for your feed.
    """
    sym_for_cash = "NIFTY" if symbol == "NIFTY" else "CNXBAN"
    exg = "NSE"
    param = {
        "sym": sym_for_cash,
        "exg": exg,
        "exp": "",
        "prd": "cash",
        "fdt": f"{day_yyyy_mm_dd}T07:00:00.000Z",
        "tdt": f"{day_yyyy_mm_dd}T07:00:00.000Z",
        "intv": "1minute",
        "stk": None,
        "right": "",
    }
    raw = ic.getHistQuotes(param)
    df = ic.getHistDataDF(raw)
    if df is None or len(df) == 0:
        raise RuntimeError("No spot historical data returned.")
    df = df.copy()
    df["datetime"] = pd.to_datetime(df["datetime"])
    return df

def get_opening_range(symbol: str, day_yyyy_mm_dd: str, start_hms: str, end_hms: str):
    df = get_spot_hist_df(symbol, day_yyyy_mm_dd)
    st = parse_hms(start_hms)
    en = parse_hms(end_hms)
    x = df[(df["datetime"].dt.time >= st) & (df["datetime"].dt.time <= en)].copy()
    if x.empty:
        raise RuntimeError("Opening range candles not available yet.")
    or_high = float(x["high"].max())
    or_low = float(x["low"].min())
    close_now = float(df.iloc[-1]["close"])
    return {"high": or_high, "low": or_low, "last_close": close_now, "df": x}

def get_live_spot(symbol: str) -> float:
    """
    Simplest robust fallback:
    use latest 1-minute close from hist endpoint.
    Replace with your live quote endpoint if you have one.
    """
    df = get_spot_hist_df(symbol, today_str())
    return float(df.iloc[-1]["close"])

def get_option_chain_df(symbol: str, expiry: str) -> pd.DataFrame:
    """
    Reads option chain from your loaded CSV workflow if available in memory elsewhere.
    Replace this with broker chain fetch if you have one.
    For now this function expects you to customize if needed.
    """
    raise NotImplementedError(
        "Wire your option-chain source here. "
        "You need a dataframe with columns: expdt, stk, ltp_call, ltp_put."
    )

def get_option_ltp(symbol: str, expiry: str, right: str, strike: int) -> float:
    """
    Replace with your chain fetch.
    """
    df = get_option_chain_df(symbol, expiry)
    row = df[(df["expdt"] == expiry) & (df["stk"] == strike)]
    if row.empty:
        raise RuntimeError(f"No option row for {symbol} {expiry} {strike} {right}")
    if right.lower() == "call":
        px = safe_float(row.iloc[0]["ltp_call"])
    else:
        px = safe_float(row.iloc[0]["ltp_put"])
    if px is None or px <= 0:
        raise RuntimeError(f"Invalid option LTP for {symbol} {expiry} {strike} {right}")
    return float(px)

# -----------------------------------------------------------------------------
# ORDER PLACER
# -----------------------------------------------------------------------------

class OrderPlacer:
    """
    Expects an object named `st` in your runtime with:
    st.placeICOrder(side, symbol, expiry, right, strike, qty, remark, exchange, order_type, price)
    """

    def __init__(self, st_obj):
        self.st = st_obj

    def place(self, side: str, symbol: str, expiry: str, right: str, strike: int,
              qty: int, tag: str, exchange: str, order_type: str, price: float):
        px = f"{price:.2f}"
        if CFG.dry_run:
            log(f"DRYRUN {side.upper()} {symbol} {expiry} {right.upper()} {strike} x {qty} @ {px} [{tag}]")
            return {"Success": {"order_id": f"DRYRUN-{side}-{symbol}-{strike}", "message": "dry_run", "user_remark": tag},
                    "Status": 200, "Error": None}
        out = self.st.placeICOrder(side, symbol, expiry, right, strike, qty, tag, exchange, order_type, px)
        log(f"ORDER RESP: {out}")
        return out

# -----------------------------------------------------------------------------
# STRATEGY LOGIC
# -----------------------------------------------------------------------------

def select_credit_spread(symbol: str, expiry: str, breakout_side: str, spot: float):
    """
    breakout_side:
      - 'up'   => bullish breakout => sell put credit spread
      - 'down' => bearish breakdown => sell call credit spread
    """
    step = CFG.strike_step

    if breakout_side == "up":
        short_strike = floor_to_step(spot - CFG.short_distance_points, step)
        long_strike = short_strike - CFG.hedge_width_points
        short_px = get_option_ltp(symbol, expiry, "put", short_strike)
        long_px = get_option_ltp(symbol, expiry, "put", long_strike)
        side = "put"
    else:
        short_strike = ceil_to_step(spot + CFG.short_distance_points, step)
        long_strike = short_strike + CFG.hedge_width_points
        short_px = get_option_ltp(symbol, expiry, "call", short_strike)
        long_px = get_option_ltp(symbol, expiry, "call", long_strike)
        side = "call"

    credit = short_px - long_px
    if credit < CFG.min_spread_credit_check or credit > CFG.max_spread_credit_check:
        raise RuntimeError(f"Spread credit {credit:.2f} outside sanity range.")

    return {
        "side": side,
        "short_strike": int(short_strike),
        "long_strike": int(long_strike),
        "short_px": float(short_px),
        "long_px": float(long_px),
        "entry_credit": float(credit),
    }

def current_spread_value(symbol: str, expiry: str, option_side: str, short_strike: int, long_strike: int) -> float:
    short_px = get_option_ltp(symbol, expiry, option_side, short_strike)
    long_px = get_option_ltp(symbol, expiry, option_side, long_strike)
    return float(short_px - long_px)

def entry_signal(opening_range: dict, live_spot: float):
    if live_spot > opening_range["high"] + CFG.breakout_buffer_points:
        return "up"
    if live_spot < opening_range["low"] - CFG.breakout_buffer_points:
        return "down"
    return None

def should_exit_by_target(cur_spread_value: float, entry_credit: float) -> bool:
    target_value = entry_credit * (1.0 - CFG.target_pct_on_credit)
    return cur_spread_value <= target_value

def should_exit_by_stop(cur_spread_value: float, entry_credit: float) -> bool:
    stop_value = entry_credit * CFG.stop_mult_on_credit
    return cur_spread_value >= stop_value

def mark_trade_entered(sel: dict, tag: str, short_order_id: str, long_order_id: str):
    STATE["trade_taken"] = True
    STATE["trade_date"] = today_str()
    STATE["trade_side"] = sel["side"]
    STATE["entry_credit"] = sel["entry_credit"]
    STATE["short_strike"] = sel["short_strike"]
    STATE["long_strike"] = sel["long_strike"]
    STATE["short_order_id"] = short_order_id
    STATE["long_order_id"] = long_order_id
    STATE["entry_time"] = now_dt().strftime("%Y-%m-%d %H:%M:%S")
    STATE["tag"] = tag

def enter_trade(placer: OrderPlacer, symbol: str, expiry: str, signal_side: str, spot: float):
    sel = select_credit_spread(symbol, expiry, signal_side, spot)

    tag = f"{CFG.order_tag_prefix}_{symbol}_{today_str()}_{sel['side']}_{sel['short_strike']}_{sel['long_strike']}"

    log(f"ENTRY SIGNAL {signal_side.upper()} | {sel}")

    # Buy hedge first, then sell short.
    buy_resp = placer.place(
        side="buy",
        symbol=symbol,
        expiry=expiry,
        right=sel["side"],
        strike=sel["long_strike"],
        qty=CFG.qty,
        tag=tag,
        exchange=CFG.exchange,
        order_type=CFG.order_type,
        price=sel["long_px"],
    )

    sell_resp = placer.place(
        side="sell",
        symbol=symbol,
        expiry=expiry,
        right=sel["side"],
        strike=sel["short_strike"],
        qty=CFG.qty,
        tag=tag,
        exchange=CFG.exchange,
        order_type=CFG.order_type,
        price=sel["short_px"],
    )

    short_order_id = sell_resp.get("Success", {}).get("order_id", "")
    long_order_id = buy_resp.get("Success", {}).get("order_id", "")
    mark_trade_entered(sel, tag, short_order_id, long_order_id)

    risk_rupees = CFG.hedge_width_points * CFG.qty - sel["entry_credit"] * CFG.qty
    log(f"ENTERED {sel['side'].upper()} CREDIT SPREAD | Credit={sel['entry_credit']:.2f} | Approx Max Risk={risk_rupees:.2f}")

def exit_trade(placer: OrderPlacer, reason: str):
    if not STATE["trade_taken"] or STATE["exit_done"]:
        return

    side = STATE["trade_side"]
    if side not in ("call", "put"):
        return

    symbol = CFG.symbol
    expiry = CFG.expiry
    qty = CFG.qty
    short_strike = int(STATE["short_strike"])
    long_strike = int(STATE["long_strike"])
    tag = f"{STATE['tag']}_EXIT_{reason}"

    # Close short first? No. Risk-first means buy back short first only if hedge is already present.
    # Since hedge exists, either order is okay. We’ll buy back short first, then sell long.
    cur_short_px = get_option_ltp(symbol, expiry, side, short_strike)
    cur_long_px = get_option_ltp(symbol, expiry, side, long_strike)

    log(f"EXIT {reason} | short={cur_short_px:.2f} long={cur_long_px:.2f}")

    buy_short = placer.place(
        side="buy",
        symbol=symbol,
        expiry=expiry,
        right=side,
        strike=short_strike,
        qty=qty,
        tag=tag,
        exchange=CFG.exchange,
        order_type=CFG.order_type,
        price=cur_short_px,
    )

    sell_long = placer.place(
        side="sell",
        symbol=symbol,
        expiry=expiry,
        right=side,
        strike=long_strike,
        qty=qty,
        tag=tag,
        exchange=CFG.exchange,
        order_type=CFG.order_type,
        price=cur_long_px,
    )

    STATE["exit_done"] = True
    log(f"EXITED trade because: {reason}")
    log(f"BUY_SHORT: {buy_short}")
    log(f"SELL_LONG: {sell_long}")

# -----------------------------------------------------------------------------
# MAIN LOOP
# -----------------------------------------------------------------------------

def run_opening_range_credit_spread_bot(st):
    placer = OrderPlacer(st)

    if STATE["trade_date"] != today_str():
        reset_state_for_new_day()
        log(f"State reset for {today_str()}")

    opening_range = None

    while True:
        try:
            # Day reset
            if STATE["trade_date"] != today_str():
                reset_state_for_new_day()
                opening_range = None
                log(f"New day detected. State reset.")

            ts = now_dt()

            # Build opening range once available after 09:30
            if opening_range is None and after_time(CFG.range_end):
                opening_range = get_opening_range(
                    symbol=CFG.symbol,
                    day_yyyy_mm_dd=today_str(),
                    start_hms=CFG.range_start,
                    end_hms=CFG.range_end,
                )
                log(f"Opening range ready: HIGH={opening_range['high']:.2f}, LOW={opening_range['low']:.2f}")

            # Entry logic
            if (
                opening_range is not None
                and not STATE["trade_taken"]
                and in_time_window(CFG.entry_start, CFG.entry_end)
            ):
                spot = get_live_spot(CFG.symbol)
                sig = entry_signal(opening_range, spot)
                if sig is not None:
                    enter_trade(placer, CFG.symbol, CFG.expiry, sig, spot)

            # Management logic
            if STATE["trade_taken"] and not STATE["exit_done"]:
                cur_val = current_spread_value(
                    CFG.symbol,
                    CFG.expiry,
                    STATE["trade_side"],
                    int(STATE["short_strike"]),
                    int(STATE["long_strike"]),
                )

                entry_credit = float(STATE["entry_credit"])
                log(f"MANAGE | spread_value={cur_val:.2f} | entry_credit={entry_credit:.2f}")

                if should_exit_by_target(cur_val, entry_credit):
                    exit_trade(placer, "TARGET")
                elif should_exit_by_stop(cur_val, entry_credit):
                    exit_trade(placer, "STOP")
                elif after_time(CFG.exit_time):
                    exit_trade(placer, "TIME_EXIT")

            # No trade day => stop after time window
            if not STATE["trade_taken"] and after_time(CFG.exit_time):
                log("No trade taken today. Stopping loop for the day.")
                break

            # Trade exited => stop
            if STATE["trade_taken"] and STATE["exit_done"]:
                log("Trade complete. Stopping loop for the day.")
                break

        except KeyboardInterrupt:
            log("KeyboardInterrupt received.")
            if STATE["trade_taken"] and not STATE["exit_done"]:
                try:
                    exit_trade(placer, "MANUAL_INTERRUPT")
                except Exception as ee:
                    log(f"Manual exit failed: {ee}")
            break

        except Exception as e:
            log(f"ERROR: {e}")
            traceback.print_exc()
            time.sleep(max(CFG.poll_seconds, 5))

        time.sleep(CFG.poll_seconds)


def main():
    global st
    # -----------------------------------------------------------------------------
    # USAGE
    # -----------------------------------------------------------------------------
    # 1) Ensure you have an object `st` in memory that supports:
    #    st.placeICOrder(...)
    #
    # 2) Wire get_option_chain_df() to your actual chain source.
    #
    # 3) Set CFG.dry_run = False only after paper testing.
    #
    # Example:
    #
    import srv_ic_trade as st
    st.setBreezeKey(agent_env.get("BREEZE_SESSION_TOKEN", required=True))
    run_opening_range_credit_spread_bot(st)
    #
    # -----------------------------------------------------------------------------


if __name__ == "__main__":
    main()
