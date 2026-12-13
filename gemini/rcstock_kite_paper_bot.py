"""
rcstock_kite_paper_bot.py
Zerodha Kite Connect Paper-Trading & Mobile Push Alert Bot.

Features:
1. Startup DIAGNOSTICS: verifies environment, network, Kite login, market-data (quote) access,
   plan-file structure, file permissions and ntfy/Telegram push before trading starts.
2. Batches all NSE instruments into ONE single `kite.quote()` call per cycle (1 req/sec limit safe).
3. Simulates paper trades (cash, realized/unrealized P&L, T1 partial exit, breakeven SL, trailing SL,
   sector cap enforcement, and stale-trade EOD reminders).
4. Sends mobile push notifications via ntfy.sh (and optional Telegram).

Usage:
    python rcstock_kite_paper_bot.py            # diagnostics, then run the bot
    python rcstock_kite_paper_bot.py --check    # diagnostics only, then exit (use this on a new machine)
    python rcstock_kite_paper_bot.py --skip-check   # skip diagnostics

Prerequisites:
    pip install kiteconnect python-dotenv requests tzdata

Environment Variables (.env):
    KITE_API_KEY=your_kite_api_key
    KITE_ACCESS_TOKEN=your_daily_access_token
    NTFY_TOPIC=rcstock_ram_alerts_9921
    TELEGRAM_BOT_TOKEN=optional_telegram_token
    TELEGRAM_CHAT_ID=optional_chat_id
"""

import json
import logging
import math
import os
import platform
import shutil
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Tuple, Optional

import requests
from dotenv import find_dotenv, load_dotenv
from kiteconnect import KiteConnect

ENV_PATH = find_dotenv(usecwd=True)
load_dotenv(ENV_PATH, override=True)

PLAN_FILE = "rcstock_trade_plan.json"
LEDGER_FILE = "rcstock_paper_ledger.json"
LOG_FILE = "rcstock_kite_paper.log"

# IST clock that does not depend on the machine's timezone (works on any server)
try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:  # tzdata missing on Windows
    IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist() -> datetime:
    return datetime.now(IST)


# UTF-8 console on Windows
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("rcstock_kite_paper")


def _mask_secret(val: str, visible: int = 4) -> str:
    if not val:
        return "<EMPTY>"
    if len(val) <= visible * 2:
        return "*" * len(val)
    return f"{val[:visible]}...{val[-visible:]} (len={len(val)})"


# Keys the bot needs in rcstock_trade_plan.json
REQUIRED_CAPITAL = ["total_capital_inr", "max_concurrent_slots", "max_risk_per_trade_inr"]
REQUIRED_BOT = ["market_open", "market_close"]
REQUIRED_TRADE_TOP = ["symbol", "exchange", "status", "entry_zone", "exit_rules", "position_sizing", "execution_state"]
REQUIRED_EXIT = ["initial_sl", "target_1", "target_2", "target_1_exit_pct", "trailing_sl_pct", "move_sl_to_breakeven_after_t1"]
REQUIRED_EXEC = ["filled_qty", "avg_buy_price", "current_sl", "highest_ltp", "t1_booked", "order_ids"]


