"""
rcdealer.py
ICICI Direct Breeze MTF Execution Dealer for profile 'ic-rax'.

Designed to be imported and called directly by `rcstock_trade_bot.py` on
PAPER_BUY / SL / T1 / T2 events, and also runnable standalone for diagnostics
or manual MTF orders.

Usage:
    python rcdealer.py --check
    python rcdealer.py --buy TCS 10 2500.0
    python rcdealer.py --sell TCS 10 2550.0
"""

import argparse
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd
import requests


def _load_env_file(filepath: str) -> Dict[str, str]:
    cfg: Dict[str, str] = {}
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("[") and line.endswith("]"):
                    continue
                k, v = line.split("=", 1)
                val = v.strip().strip('"').strip("'")
                if val != "...":
                    cfg[k.strip()] = val
    return cfg


SCRIPT_DIR = Path(__file__).resolve().parent
LOCAL_CFG = _load_env_file(str(SCRIPT_DIR / ".env"))
BASE_DIR = Path(
    LOCAL_CFG.get("BASE_DIR")
    or os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock")
).resolve()
LIBS_DIR = BASE_DIR / "libs"

if str(LIBS_DIR) not in sys.path:
    sys.path.insert(0, str(LIBS_DIR))

from srvBreeze import (  # noqa: E402
    BreezeError,
    BreezeSessionError,
    BreezeTradingDisabled,
    SrvBreeze,
)

logger = logging.getLogger("rcstock_kite_paper")


