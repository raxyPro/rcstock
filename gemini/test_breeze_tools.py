"""
test_breeze_tools.py
End-to-end diagnostic & order-placement test for `BreezeAiToolset`.
Reads expiry dates and format from `ai_breeze_bot.ini`, verifies option chains,
places a test Bull Call Spread (BUY ATM Call + SELL OTM Call), arms SL/Target rules,
and squares off the test legs cleanly.

Usage:
    python test_breeze_tools.py              # Safe PAPER mode test on BSE (default)
    python test_breeze_tools.py NIFTY        # Safe PAPER mode test on NIFTY
    python test_breeze_tools.py BSE --live   # LIVE mode order test (places real orders!)
"""

import json
import sys
from pathlib import Path

from ai_breeze_autonomous_strategy_bot import load_ini
from ai_breeze_tools import BreezeAiToolset

SCRIPT_DIR = Path(__file__).resolve().parent
INI_PATH = SCRIPT_DIR / "ai_breeze_bot.ini"
TEST_STATE_PATH = SCRIPT_DIR / "test_tools_state.json"


def pp(title: str, payload: object) -> None:
    print(f"\n=== {title} ===")
    print(json.dumps(payload, indent=2, default=str))


def main() -> None:
    args = [a.strip() for a in sys.argv[1:]]
    is_live = "--live" in args
    symbols = [a.upper() for a in args if not a.startswith("--")]
    symbol = symbols[0] if symbols else "BSE"

    cfg = load_ini(INI_PATH)
    cfg["mode"] = "LIVE" if is_live else "PAPER"

    if TEST_STATE_PATH.exists():
        TEST_STATE_PATH.unlink()

    toolset = BreezeAiToolset(
        cfg=cfg,
        log_fn=lambda msg: print(f"[LOG] {msg}"),
        notify_fn=lambda t, m, p="default": print(f"[NOTIFY:{p}] {t} -> {m}"),
        state_file=TEST_STATE_PATH,
    )

    exp = cfg.get("nifty_next_expiry", "") if symbol == "NIFTY" else cfg.get("stock_next_expiry", "")
    print(f"Running Breeze Tool & Order Test | Mode: {cfg['mode']} | Symbol: {symbol} | Expiry: {exp}")

    # 1. Fetch Option Chain
    oc = toolset.get_option_chain(stock_code=symbol, expiry_date=exp, right="call", strikes_around_atm=4)
    pp(f"1. Option Chain ({symbol} | {exp} | CALL)", oc)

    if not oc.get("ok") or not oc.get("strikes"):
        print("\n[ABORT] Option chain lookup failed; skipping order placement test.")
        if TEST_STATE_PATH.exists():
            TEST_STATE_PATH.unlink()
        return

    spot_ltp = float(oc.get("spot_ltp") or 0.0)
    strikes = oc["strikes"]

    # Pick ATM/nearest strike for BUY leg and 1 strike higher for SELL leg
    atm_idx = min(range(len(strikes)), key=lambda i: abs(float(strikes[i]["stk"]) - spot_ltp))
    buy_row = strikes[atm_idx]
    sell_row = strikes[min(atm_idx + 1, len(strikes) - 1)]

    buy_strike = float(buy_row["stk"])
    sell_strike = float(sell_row["stk"])
    lot_size = int(float(buy_row.get("lot_size") or 0))
    tag = f"test_{symbol.lower()}_bcs"

    # 2. Place BUY Call Leg (ATM)
    buy_res = toolset.place_option_order(
        stock_code=symbol,
        expiry_date=exp,
        strike_price=buy_strike,
        right="call",
        action="buy",
        lots=1,
        lot_size=lot_size,
        strategy_tag=tag,
    )
    pp(f"2. Place BUY Call Leg ({buy_strike} CE)", buy_res)

    # 3. Place SELL Call Leg (OTM)
    if sell_strike != buy_strike and buy_res.get("ok"):
        sell_res = toolset.place_option_order(
            stock_code=symbol,
            expiry_date=exp,
            strike_price=sell_strike,
            right="call",
            action="sell",
            lots=1,
            lot_size=lot_size,
            strategy_tag=tag,
        )
        pp(f"3. Place SELL Call Leg ({sell_strike} CE)", sell_res)

    # 4. Arm SL (30% of net premium) & Spot Target (+4% above spot)
    target_spot = round(spot_ltp * 1.04, 2) if spot_ltp > 0 else None
    rule_res = toolset.arm_strategy_exit_rules(
        strategy_tag=tag,
        underlying_symbol=symbol,
        target_spot_above=target_spot,
        stop_loss_premium_pct=30.0,
    )
    pp("4. Arm SL & Target Rules", rule_res)

    # 5. Check Tracked Legs & Broker Positions
    pos_res = toolset.get_positions_and_funds()
    pp("5. Positions & Armed Rules Snapshot", {
        "mode": pos_res.get("mode"),
        "allow_trading": pos_res.get("allow_trading"),
        "tracked_strategy_legs": pos_res.get("tracked_strategy_legs"),
        "armed_exit_rules": pos_res.get("armed_exit_rules"),
    })

    # 6. Square Off Test Legs Cleanly
    exit_res = toolset.square_off_all_strategy_legs(strategy_tag=tag, reason="TEST_CLEANUP")
    pp("6. Square-Off Cleanup", exit_res)

    if TEST_STATE_PATH.exists():
        TEST_STATE_PATH.unlink()


if __name__ == "__main__":
    main()