class KitePaperBot:
    def __init__(self, plan_path: str = PLAN_FILE, ledger_path: str = LEDGER_FILE):
        self.plan_path = plan_path
        self.ledger_path = ledger_path
        self.plan = self._load_json(self.plan_path)
        self.ledger = self._init_ledger()

        self.ntfy_topic = os.getenv("NTFY_TOPIC", "").strip()
        self.tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        self.tg_chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        self.eod_summary_sent_date = ""

        self.api_key = os.getenv("KITE_API_KEY", "").strip()
        self.access_token = os.getenv("KITE_ACCESS_TOKEN", "").strip()
        self.kite = self._init_kite()

    # ------------------------------------------------------------------ files
    def _load_json(self, path: str) -> Dict[str, Any]:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_json_atomic(self, path: str, data: Dict[str, Any]) -> None:
        if os.path.exists(path):
            shutil.copy2(path, f"{path}.bak")
        tmp_path = f"{path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp_path, path)

    def _init_ledger(self) -> Dict[str, Any]:
        if os.path.exists(self.ledger_path):
            return self._load_json(self.ledger_path)

        initial_cap = float(self.plan["capital_config"]["total_capital_inr"])
        ledger = {
            "starting_capital": initial_cap,
            "available_cash": initial_cap,
            "realized_pnl": 0.0,
            "closed_trades": [],
            "daily_logs": [],
        }
        self._save_json_atomic(self.ledger_path, ledger)
        return ledger

    # ------------------------------------------------------------------- kite
    def _init_kite(self) -> KiteConnect:
        """Builds the client only. Validation happens in run_startup_diagnostics()."""
        kite = KiteConnect(api_key=self.api_key or "missing")
        if self.access_token:
            kite.set_access_token(self.access_token)
        return kite

    # ----------------------------------------------------------- diagnostics
    def run_startup_diagnostics(self) -> bool:
        """
        Runs every connectivity/config check and prints a PASS/FAIL report.
        Returns True if all CRITICAL checks passed (bot can safely run).
        """
        results: List[Tuple[str, str, str, bool]] = []  # (status, name, detail, critical)

        def report(ok: bool, name: str, detail: str = "", critical: bool = True, warn: bool = False) -> bool:
            status = "PASS" if ok else ("WARN" if (warn or not critical) else "FAIL")
            results.append((status, name, detail, critical))
            print(f" [{status}] {name:<26} {detail}")
            return ok

        print("\n" + "=" * 78)
        print(" STARTUP DIAGNOSTICS  (Kite connectivity & environment check)")
        print("=" * 78)

        # 1. Environment
        local_now = datetime.now()
        ist_now = now_ist()
        drift_min = abs((local_now - ist_now.replace(tzinfo=None)).total_seconds()) / 60
        report(True, "Machine", f"{platform.node()} | {platform.system()} {platform.release()} | Python {platform.python_version()}")
        report(True, "Working dir", os.getcwd())
        report(bool(ENV_PATH), ".env file", ENV_PATH or "NOT FOUND (run the bot from the folder containing .env)")
        report(True, "Clock (IST)", f"{ist_now.strftime('%Y-%m-%d %H:%M:%S %Z')} | machine local time differs by {drift_min:.0f} min"
               + (" (OK, bot uses IST)" if drift_min >= 1 else ""), critical=False)
        try:
            import kiteconnect
            report(True, "kiteconnect version", getattr(kiteconnect, "__version__", "unknown"), critical=False)
        except Exception:
            pass

        # 2. Credentials present
        report(bool(self.api_key), "KITE_API_KEY", _mask_secret(self.api_key))
        report(bool(self.access_token), "KITE_ACCESS_TOKEN", _mask_secret(self.access_token))
        creds_ok = bool(self.api_key and self.access_token)

        # 3. Plan file structure
        plan_ok, plan_msg = self._validate_plan()
        report(plan_ok, "Plan file structure", plan_msg)

        # 4. File permissions (log, plan, ledger folder)
        try:
            probe = f".write_test_{os.getpid()}.tmp"
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            report(True, "Folder writable", os.getcwd())
        except Exception as e:
            report(False, "Folder writable", f"{e}")

        # 5. Network reachability (DNS + HTTPS to Kite)
        net_ok = False
        try:
            socket.gethostbyname("api.kite.trade")
            r = requests.get("https://api.kite.trade", timeout=8)
            net_ok = True
            report(True, "Network -> api.kite.trade", f"reachable (HTTP {r.status_code})")
        except Exception as e:
            report(False, "Network -> api.kite.trade", f"{type(e).__name__}: {e}  (check internet/firewall/proxy)")

        # 6. Kite login / token validity
        profile_ok = False
        if creds_ok and net_ok:
            try:
                t0 = time.time()
                profile = self.kite.profile()
                ms = (time.time() - t0) * 1000
                profile_ok = True
                report(True, "Kite login (profile)", f"{profile.get('user_name', '?')} ({profile.get('user_id', '?')}) | {ms:.0f} ms")
            except Exception as e:
                hint = ""
                if "Incorrect" in str(e) or "token" in str(e).lower():
                    hint = "  -> generate a fresh access_token with the SAME api_key (tokens expire ~6 AM IST)"
                report(False, "Kite login (profile)", f"{type(e).__name__}: {e}{hint}")
        else:
            report(False, "Kite login (profile)", "skipped (credentials or network failed)")

        # 7. Market data access: quote() for every symbol in the plan
        if profile_ok and plan_ok:
            instruments = sorted({f"{t['exchange']}:{t['symbol']}" for t in self.plan["trades"]})
            try:
                t0 = time.time()
                quotes = self.kite.quote(instruments)
                ms = (time.time() - t0) * 1000
                missing = [i for i in instruments if i not in quotes]
                report(not missing, "Market data (quote)",
                       f"{len(quotes)}/{len(instruments)} symbols in ONE call | {ms:.0f} ms"
                       + (f" | MISSING (check symbol spelling): {', '.join(missing)}" if missing else ""))
                print("      " + "-" * 62)
                for inst in instruments:
                    q = quotes.get(inst)
                    if q:
                        ts = q.get("last_trade_time") or q.get("timestamp") or ""
                        print(f"      {inst:<22} LTP Rs {float(q['last_price']):>10,.2f}   {ts}")
                print("      " + "-" * 62)
                print("      (Outside market hours LTP = last close; that is normal.)")
            except Exception as e:
                hint = ""
                if "Insufficient permission" in str(e) or "PermissionException" in type(e).__name__:
                    hint = "  -> your Kite app needs the paid Connect (market data) plan"
                report(False, "Market data (quote)", f"{type(e).__name__}: {e}{hint}")
        else:
            report(False, "Market data (quote)", "skipped (login or plan file failed)")

        # 8. Push notifications
        if self.ntfy_topic:
            ok, detail = self._ntfy_post(
                "rcstock connectivity test",
                f"Startup check from {platform.node()} at {ist_now.strftime('%H:%M:%S IST')}",
                "low", "white_check_mark")
            report(ok, "ntfy push", detail + f" | topic={self.ntfy_topic} (check your phone)", critical=False)
        else:
            report(False, "ntfy push", "NTFY_TOPIC not set - alerts disabled", critical=False)

        if self.tg_token and self.tg_chat_id:
            try:
                r = requests.post(
                    f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                    json={"chat_id": self.tg_chat_id, "text": "rcstock connectivity test"}, timeout=10)
                report(r.ok, "Telegram push", f"HTTP {r.status_code}", critical=False)
            except Exception as e:
                report(False, "Telegram push", f"{type(e).__name__}: {e}", critical=False)

        # Summary
        crit_fail = [r for r in results if r[0] == "FAIL"]
        warns = [r for r in results if r[0] == "WARN"]
        print("=" * 78)
        if crit_fail:
            print(f" RESULT: NOT READY - {len(crit_fail)} critical failure(s): " + ", ".join(r[1] for r in crit_fail))
        else:
            print(f" RESULT: READY - all critical checks passed" + (f" ({len(warns)} warning(s))" if warns else ""))
        print("=" * 78 + "\n")
        logger.info("Startup diagnostics: %s", "READY" if not crit_fail else "NOT READY")
        return not crit_fail

    def _validate_plan(self) -> Tuple[bool, str]:
        problems: List[str] = []
        plan = self.plan
        for k in REQUIRED_CAPITAL:
            if k not in plan.get("capital_config", {}):
                problems.append(f"capital_config.{k}")
        for k in REQUIRED_BOT:
            if k not in plan.get("bot_settings", {}):
                problems.append(f"bot_settings.{k}")
        trades = plan.get("trades", [])
        if not trades:
            problems.append("trades (empty)")
        for i, t in enumerate(trades):
            name = t.get("symbol", f"#{i}")
            for k in REQUIRED_TRADE_TOP:
                if k not in t:
                    problems.append(f"{name}.{k}")
            for k in REQUIRED_EXIT:
                if k not in t.get("exit_rules", {}):
                    problems.append(f"{name}.exit_rules.{k}")
            for k in REQUIRED_EXEC:
                if k not in t.get("execution_state", {}):
                    problems.append(f"{name}.execution_state.{k}")
            for k in ("min", "max"):
                if k not in t.get("entry_zone", {}):
                    problems.append(f"{name}.entry_zone.{k}")
            if "allocated_capital" not in t.get("position_sizing", {}):
                problems.append(f"{name}.position_sizing.allocated_capital")
        if problems:
            shown = ", ".join(problems[:6]) + (f" ... (+{len(problems) - 6} more)" if len(problems) > 6 else "")
            return False, f"missing keys: {shown}"
        active = sum(1 for t in trades if t["status"] in ("PENDING_ENTRY", "STANDBY", "OPEN", "PARTIAL_EXIT"))
        return True, f"{len(trades)} trades, {active} active/pending"

    # ------------------------------------------------------------------ push
    def _ntfy_post(self, title: str, message: str, priority: str, tags: str) -> Tuple[bool, str]:
        safe_title = title.replace("₹", "Rs ").encode("ascii", "ignore").decode().strip() or "rcstock alert"
        try:
            r = requests.post(
                f"https://ntfy.sh/{self.ntfy_topic}",
                data=message.encode("utf-8"),
                headers={"Title": safe_title, "Priority": priority, "Tags": tags},
                timeout=10,
            )
            return r.ok, f"HTTP {r.status_code}"
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def send_push_alert(self, title: str, message: str, priority: str = "default", tags: str = "chart_with_upwards_trend") -> None:
        logger.info(f"[PUSH ALERT] {title} | {message}")

        if self.ntfy_topic:
            ok, detail = self._ntfy_post(title, message, priority, tags)
            if not ok:
                logger.error(f"ntfy.sh push failed: {detail}")

        if self.tg_token and self.tg_chat_id:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                    json={"chat_id": self.tg_chat_id, "text": f"*{title}*\n{message}", "parse_mode": "Markdown"},
                    timeout=10,
                )
            except Exception as e:
                logger.error(f"Telegram push failed: {e}")

    # ---------------------------------------------------------------- market
    def is_market_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        start_t = datetime.strptime(self.plan["bot_settings"]["market_open"], "%H:%M").time()
        end_t = datetime.strptime(self.plan["bot_settings"]["market_close"], "%H:%M").time()
        return start_t <= now.time() <= end_t

    def is_eod_sl_window(self) -> bool:
        eod_t = datetime.strptime(self.plan["bot_settings"].get("eod_sl_check_time", "15:15"), "%H:%M").time()
        return now_ist().time() >= eod_t

    def fetch_batch_ltp(self) -> Dict[str, float]:
        """Fetches LTP for all active/pending symbols in ONE single API call (1 req/sec limit safe)."""
        instruments = [
            f"{t['exchange']}:{t['symbol']}"
            for t in self.plan["trades"]
            if t["status"] in ("PENDING_ENTRY", "STANDBY", "OPEN", "PARTIAL_EXIT")
        ]
        if not instruments:
            logger.info("No PENDING_ENTRY, STANDBY, OPEN, or PARTIAL_EXIT instruments to quote.")
            return {}

        try:
            quotes = self.kite.quote(instruments)
            ltp_map = {}
            for inst_key, data in quotes.items():
                symbol = inst_key.split(":")[1]
                ltp_map[symbol] = float(data["last_price"])
            return ltp_map
        except Exception as e:
            logger.exception(f"Error fetching batch Kite quotes for {instruments}: {e}")
            return {}

    def _calc_recommended_qty(self, trade: Dict[str, Any], ltp: Optional[float]) -> int:
        if trade["status"] in ("OPEN", "PARTIAL_EXIT"):
            return int(trade["execution_state"].get("filled_qty", 0))

        price = ltp if (ltp is not None and ltp > 0) else float(trade["entry_zone"]["max"])
        if price <= 0:
            return 0

        alloc_cap = min(
            float(trade["position_sizing"]["allocated_capital"]),
            float(self.ledger["available_cash"]),
        )
        max_risk = float(self.plan["capital_config"]["max_risk_per_trade_inr"])
        init_sl = float(trade["exit_rules"]["initial_sl"])
        risk_per_share = max(0.5, price - init_sl)
        return max(0, min(math.floor(alloc_cap / price), math.floor(max_risk / risk_per_share)))

    def print_cycle_snapshot(self, ltp_map: Dict[str, float]) -> None:
        now_str = now_ist().strftime("%Y-%m-%d %H:%M:%S")
        print(
            f"\n--- MARKET SNAPSHOT [{now_str} IST] | "
            f"Cash: ₹{self.ledger['available_cash']:,.2f} | "
            f"Realized P&L: ₹{self.ledger['realized_pnl']:+,.2f} ---"
        )

        open_trades = [t for t in self.plan["trades"] if t["status"] in ("OPEN", "PARTIAL_EXIT")]
        other_trades = [t for t in self.plan["trades"] if t["status"] not in ("OPEN", "PARTIAL_EXIT")]

        def _print_table(title: str, trades: List[Dict[str, Any]], is_open: bool) -> None:
            print(f"\n[{title}] ({len(trades)})")
            if not trades:
                print("  (none)")
                return

            sl_hdr = "CURR SL" if is_open else "INIT SL"
            print(f"{'SYMBOL':<14} {'STATUS':<14} {'QTY':>6} {'LTP':>10} {'ENTRY ZONE':>21} {sl_hdr:>13} {'T1 / T2':>21}")
            print("-" * 105)

            for t in trades:
                sym = t["symbol"]
                status = t["status"]
                ltp = ltp_map.get(sym)
                ltp_str = f"₹{ltp:,.2f}" if ltp is not None else "N/A"
                qty = self._calc_recommended_qty(t, ltp)
                qty_str = str(qty) if status in ("OPEN", "PARTIAL_EXIT", "PENDING_ENTRY", "STANDBY") else "-"
                ez_str = f"₹{t['entry_zone']['min']:.1f} - ₹{t['entry_zone']['max']:.1f}"

                sl_val = t["execution_state"]["current_sl"] if is_open else t["exit_rules"]["initial_sl"]
                sl_str = f"₹{sl_val:,.2f}"
                t_str = f"₹{t['exit_rules']['target_1']:.1f} / ₹{t['exit_rules']['target_2']:.1f}"

                print(f"{sym:<14} {status:<14} {qty_str:>6} {ltp_str:>10} {ez_str:>21} {sl_str:>13} {t_str:>21}")
            print("-" * 105)

        _print_table("OPEN TRADES", open_trades, is_open=True)
        _print_table("OTHER SETUPS", other_trades, is_open=False)

    def count_active_positions(self) -> int:
        return sum(1 for t in self.plan["trades"] if t["status"] in ("OPEN", "PARTIAL_EXIT"))

    def count_sector_positions(self, sector: str) -> int:
        if not sector or sector.upper() == "UNKNOWN":
            return 0
        return sum(
            1 for t in self.plan["trades"]
            if t["status"] in ("OPEN", "PARTIAL_EXIT")
            and t.get("sector", "").strip().upper() == sector.strip().upper()
        )

    def evaluate_entries(self, ltp_map: Dict[str, float]) -> None:
        max_slots = self.plan["capital_config"]["max_concurrent_slots"]
        sector_cap = int(self.plan["capital_config"].get("sector_cap_max_positions", 3))
        active_count = self.count_active_positions()

        for trade in self.plan["trades"]:
            if active_count >= max_slots:
                break

            if trade["status"] not in ("PENDING_ENTRY", "STANDBY"):
                continue

            symbol = trade["symbol"]
            ltp = ltp_map.get(symbol)
            if ltp is None:
                continue

            low = trade["entry_zone"]["min"]
            high = trade["entry_zone"]["max"]
            init_sl = trade["exit_rules"]["initial_sl"]

            if ltp <= init_sl:
                trade["status"] = "INVALIDATED"
                self._save_json_atomic(self.plan_path, self.plan)
                self.send_push_alert(
                    title=f"Setup Invalidated: {symbol}",
                    message=f"LTP ₹{ltp:.2f} breached Initial SL ₹{init_sl:.2f} before entry.",
                    priority="low",
                    tags="warning",
                )
                continue

            if low <= ltp <= high:
                sector = trade.get("sector", "")
                if sector and self.count_sector_positions(sector) >= sector_cap:
                    logger.info(f"Skipping {symbol}: sector cap ({sector_cap}) reached for {sector}.")
                    continue

                alloc_cap = min(
                    float(trade["position_sizing"]["allocated_capital"]),
                    float(self.ledger["available_cash"]),
                )
                max_risk = float(self.plan["capital_config"]["max_risk_per_trade_inr"])
                risk_per_share = max(0.5, ltp - init_sl)
                qty = min(math.floor(alloc_cap / ltp), math.floor(max_risk / risk_per_share))

                if qty < 1:
                    logger.warning(f"Skipping {symbol}: computed qty < 1 (alloc_cap=₹{alloc_cap}, ltp=₹{ltp}).")
                    continue

                deployed = round(qty * ltp, 2)
                self.ledger["available_cash"] = round(self.ledger["available_cash"] - deployed, 2)

                trade["status"] = "OPEN"
                trade["execution_state"]["filled_qty"] = qty
                trade["execution_state"]["avg_buy_price"] = ltp
                trade["execution_state"]["current_sl"] = init_sl
                trade["execution_state"]["highest_ltp"] = ltp
                trade["execution_state"]["entry_date"] = now_ist().strftime("%Y-%m-%d")
                trade["execution_state"]["order_ids"].append(f"PAPER_BUY_{int(time.time())}")
                active_count += 1

                self._save_json_atomic(self.plan_path, self.plan)
                self._save_json_atomic(self.ledger_path, self.ledger)

                self.send_push_alert(
                    title=f"PAPER BUY: {symbol} ({qty} qty)",
                    message=(
                        f"Entry: ₹{ltp:.2f} | Deployed: ₹{deployed:,.0f}\n"
                        f"SL: ₹{init_sl:.2f} | T1: ₹{trade['exit_rules']['target_1']} | T2: ₹{trade['exit_rules']['target_2']}\n"
                        f"Cash Left: ₹{self.ledger['available_cash']:,.0f}"
                    ),
                    priority="high",
                    tags="white_check_mark",
                )

    def evaluate_exits(self, ltp_map: Dict[str, float]) -> None:
        for trade in self.plan["trades"]:
            if trade["status"] not in ("OPEN", "PARTIAL_EXIT"):
                continue

            symbol = trade["symbol"]
            ltp = ltp_map.get(symbol)
            if ltp is None:
                continue

            state = trade["execution_state"]
            rules = trade["exit_rules"]
            rem_qty = state["filled_qty"]
            avg_buy = state["avg_buy_price"]

            if rem_qty <= 0:
                trade["status"] = "CLOSED"
                self._save_json_atomic(self.plan_path, self.plan)
                continue

            # Ratchet Trailing Stop after T1 is booked
            if ltp > state["highest_ltp"]:
                state["highest_ltp"] = ltp
                if state["t1_booked"]:
                    trail_sl = round(state["highest_ltp"] * (1.0 - rules["trailing_sl_pct"]), 2)
                    if trail_sl > state["current_sl"]:
                        old_sl = state["current_sl"]
                        state["current_sl"] = trail_sl
                        self.send_push_alert(
                            title=f"Trailing SL Raised: {symbol}",
                            message=f"LTP ₹{ltp:.2f} | SL moved ₹{old_sl:.2f} -> ₹{trail_sl:.2f}",
                            priority="low",
                            tags="shield",
                        )
                self._save_json_atomic(self.plan_path, self.plan)

            # 1. Stop-Loss Check (Hard Intraday -1.5% buffer OR EOD 15:15 Closing SL)
            hard_intraday_sl = round(state["current_sl"] * 0.985, 2)
            sl_triggered = (ltp <= hard_intraday_sl) or (self.is_eod_sl_window() and ltp <= state["current_sl"])

            if sl_triggered:
                reason = "Hard Intraday SL" if ltp <= hard_intraday_sl else "EOD 15:15 Closing SL"
                proceeds = round(rem_qty * ltp, 2)
                pnl = round((ltp - avg_buy) * rem_qty, 2)

                self.ledger["available_cash"] = round(self.ledger["available_cash"] + proceeds, 2)
                self.ledger["realized_pnl"] = round(self.ledger["realized_pnl"] + pnl, 2)
                self.ledger["closed_trades"].append({
                    "timestamp": now_ist().isoformat(),
                    "symbol": symbol,
                    "action": f"SELL ({reason})",
                    "qty": rem_qty,
                    "buy_price": avg_buy,
                    "sell_price": ltp,
                    "pnl": pnl,
                })

                state["filled_qty"] = 0
                state["order_ids"].append(f"PAPER_SL_{int(time.time())}")
                trade["status"] = "STOPPED_OUT"

                self._save_json_atomic(self.plan_path, self.plan)
                self._save_json_atomic(self.ledger_path, self.ledger)

                self.send_push_alert(
                    title=f"PAPER SL EXIT: {symbol} ({reason})",
                    message=(
                        f"Sold {rem_qty} @ ₹{ltp:.2f} (Avg Buy ₹{avg_buy:.2f})\n"
                        f"Trade P&L: ₹{pnl:+,.2f} | Total Realized P&L: ₹{self.ledger['realized_pnl']:+,.2f}"
                    ),
                    priority="urgent",
                    tags="rotating_light",
                )
                continue

            # 2. Target 1 Partial Profit Booking + Move SL to Breakeven
            if not state["t1_booked"] and ltp >= rules["target_1"]:
                sell_qty = max(1, math.floor(rem_qty * rules["target_1_exit_pct"]))
                proceeds = round(sell_qty * ltp, 2)
                pnl = round((ltp - avg_buy) * sell_qty, 2)

                self.ledger["available_cash"] = round(self.ledger["available_cash"] + proceeds, 2)
                self.ledger["realized_pnl"] = round(self.ledger["realized_pnl"] + pnl, 2)
                self.ledger["closed_trades"].append({
                    "timestamp": now_ist().isoformat(),
                    "symbol": symbol,
                    "action": "SELL (Target 1 - 50%)",
                    "qty": sell_qty,
                    "buy_price": avg_buy,
                    "sell_price": ltp,
                    "pnl": pnl,
                })

                state["filled_qty"] = rem_qty - sell_qty
                state["t1_booked"] = True
                state["order_ids"].append(f"PAPER_T1_{int(time.time())}")
                if rules["move_sl_to_breakeven_after_t1"]:
                    state["current_sl"] = avg_buy

                trade["status"] = "PARTIAL_EXIT" if state["filled_qty"] > 0 else "CLOSED"
                self._save_json_atomic(self.plan_path, self.plan)
                self._save_json_atomic(self.ledger_path, self.ledger)

                self.send_push_alert(
                    title=f"TARGET 1 HIT: {symbol} (+₹{pnl:,.0f})",
                    message=(
                        f"Booked {sell_qty} qty @ ₹{ltp:.2f} | Remaining: {state['filled_qty']} qty\n"
                        f"SL moved to Breakeven: ₹{state['current_sl']:.2f} | Trailing 3.5% active"
                    ),
                    priority="high",
                    tags="moneybag",
                )
                continue

            # 3. Target 2 Full Exit
            if ltp >= rules["target_2"]:
                proceeds = round(rem_qty * ltp, 2)
                pnl = round((ltp - avg_buy) * rem_qty, 2)

                self.ledger["available_cash"] = round(self.ledger["available_cash"] + proceeds, 2)
                self.ledger["realized_pnl"] = round(self.ledger["realized_pnl"] + pnl, 2)
                self.ledger["closed_trades"].append({
                    "timestamp": now_ist().isoformat(),
                    "symbol": symbol,
                    "action": "SELL (Target 2 Full)",
                    "qty": rem_qty,
                    "buy_price": avg_buy,
                    "sell_price": ltp,
                    "pnl": pnl,
                })

                state["filled_qty"] = 0
                state["order_ids"].append(f"PAPER_T2_{int(time.time())}")
                trade["status"] = "TARGET_ACHIEVED"

                self._save_json_atomic(self.plan_path, self.plan)
                self._save_json_atomic(self.ledger_path, self.ledger)

                self.send_push_alert(
                    title=f"TARGET 2 ACHIEVED: {symbol} (+₹{pnl:,.0f})",
                    message=(
                        f"Closed remaining {rem_qty} qty @ ₹{ltp:.2f}\n"
                        f"Total Realized P&L: ₹{self.ledger['realized_pnl']:+,.2f}"
                    ),
                    priority="high",
                    tags="trophy",
                )

    def send_eod_summary_if_due(self, ltp_map: Dict[str, float]) -> None:
        today_dt = now_ist()
        today_str = today_dt.strftime("%Y-%m-%d")
        now_t = today_dt.time()
        summary_t = datetime.strptime("15:20", "%H:%M").time()

        if now_t >= summary_t and self.eod_summary_sent_date != today_str:
            unrealized = 0.0
            open_lines = []
            stale_symbols = []
            for t in self.plan["trades"]:
                if t["status"] in ("OPEN", "PARTIAL_EXIT"):
                    sym = t["symbol"]
                    qty = t["execution_state"]["filled_qty"]
                    buy_p = t["execution_state"]["avg_buy_price"]
                    ltp = ltp_map.get(sym, buy_p)
                    u_pnl = (ltp - buy_p) * qty
                    unrealized += u_pnl
                    open_lines.append(f"{sym}: {qty}q @ ₹{ltp:.1f} ({u_pnl:+,.0f})")

                    entry_d = t["execution_state"].get("entry_date")
                    if entry_d and not t["execution_state"].get("t1_booked"):
                        try:
                            days_held = (today_dt.date() - datetime.strptime(entry_d, "%Y-%m-%d").date()).days
                            if days_held >= 21:
                                stale_symbols.append(f"{sym} ({days_held}d)")
                        except ValueError:
                            pass

            self.eod_summary_sent_date = today_str
            summary_body = (
                f"Realized P&L: ₹{self.ledger['realized_pnl']:+,.2f}\n"
                f"Unrealized P&L: ₹{unrealized:+,.2f}\n"
                f"Cash Balance: ₹{self.ledger['available_cash']:,.0f}\n"
                f"Open ({len(open_lines)}): " + (", ".join(open_lines) if open_lines else "None")
            )
            if stale_symbols:
                summary_body += "\nStale (>=21d, no T1): " + ", ".join(stale_symbols)

            self.send_push_alert(
                title=f"EOD Paper Portfolio ({today_str})",
                message=summary_body,
                priority="default",
                tags="bar_chart",
            )

    # ------------------------------------------------------------------- run
    def run(self) -> None:
        poll_sec = max(5, int(self.plan["bot_settings"].get("poll_interval_seconds", 30)))
        self.send_push_alert(
            title="rcstock Kite Paper Bot Started",
            message=f"Monitoring {len(self.plan['trades'])} setups | Capital: ₹{self.ledger['available_cash']:,.0f}",
            priority="low",
            tags="rocket",
        )

        # Print initial strategy status & last known LTPs immediately on start
        initial_ltp = self.fetch_batch_ltp()
        self.print_cycle_snapshot(initial_ltp)

        while True:
            try:
                try:
                    self.plan = self._load_json(self.plan_path)
                except json.JSONDecodeError:
                    logger.warning("Plan JSON temporarily unreadable (manual edit in progress?); keeping previous plan.")

                if self.is_market_open():
                    ltp_map = self.fetch_batch_ltp()
                    if ltp_map:
                        self.print_cycle_snapshot(ltp_map)
                        self.evaluate_exits(ltp_map)
                        self.evaluate_entries(ltp_map)
                        self.send_eod_summary_if_due(ltp_map)
                else:
                    logger.info(
                        f"NSE closed ({now_ist().strftime('%H:%M:%S')} IST). "
                        f"Market window: {self.plan['bot_settings']['market_open']} - {self.plan['bot_settings']['market_close']}. Waiting..."
                    )
            except KeyboardInterrupt:
                logger.info("Paper bot stopped by user.")
                break
            except Exception as e:
                logger.exception(f"Loop error: {e}")

            time.sleep(poll_sec)


if __name__ == "__main__":
    args = set(sys.argv[1:])
    bot = KitePaperBot()

    if "--skip-check" not in args:
        ready = bot.run_startup_diagnostics()
        if "--check" in args:
            sys.exit(0 if ready else 1)
        if not ready:
            logger.error("Startup diagnostics failed - bot NOT started. Fix the FAIL items above and rerun.")
            sys.exit(1)
    elif "--check" in args:
        print("--check and --skip-check cannot be combined.")
        sys.exit(2)

    bot.run()