class RcIciciDealer:
    """Executes MTF-only mirror trades on ICICI Direct Breeze ('ic-rax')."""

    def __init__(
        self,
        profile: str = "ic-rax",
        ntfy_topic: str = "",
        tg_token: str = "",
        tg_chat_id: str = "",
        live_enabled: bool = True,
        slippage_pct: float = 0.001,  # 0.10% limit buffer so limit orders fill reliably
    ):
        self.profile = profile
        self.live_enabled = live_enabled
        self.slippage_pct = slippage_pct

        self.ntfy_topic = (
            ntfy_topic
            or LOCAL_CFG.get("NTFY_TOPIC_DAILY")
            or LOCAL_CFG.get("NTFY_TOPIC")
            or os.getenv("NTFY_TOPIC_DAILY", "")
        ).strip()
        self.tg_token = (tg_token or LOCAL_CFG.get("TELEGRAM_BOT_TOKEN") or "").strip()
        self.tg_chat_id = (tg_chat_id or LOCAL_CFG.get("TELEGRAM_CHAT_ID") or "").strip()

        self._sym_cache: Dict[str, str] = {}
        self.breeze: Optional[SrvBreeze] = None
        self._init_breeze()

    def _init_breeze(self) -> None:
        try:
            self.breeze = SrvBreeze(self.profile)
        except Exception as e:
            logger.error(f"[DEALER:{self.profile}] Failed initializing SrvBreeze: {e}")
            self.breeze = None

    # ------------------------------------------------------------------ alerts
    def notify(
        self,
        title: str,
        message: str,
        priority: str = "high",
        tags: str = "bank",
    ) -> None:
        logger.info(f"[DEALER ALERT] {title} | {message.replace(chr(10), ' ; ')}")
        if self.ntfy_topic:
            safe_title = (
                title.replace("₹", "Rs ")
                .encode("ascii", "ignore")
                .decode()
                .strip()
                or "rcdealer alert"
            )
            try:
                r = requests.post(
                    f"https://ntfy.sh/{self.ntfy_topic}",
                    data=message.encode("utf-8"),
                    headers={"Title": safe_title, "Priority": priority, "Tags": tags},
                    timeout=10,
                )
                if not r.ok:
                    logger.error(f"[DEALER] ntfy push HTTP {r.status_code}")
            except Exception as e:
                logger.error(f"[DEALER] ntfy push failed: {e}")

        if self.tg_token and self.tg_chat_id:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                    json={
                        "chat_id": self.tg_chat_id,
                        "text": f"*{title}*\n{message}",
                        "parse_mode": "Markdown",
                    },
                    timeout=10,
                )
            except Exception as e:
                logger.error(f"[DEALER] Telegram push failed: {e}")

    # --------------------------------------------------------- health & lookup
    def check_session(self) -> Tuple[bool, str]:
        """Verifies daily login session & allow_trading flag for ic-rax."""
        if self.breeze is None:
            self._init_breeze()
        if self.breeze is None:
            return False, f"Could not load profile '{self.profile}' from broker.config"

        try:
            cust = self.breeze.customer_details()
            client_name = (
                cust.get("idirect_user_name", "OK")
                if isinstance(cust, dict)
                else "Connected"
            )
            trading_flag = "ON" if self.breeze.allow_trading else "OFF (allow_trading=false)"
            return True, f"{self.profile} | {client_name} | allow_trading={trading_flag}"
        except BreezeSessionError as e:
            return False, f"Session missing/expired for {self.profile} (run login.bat {self.profile}): {e}"
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def resolve_icici_symbol(self, nse_symbol: str) -> str:
        """Maps NSE symbol to ICICI Direct isec_stock_code via raw b.names()."""
        sym = nse_symbol.strip().upper()
        if sym in self._sym_cache:
            return self._sym_cache[sym]

        if self.breeze is None:
            return sym

        try:
            res = self.breeze.names(exchange_code="NSE", stock_code=sym, raw=True)
            if isinstance(res, dict) and res.get("isec_stock_code"):
                ic_sym = str(res["isec_stock_code"]).strip().upper()
                self._sym_cache[sym] = ic_sym
                return ic_sym
        except Exception as e:
            logger.warning(f"[DEALER] Symbol lookup failed for {sym}, falling back to {sym}: {e}")

        self._sym_cache[sym] = sym
        return sym

    def _tick_round(self, price: float) -> str:
        """Rounds to standard NSE 0.05 tick size."""
        rounded = round(round(price / 0.05) * 0.05, 2)
        return f"{rounded:.2f}"

    def _get_live_mtf_qty(self, ic_sym: str) -> Optional[int]:
        """
        Checks open MTF positions (and demat/portfolio holdings) on ICICI Direct
        to verify whether the MTF trade actually exists before squaring off.
        Returns open MTF qty if found, 0 if confirmed absent, or None if query failed.
        """
        if self.breeze is None:
            return None
        try:
            df = self.breeze.portfolio_positions()
            if isinstance(df, pd.DataFrame) and not df.empty:
                sym_match = df["ic_sym"].astype(str).str.upper() == ic_sym.upper()
                prd_match = df["prd"].astype(str).str.lower() == "mtf" if "prd" in df.columns else True
                sub = df[sym_match & prd_match]
                if not sub.empty and "qty" in sub.columns:
                    # Net long MTF qty
                    buy_q = sub.loc[sub["act"] == "buy", "qty"].sum() if "act" in sub.columns else sub["qty"].sum()
                    sell_q = sub.loc[sub["act"] == "sell", "qty"].sum() if "act" in sub.columns else 0
                    net_q = int(buy_q - sell_q)
                    if net_q > 0:
                        return net_q

            # MTF positional trades carried overnight often sit in portfolio_holdings / demat
            hdf = self.breeze.portfolio_holdings(exchange_code="NSE")
            if isinstance(hdf, pd.DataFrame) and not hdf.empty and "ic_sym" in hdf.columns:
                hsub = hdf[hdf["ic_sym"].astype(str).str.upper() == ic_sym.upper()]
                if not hsub.empty and "qty" in hsub.columns:
                    hq = int(hsub["qty"].sum())
                    if hq > 0:
                        return hq

            return 0
        except Exception as e:
            logger.warning(f"[DEALER] Could not inspect live MTF holdings for {ic_sym}: {e}")
            return None

    # ------------------------------------------------------------ MTF BUY
    def execute_buy(
        self,
        symbol: str,
        qty: int,
        ref_price: float,
        remark: str = "rcstockmtfbuy",
    ) -> Dict[str, Any]:
        """
        Places an MTF-ONLY limit buy order in ic-rax.
        If MTF is disallowed/rejected by ICICI Direct, sends an alert and does NOT place a cash order.
        """
        if not self.live_enabled:
            logger.info(f"[DEALER] Live trading disabled in bot; skipping MTF BUY {symbol} x {qty}")
            return {"ok": False, "reason": "dealer_disabled"}

        if self.breeze is None:
            self._init_breeze()
        if self.breeze is None:
            self.notify(
                title=f"ICICI MTF BUY FAILED: {symbol}",
                message=f"SrvBreeze session unavailable for {self.profile}. Qty={qty} @ Rs {ref_price:.2f}",
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "no_session"}

        ic_sym = self.resolve_icici_symbol(symbol)
        limit_price = self._tick_round(ref_price * (1.0 + self.slippage_pct))
        today_str = datetime.now().strftime("%Y-%m-%d")
        clean_remark = "".join(ch for ch in remark if ch.isalnum())[:20] or "rcmtfbuy"

        try:
            resp = self.breeze.place_order(
                stock_code=ic_sym,
                exchange_code="NSE",
                product="mtf",  # Strictly MTF only
                action="buy",
                order_type="limit",
                stoploss="0",
                quantity=str(qty),
                price=limit_price,
                validity="day",
                validity_date=today_str,
                disclosed_quantity="0",
                expiry_date="",
                right="",
                strike_price="",
                user_remark=clean_remark,
            )
            oid = resp.get("oid") if isinstance(resp, dict) else str(resp)
            self.notify(
                title=f"ICICI MTF BUY SENT ({self.profile}): {ic_sym}",
                message=(
                    f"Qty: {qty} | Limit: Rs {limit_price} (Trigger Rs {ref_price:.2f})\n"
                    f"Product: MTF | Order ID: {oid}"
                ),
                priority="high",
                tags="white_check_mark",
            )
            return {"ok": True, "order_id": oid, "ic_sym": ic_sym, "price": limit_price, "raw": resp}

        except BreezeTradingDisabled as e:
            self.notify(
                title=f"ICICI MTF BLOCKED ({self.profile}): {ic_sym}",
                message=f"allow_trading=false in broker.config. Missed MTF BUY {qty} @ Rs {limit_price}.\n{e}",
                priority="urgent",
                tags="warning",
            )
            return {"ok": False, "reason": "trading_disabled", "error": str(e)}

        except BreezeSessionError as e:
            self.notify(
                title=f"ICICI LOGIN EXPIRED ({self.profile}): {ic_sym}",
                message=f"Daily login required (login.bat {self.profile}). Missed MTF BUY {qty} @ Rs {limit_price}.\n{e}",
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "session_expired", "error": str(e)}

        except BreezeError as e:
            err_msg = str(e)
            is_not_mtf = any(
                k in err_msg.lower()
                for k in ("mtf", "margin", "not allowed", "not eligible", "segment", "restricted")
            )
            title = (
                f"NOT IN MTF / REJECTED ({self.profile}): {ic_sym}"
                if is_not_mtf
                else f"ICICI MTF BUY ERROR ({self.profile}): {ic_sym}"
            )
            self.notify(
                title=title,
                message=(
                    f"MTF-only rule: No order placed.\n"
                    f"Attempted: BUY {qty} {ic_sym} @ Rs {limit_price}\n"
                    f"Broker Msg: {err_msg}"
                ),
                priority="urgent",
                tags="warning",
            )
            return {"ok": False, "reason": "breeze_error", "error": err_msg}

        except Exception as e:
            self.notify(
                title=f"ICICI MTF BUY EXCEPTION ({self.profile}): {ic_sym}",
                message=f"BUY {qty} @ Rs {limit_price} failed: {type(e).__name__}: {e}",
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "exception", "error": str(e)}

    # ----------------------------------------------------------- MTF SELL
    def execute_sell(
        self,
        symbol: str,
        qty: int,
        ref_price: float,
        reason: str = "EXIT",
        remark: str = "rcstockmtfsell",
    ) -> Dict[str, Any]:
        """
        Squares off / exits an MTF position in ic-rax.
        If the MTF trade does not exist in ICICI Direct or sell fails, sends an urgent alert.
        """
        if not self.live_enabled:
            logger.info(f"[DEALER] Live trading disabled in bot; skipping MTF SELL {symbol} x {qty}")
            return {"ok": False, "reason": "dealer_disabled"}

        if self.breeze is None:
            self._init_breeze()
        if self.breeze is None:
            self.notify(
                title=f"ICICI MTF EXIT FAILED: {symbol}",
                message=f"SrvBreeze session unavailable for {self.profile}. Need SELL {qty} @ Rs {ref_price:.2f} ({reason})",
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "no_session"}

        ic_sym = self.resolve_icici_symbol(symbol)
        limit_price = self._tick_round(ref_price * (1.0 - self.slippage_pct))
        today_str = datetime.now().strftime("%Y-%m-%d")
        clean_remark = "".join(ch for ch in remark if ch.isalnum())[:20] or "rcmtfsell"

        # Pre-flight check: verify MTF position actually exists in ic-rax
        live_qty = self._get_live_mtf_qty(ic_sym)
        if live_qty == 0:
            self.notify(
                title=f"ICICI MTF POSITION MISSING ({self.profile}): {ic_sym}",
                message=(
                    f"Bot triggered {reason} SELL {qty} @ Rs {ref_price:.2f}, "
                    f"but 0 open MTF shares were found in {self.profile}!\n"
                    f"(Original MTF entry may have been rejected or already closed manually.)"
                ),
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "position_not_found"}

        sell_qty = qty
        if live_qty is not None and live_qty < qty:
            logger.warning(
                f"[DEALER] {ic_sym}: Bot wants to sell {qty}, ICICI holds {live_qty}. Adjusting sell_qty={live_qty}."
            )
            sell_qty = live_qty

        try:
            resp = self.breeze.place_order(
                stock_code=ic_sym,
                exchange_code="NSE",
                product="mtf",
                action="sell",
                order_type="limit",
                stoploss="0",
                quantity=str(sell_qty),
                price=limit_price,
                validity="day",
                validity_date=today_str,
                disclosed_quantity="0",
                expiry_date="",
                right="",
                strike_price="",
                user_remark=clean_remark,
            )
            oid = resp.get("oid") if isinstance(resp, dict) else str(resp)
            self.notify(
                title=f"ICICI MTF SELL SENT ({self.profile}): {ic_sym}",
                message=(
                    f"Reason: {reason}\n"
                    f"Qty: {sell_qty} | Limit: Rs {limit_price} (Trigger Rs {ref_price:.2f})\n"
                    f"Product: MTF | Order ID: {oid}"
                ),
                priority="urgent" if "SL" in reason.upper() else "high",
                tags="moneybag",
            )
            return {"ok": True, "order_id": oid, "ic_sym": ic_sym, "qty": sell_qty, "price": limit_price, "raw": resp}

        except BreezeError as e:
            self.notify(
                title=f"ICICI MTF SQUAREOFF FAILED ({self.profile}): {ic_sym}",
                message=(
                    f"Reason: {reason} | Attempted SELL {sell_qty} @ Rs {limit_price}\n"
                    f"Broker Msg: {e}\n"
                    f"Check ICICI Direct manually immediately!"
                ),
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "breeze_error", "error": str(e)}

        except Exception as e:
            self.notify(
                title=f"ICICI MTF SQUAREOFF EXCEPTION ({self.profile}): {ic_sym}",
                message=f"Reason: {reason} | SELL {sell_qty} @ Rs {limit_price} failed: {type(e).__name__}: {e}",
                priority="urgent",
                tags="rotating_light",
            )
            return {"ok": False, "reason": "exception", "error": str(e)}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="ICICI Direct ic-rax MTF Dealer")
    parser.add_argument("--profile", default="ic-rax", help="Breeze profile key in broker.config")
    parser.add_argument("--check", action="store_true", help="Verify Breeze session & trading flag")
    parser.add_argument("--buy", nargs=3, metavar=("SYMBOL", "QTY", "PRICE"), help="Test MTF limit buy")
    parser.add_argument("--sell", nargs=3, metavar=("SYMBOL", "QTY", "PRICE"), help="Test MTF limit sell")
    args = parser.parse_args()

    dealer = RcIciciDealer(profile=args.profile)

    if args.check:
        ok, detail = dealer.check_session()
        print(f"[{'PASS' if ok else 'FAIL'}] ICICI Dealer ({args.profile}): {detail}")
        sys.exit(0 if ok else 1)

    if args.buy:
        sym, q, p = args.buy
        print(dealer.execute_buy(sym, int(q), float(p), remark="clitestbuy"))

    if args.sell:
        sym, q, p = args.sell
        print(dealer.execute_sell(sym, int(q), float(p), reason="CLI_TEST", remark="clitestsell"))