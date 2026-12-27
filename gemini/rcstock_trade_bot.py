"""
rcstock_trade_bot.py
MySQL-Backed Zerodha Kite Connect Paper-Trading, ICICI Direct MTF Mirroring & Mobile Push Alert Bot.

Reads strategy config, new candidate queue (`db_scan_candidates`), active
positions (`db_positions`), and fresh signals on already-held positions from
MySQL `rcstock`, batches all quotes into ONE `kite.quote()` call per 30s cycle,
commits all state transitions atomically, and mirrors allowed entries/exits
to ICICI Direct via `rcdealer.py`.

Usage:
    python rcstock_trade_bot.py              # diagnostics, then run the bot
    python rcstock_trade_bot.py --check      # diagnostics only
    python rcstock_trade_bot.py --skip-check # skip diagnostics
"""

import configparser
import json
import logging
import math
import os
import platform
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import mysql.connector
import requests
from kiteconnect import KiteConnect

from rcdealer import RcIciciDealer


def load_env(filepath: str) -> dict:
    cfg = {}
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


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_ENV = os.path.join(SCRIPT_DIR, ".env")
INI_FILE = os.path.join(SCRIPT_DIR, "rcstock_trade_bot.ini")
_local_boot = load_env(LOCAL_ENV)

BASE_DIR = (
    _local_boot.get("BASE_DIR")
    or os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock")
).strip()
DATA_DIR = (
    _local_boot.get("DATA_DIR")
    or os.getenv("DATA_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\Data")
).strip()

MARKET_ENV = (
    _local_boot.get("MARKET_ENV")
    or os.getenv("MARKET_ENV", os.path.join(BASE_DIR, "market", ".env"))
).strip()
LIBS_ENV = (
    _local_boot.get("LIBS_ENV")
    or os.getenv("LIBS_ENV", os.path.join(BASE_DIR, "libs", ".env"))
).strip()
BROKER_SESSION_KEY = (
    _local_boot.get("BROKER_SESSION_KEY")
    or os.getenv("BROKER_SESSION_KEY", "zerodha-rax")
).strip()


def _resolve_broker_session_path() -> str:
    explicit = (_local_boot.get("BROKER_SESSION") or os.getenv("BROKER_SESSION", "")).strip()
    if explicit and os.path.exists(explicit):
        return explicit

    candidates = [
        os.path.join(BASE_DIR, "libs", "broker_session.json"),
        os.path.join(BASE_DIR, "broker_session.json"),
        os.path.join(BASE_DIR, "market", "broker_session.json"),
        os.path.join(BASE_DIR, "autotrade", "broker_session.json"),
        os.path.join(SCRIPT_DIR, "broker_session.json"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return explicit or candidates[0]


def _resolve_log_file() -> str:
    explicit = (_local_boot.get("LOG_FILE") or os.getenv("LOG_FILE", "")).strip()
    if explicit:
        return explicit
    if DATA_DIR and os.path.isdir(DATA_DIR):
        log_dir = os.path.join(DATA_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        return os.path.join(log_dir, "rcstock_kite_paper.log")
    return os.path.join(SCRIPT_DIR, "rcstock_kite_paper.log")


BROKER_SESSION = _resolve_broker_session_path()
STRATEGY_NAME = (_local_boot.get("STRATEGY_NAME") or os.getenv("STRATEGY_NAME", "rcstock_mtf_positional_v1")).strip()
LOG_FILE = _resolve_log_file()

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist() -> datetime:
    return datetime.now(IST)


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


def load_zerodha_session(session_file: str, session_key: str = BROKER_SESSION_KEY) -> Dict[str, Any]:
    """Reads the Zerodha session block (e.g., 'zerodha-rax') from broker_session.json."""
    if not os.path.exists(session_file):
        return {}
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        entry = data.get(session_key, {})
        return entry if isinstance(entry, dict) else {}
    except Exception as e:
        logger.error(f"Failed reading {session_file}: {e}")
        return {}


class KitePaperBotDB:
    def __init__(self, strategy_name: str = STRATEGY_NAME):
        self.strategy_name = strategy_name
        self.local_cfg = load_env(LOCAL_ENV)
        self.market_cfg = {**load_env(MARKET_ENV), **load_env(LIBS_ENV)}

        self.base_dir = self._get_local_cfg("BASE_DIR", BASE_DIR)
        self.data_dir = self._get_local_cfg("DATA_DIR", DATA_DIR)
        self.broker_session_path = _resolve_broker_session_path()

        self.cn = self._connect_db()
        self.config = self._load_strategy_config()
        self.strategy_id = int(self.config["strategy_id"])

        # Load INI settings (ntfy topics, hourly heartbeat, dealer profile & entry/exit gates)
        self.ini = self._load_ini_config()
        self.ntfy_topic = self.ini["bot_ntfy_topic"]
        self.heartbeat_interval_min = max(0, int(self.ini["heartbeat_interval_min"]))
        self.heartbeat_market_only = bool(self.ini["heartbeat_market_hours_only"])
        self.dealer_allow_entry = bool(self.ini["dealer_allow_entry"])
        self.dealer_allow_exit = bool(self.ini["dealer_allow_exit"])
        self.last_heartbeat_ts: float = 0.0

        self.tg_token = self._get_local_cfg("TELEGRAM_BOT_TOKEN") or self._get_cfg("TELEGRAM_BOT_TOKEN")
        self.tg_chat_id = self._get_local_cfg("TELEGRAM_CHAT_ID") or self._get_cfg("TELEGRAM_CHAT_ID")
        self.eod_summary_sent_date = ""
        # Deduplicate "Already in position" fresh-signal alerts once per symbol per day
        self.held_signal_alerted: Set[str] = set()

        # Zerodha credentials from libs\.env + libs\broker_session.json
        self.session_meta = load_zerodha_session(self.broker_session_path, BROKER_SESSION_KEY)
        self.api_key = (
            str(self.session_meta.get("api_key", "")).strip()
            or self._get_first_cfg(["ZERODHA_RAX_API_KEY", "KITE_API_KEY", "ZERODHA_API_KEY", "API_KEY"])
        )
        self.access_token = (
            str(self.session_meta.get("token", "")).strip()
            or self._get_first_cfg(["ZERODHA_RAX_ACCESS_TOKEN", "KITE_ACCESS_TOKEN", "ZERODHA_ACCESS_TOKEN"])
        )
        self.kite = self._init_kite()

        self.dealer = RcIciciDealer(
            profile=self.ini["dealer_profile"],
            ntfy_topic=self.ini["dealer_ntfy_topic"],
            tg_token=self.tg_token,
            tg_chat_id=self.tg_chat_id,
            live_enabled=self.ini["dealer_enabled"],
        )

    def _get_local_cfg(self, key: str, default: str = "") -> str:
        val = self.local_cfg.get(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
        return default

    def _get_cfg(self, key: str, default: str = "") -> str:
        val = self.market_cfg.get(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
        val_local = self.local_cfg.get(key)
        if val_local is not None and str(val_local).strip() != "":
            return str(val_local).strip()
        return os.getenv(key, default).strip()

    def _get_first_cfg(self, keys: List[str], default: str = "") -> str:
        for k in keys:
            val = self._get_cfg(k)
            if val:
                return val
        return default

    # --------------------------------------------------------------- INI config
    def _load_ini_config(self) -> Dict[str, Any]:
        cp = configparser.ConfigParser()
        if os.path.exists(INI_FILE):
            cp.read(INI_FILE, encoding="utf-8")

        default_ntfy = (
            self._get_local_cfg("NTFY_TOPIC_DAILY")
            or self._get_local_cfg("NTFY_TOPIC")
            or self._get_cfg("NTFY_TOPIC")
        )

        return {
            "bot_ntfy_topic": cp.get("notifications", "bot_ntfy_topic", fallback=default_ntfy).strip(),
            "dealer_ntfy_topic": cp.get("notifications", "dealer_ntfy_topic", fallback=default_ntfy).strip(),
            "heartbeat_interval_min": cp.getint("notifications", "heartbeat_interval_min", fallback=60),
            "heartbeat_market_hours_only": cp.getboolean("notifications", "heartbeat_market_hours_only", fallback=False),
            "dealer_enabled": cp.getboolean("dealer", "enabled", fallback=True),
            "dealer_profile": cp.get(
                "dealer",
                "broker_profile",
                fallback=self._get_local_cfg("ICICI_DEALER_PROFILE", "rc-llp"),
            ).strip(),
            "dealer_allow_entry": cp.getboolean("dealer", "allow_entry", fallback=True),
            "dealer_allow_exit": cp.getboolean("dealer", "allow_exit", fallback=True),
        }

    def _sync_runtime_ini(self) -> None:
        """Hot-reloads rcstock_trade_bot.ini so entry/exit switches & ntfy topics apply live."""
        self.ini = self._load_ini_config()
        self.ntfy_topic = self.ini["bot_ntfy_topic"]
        self.heartbeat_interval_min = max(0, int(self.ini["heartbeat_interval_min"]))
        self.heartbeat_market_only = bool(self.ini["heartbeat_market_hours_only"])
        self.dealer_allow_entry = bool(self.ini["dealer_allow_entry"])
        self.dealer_allow_exit = bool(self.ini["dealer_allow_exit"])

        if hasattr(self, "dealer") and self.dealer is not None:
            self.dealer.ntfy_topic = self.ini["dealer_ntfy_topic"]
            self.dealer.live_enabled = bool(self.ini["dealer_enabled"])
            if self.dealer.profile != self.ini["dealer_profile"]:
                self.dealer.profile = self.ini["dealer_profile"]
                self.dealer._sym_cache.clear()
                self.dealer._init_breeze()

    # ------------------------------------------------------------------ MySQL
    def _connect_db(self):
        return mysql.connector.connect(
            host=self._get_cfg("DB_HOST", "localhost"),
            port=int(self._get_cfg("DB_PORT", "3306")),
            user=self._get_cfg("DB_USER"),
            password=self._get_cfg("DB_PASS"),
            database=self._get_cfg("DB_NAME", "rcstock"),
            use_pure=True,
        )

    def _ensure_db(self):
        try:
            self.cn.ping(reconnect=True, attempts=3, delay=1)
        except Exception:
            self.cn = self._connect_db()

    def _load_strategy_config(self) -> Dict[str, Any]:
        self._ensure_db()
        cur = self.cn.cursor(dictionary=True)
        cur.execute("SELECT * FROM db_strategy_config WHERE strategy_name = %s LIMIT 1", (self.strategy_name,))
        row = cur.fetchone()
        cur.close()
        if not row:
            raise RuntimeError(f"Strategy '{self.strategy_name}' missing in db_strategy_config.")
        return row

    def get_active_positions(self) -> List[Dict[str, Any]]:
        self._ensure_db()
        cur = self.cn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT * FROM db_positions
            WHERE strategy_id = %s AND status IN ('OPEN', 'PARTIAL_EXIT')
            ORDER BY entry_date ASC, position_id ASC
            """,
            (self.strategy_id,),
        )
        rows = cur.fetchall()
        cur.close()
        return rows

    def get_pending_candidates(self) -> List[Dict[str, Any]]:
        """Returns only new candidates not currently held in db_positions."""
        self._ensure_db()
        cur = self.cn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT c.*
            FROM db_scan_candidates c
            WHERE c.strategy_id = %s
              AND c.scan_date = (
                  SELECT MAX(scan_date) FROM db_scan_candidates WHERE strategy_id = %s
              )
              AND c.status IN ('PENDING_ENTRY', 'STANDBY')
              AND NOT EXISTS (
                  SELECT 1
                  FROM db_positions p
                  WHERE p.strategy_id = c.strategy_id
                    AND p.symbol = c.symbol
                    AND p.status IN ('OPEN', 'PARTIAL_EXIT')
              )
            ORDER BY c.scan_rank ASC
            """,
            (self.strategy_id, self.strategy_id),
        )
        rows = cur.fetchall()
        cur.close()
        return rows

    def get_held_signal_candidates(self) -> List[Dict[str, Any]]:
        """Returns today's scan candidates that already have an OPEN / PARTIAL_EXIT position."""
        self._ensure_db()
        cur = self.cn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT c.*, p.status AS pos_status, p.filled_qty AS pos_qty,
                   p.avg_buy_price AS pos_avg_buy, p.current_sl AS pos_curr_sl
            FROM db_scan_candidates c
            INNER JOIN db_positions p
              ON p.strategy_id = c.strategy_id
             AND p.symbol = c.symbol
             AND p.status IN ('OPEN', 'PARTIAL_EXIT')
            WHERE c.strategy_id = %s
              AND c.scan_date = (
                  SELECT MAX(scan_date) FROM db_scan_candidates WHERE strategy_id = %s
              )
              AND c.status IN ('PENDING_ENTRY', 'STANDBY')
            ORDER BY c.scan_rank ASC
            """,
            (self.strategy_id, self.strategy_id),
        )
        rows = cur.fetchall()
        cur.close()
        return rows

    def get_account_summary(self) -> Dict[str, float]:
        self._ensure_db()
        cur = self.cn.cursor(dictionary=True)
        cur.execute(
            "SELECT COALESCE(SUM(realized_pnl), 0) AS rpnl FROM db_trade_ledger WHERE strategy_id = %s",
            (self.strategy_id,),
        )
        realized_pnl = float(cur.fetchone()["rpnl"])

        cur.execute(
            """
            SELECT COALESCE(SUM(filled_qty * avg_buy_price), 0) AS deployed,
                   COUNT(*) AS open_cnt
            FROM db_positions
            WHERE strategy_id = %s AND status IN ('OPEN', 'PARTIAL_EXIT')
            """,
            (self.strategy_id,),
        )
        pos_agg = cur.fetchone()
        cur.close()

        total_cap = float(self.config["total_capital_inr"])
        deployed = float(pos_agg["deployed"])
        avail_cash = round(total_cap + realized_pnl - deployed, 2)
        return {
            "total_capital": total_cap,
            "realized_pnl": round(realized_pnl, 2),
            "deployed_capital": round(deployed, 2),
            "available_cash": avail_cash,
            "open_count": int(pos_agg["open_cnt"]),
        }

    # ------------------------------------------------------------------- kite
    def _init_kite(self) -> KiteConnect:
        kite = KiteConnect(api_key=self.api_key or "missing")
        if self.access_token:
            kite.set_access_token(self.access_token)
        return kite

    def _refresh_kite_token(self) -> None:
        """Hot-reloads token from broker_session.json if updated on disk."""
        self.broker_session_path = _resolve_broker_session_path()
        meta = load_zerodha_session(self.broker_session_path, BROKER_SESSION_KEY)
        latest_token = str(meta.get("token", "")).strip()
        if latest_token and latest_token != self.access_token:
            self.session_meta = meta
            self.access_token = latest_token
            self.kite.set_access_token(self.access_token)
            logger.info(
                f"Reloaded Zerodha token from {self.broker_session_path} "
                f"[{BROKER_SESSION_KEY} | {meta.get('client_code', '?')} | expires {meta.get('expires', '?')}]"
            )

    # ----------------------------------------------------------- diagnostics
    def run_startup_diagnostics(self) -> bool:
        results: List[Tuple[str, str, str, bool]] = []

        def report(ok: bool, name: str, detail: str = "", critical: bool = True, warn: bool = False) -> bool:
            status = "PASS" if ok else ("WARN" if (warn or not critical) else "FAIL")
            results.append((status, name, detail, critical))
            print(f" [{status}] {name:<26} {detail}")
            return ok

        print("\n" + "=" * 78)
        print(" STARTUP DIAGNOSTICS  (rcstock Daily MySQL + Kite Paper + ICICI Dealer)")
        print("=" * 78)

        ist_now = now_ist()
        report(True, "Machine", f"{platform.node()} | {platform.system()} {platform.release()} | Python {platform.python_version()}")
        report(os.path.exists(LOCAL_ENV), "LOCAL_ENV", LOCAL_ENV, critical=False)
        report(os.path.exists(INI_FILE), "INI_FILE", INI_FILE, critical=False)
        report(os.path.isdir(self.base_dir), "BASE_DIR", self.base_dir, critical=False)
        report(os.path.isdir(self.data_dir), "DATA_DIR", f"{self.data_dir} | log={LOG_FILE}", critical=False)
        report(os.path.exists(MARKET_ENV), "MARKET_ENV", MARKET_ENV, critical=False)
        report(os.path.exists(LIBS_ENV), "LIBS_ENV", LIBS_ENV, critical=False)
        report(os.path.exists(self.broker_session_path), "BROKER_SESSION", self.broker_session_path)
        report(True, "Clock (IST)", ist_now.strftime("%Y-%m-%d %H:%M:%S %Z"), critical=False)
        report(bool(self.ntfy_topic), "Bot ntfy Channel", self.ntfy_topic or "not set", critical=False)
        report(bool(self.dealer.ntfy_topic), "Dealer ntfy Channel", self.dealer.ntfy_topic or "not set", critical=False)
        report(True, "Heartbeat Interval", f"{self.heartbeat_interval_min} min (market_only={self.heartbeat_market_only})", critical=False)

        # DB check
        try:
            acct = self.get_account_summary()
            cands = self.get_pending_candidates()
            held_cands = self.get_held_signal_candidates()
            report(
                True,
                "MySQL (rcstock)",
                f"Connected | Open={acct['open_count']}, NewCands={len(cands)}, HeldSignals={len(held_cands)}, Cash=Rs {acct['available_cash']:,.2f}",
            )
        except Exception as e:
            report(False, "MySQL (rcstock)", f"{type(e).__name__}: {e}")

        report(bool(self.api_key), "ZERODHA_RAX_API_KEY", _mask_secret(self.api_key))

        sess_info = ""
        if self.session_meta:
            sess_info = (
                f" | {BROKER_SESSION_KEY} ({self.session_meta.get('client_code', '?')} - "
                f"{self.session_meta.get('client_name', '?')}, exp={self.session_meta.get('expires', '?')})"
            )
        report(bool(self.access_token), "KITE_ACCESS_TOKEN", _mask_secret(self.access_token) + sess_info)

        exp_str = str(self.session_meta.get("expires", "")).strip()
        if exp_str:
            try:
                exp_dt = datetime.fromisoformat(exp_str)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=IST)
                is_fresh = ist_now < exp_dt
                report(
                    is_fresh,
                    "Session expiry",
                    f"{exp_str} IST ({'valid' if is_fresh else 'EXPIRED - refresh token'})",
                    critical=False,
                    warn=not is_fresh,
                )
            except Exception:
                pass

        creds_ok = bool(self.api_key and self.access_token)

        net_ok = False
        try:
            socket.gethostbyname("api.kite.trade")
            r = requests.get("https://api.kite.trade", timeout=8)
            net_ok = True
            report(True, "Network -> api.kite.trade", f"reachable (HTTP {r.status_code})")
        except Exception as e:
            report(False, "Network -> api.kite.trade", f"{type(e).__name__}: {e}")

        profile_ok = False
        if creds_ok and net_ok:
            try:
                t0 = time.time()
                profile = self.kite.profile()
                ms = (time.time() - t0) * 1000
                profile_ok = True
                report(True, "Kite login (profile)", f"{profile.get('user_name', '?')} ({profile.get('user_id', '?')}) | {ms:.0f} ms")
            except Exception as e:
                report(False, "Kite login (profile)", f"{type(e).__name__}: {e}")
        else:
            report(False, "Kite login (profile)", "skipped")

        if profile_ok:
            open_pos = self.get_active_positions()
            cands = self.get_pending_candidates()
            held_cands = self.get_held_signal_candidates()
            instruments = sorted(
                {f"{p['exchange']}:{p['symbol']}" for p in open_pos}
                | {f"{c['exchange']}:{c['symbol']}" for c in cands}
                | {f"{h['exchange']}:{h['symbol']}" for h in held_cands}
            )
            if instruments:
                try:
                    t0 = time.time()
                    quotes = self.kite.quote(instruments)
                    ms = (time.time() - t0) * 1000
                    missing = [i for i in instruments if i not in quotes]
                    report(
                        not missing,
                        "Market data (quote)",
                        f"{len(quotes)}/{len(instruments)} symbols in ONE call | {ms:.0f} ms"
                        + (f" | MISSING: {', '.join(missing)}" if missing else ""),
                    )
                except Exception as e:
                    report(False, "Market data (quote)", f"{type(e).__name__}: {e}")
            else:
                report(True, "Market data (quote)", "0 active/pending symbols in DB", critical=False)

        # Unconditional ICICI Direct dealer check (works even when market is closed or 0 symbols in DB)
        ic_ok, ic_detail = self.dealer.check_session()
        mode_str = f"enabled={self.dealer.live_enabled}, entry={self.dealer_allow_entry}, exit={self.dealer_allow_exit}"
        report(
            ic_ok,
            f"ICICI Dealer ({self.dealer.profile})",
            f"{ic_detail} | {mode_str}",
            critical=False,
            warn=not ic_ok,
        )

        crit_fail = [r for r in results if r[0] == "FAIL"]
        print("=" * 78)
        print(" RESULT: READY" if not crit_fail else f" RESULT: NOT READY ({len(crit_fail)} failures)")
        print("=" * 78 + "\n")
        return not crit_fail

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
        logger.info(f"[PUSH ALERT] {title} | {message.replace(chr(10), ' ; ')}")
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

    def send_startup_alert(self) -> None:
        """Unconditionally sends a high-priority push alert when the bot starts."""
        now_dt = now_ist()
        acct = self.get_account_summary()
        cands = self.get_pending_candidates()
        held_cands = self.get_held_signal_candidates()
        market_state = "OPEN" if self.is_market_open() else "CLOSED (waiting)"
        poll_sec = max(5, int(self.config.get("poll_interval_sec", 30)))
        dealer_mode = (
            f"{self.dealer.profile} (entry={'ON' if self.dealer_allow_entry else 'OFF'}, "
            f"exit={'ON' if self.dealer_allow_exit else 'OFF'})"
            if self.dealer.live_enabled
            else "DISABLED"
        )

        title = "rcstock Daily Bot RUNNING"
        message = (
            f"Host: {platform.node()} | Time: {now_dt.strftime('%Y-%m-%d %H:%M:%S IST')}\n"
            f"Market: {market_state} | Poll: {poll_sec}s | BotQueue: {self.ntfy_topic or 'NONE'}\n"
            f"Open: {acct['open_count']} | New Queue: {len(cands)} | Held Signals: {len(held_cands)} | "
            f"Cash: ₹{acct['available_cash']:,.0f}\n"
            f"Dealer: {dealer_mode} | DealerQueue: {self.dealer.ntfy_topic or 'NONE'}"
        )
        self.send_push_alert(title=title, message=message, priority="high", tags="rocket")
        self.last_heartbeat_ts = time.time()

    def send_hourly_heartbeat_if_due(self) -> None:
        """Sends a periodic heartbeat to ntfy confirming the bot is alive."""
        if self.heartbeat_interval_min <= 0:
            return
        if self.heartbeat_market_only and not self.is_market_open():
            return

        now_ts = time.time()
        if (now_ts - self.last_heartbeat_ts) < (self.heartbeat_interval_min * 60):
            return

        self.last_heartbeat_ts = now_ts
        now_dt = now_ist()
        acct = self.get_account_summary()
        cands = self.get_pending_candidates()
        market_state = "OPEN" if self.is_market_open() else "CLOSED"
        dealer_mode = (
            f"{self.dealer.profile} (entry={'ON' if self.dealer_allow_entry else 'OFF'}, "
            f"exit={'ON' if self.dealer_allow_exit else 'OFF'})"
            if self.dealer.live_enabled
            else "DISABLED"
        )

        self.send_push_alert(
            title=f"Heartbeat: rcstock Bot Running ({now_dt.strftime('%H:%M IST')})",
            message=(
                f"Market: {market_state} | Open: {acct['open_count']} | Queue: {len(cands)}\n"
                f"Cash: ₹{acct['available_cash']:,.0f} | Realized P&L: ₹{acct['realized_pnl']:+,.0f}\n"
                f"Dealer: {dealer_mode}"
            ),
            priority="low",
            tags="heartbeat",
        )

    # ---------------------------------------------------------------- market
    def _parse_db_time(self, val) -> datetime.time:
        if isinstance(val, timedelta):
            total_sec = int(val.total_seconds())
            return datetime.min.replace(hour=total_sec // 3600, minute=(total_sec % 3600) // 60).time()
        return val

    def is_market_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        start_t = self._parse_db_time(self.config["market_open"])
        end_t = self._parse_db_time(self.config["market_close"])
        return start_t <= now.time() <= end_t

    def is_eod_sl_window(self) -> bool:
        eod_t = self._parse_db_time(self.config["eod_sl_check_time"])
        return now_ist().time() >= eod_t

    def fetch_batch_ltp(
        self,
        open_pos: List[Dict[str, Any]],
        cands: List[Dict[str, Any]],
        held_cands: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, float]:
        self._refresh_kite_token()
        held_cands = held_cands or []
        instruments = sorted(
            {f"{p['exchange']}:{p['symbol']}" for p in open_pos}
            | {f"{c['exchange']}:{c['symbol']}" for c in cands}
            | {f"{h['exchange']}:{h['symbol']}" for h in held_cands}
        )
        if not instruments:
            return {}
        try:
            quotes = self.kite.quote(instruments)
            return {k.split(":")[1]: float(v["last_price"]) for k, v in quotes.items()}
        except Exception as e:
            logger.exception(f"Error fetching batch Kite quotes: {e}")
            return {}

    def print_cycle_snapshot(
        self,
        ltp_map: Dict[str, float],
        open_pos: List[Dict[str, Any]],
        cands: List[Dict[str, Any]],
        held_cands: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        now_str = now_ist().strftime("%Y-%m-%d %H:%M:%S")
        acct = self.get_account_summary()
        held_cands = held_cands if held_cands is not None else self.get_held_signal_candidates()

        print(
            f"\n--- MARKET SNAPSHOT [{now_str} IST] | "
            f"Cash: ₹{acct['available_cash']:,.2f} | "
            f"Realized P&L: ₹{acct['realized_pnl']:+,.2f} ---"
        )

        # Group 1: Open Positions
        print(f"\n[OPEN POSITIONS] ({len(open_pos)})")
        if open_pos:
            print(f"{'SYMBOL':<14} {'STATUS':<14} {'QTY':>6} {'AVG BUY':>10} {'LTP':>10} {'CURR SL':>11} {'T1 / T2':>20}")
            print("-" * 92)
            for p in open_pos:
                sym = p["symbol"]
                ltp = ltp_map.get(sym)
                ltp_str = f"₹{ltp:,.2f}" if ltp is not None else "N/A"
                t_str = f"₹{float(p['target_1']):.1f} / ₹{float(p['target_2']):.1f}"
                print(
                    f"{sym:<14} {p['status']:<14} {p['filled_qty']:>6} "
                    f"₹{float(p['avg_buy_price']):>9,.2f} {ltp_str:>10} "
                    f"₹{float(p['current_sl']):>10,.2f} {t_str:>20}"
                )
            print("-" * 92)
        else:
            print("  (none)")

        # Group 2: New Actionable Candidates (Not in Position)
        print(f"\n[CANDIDATE QUEUE - NEW] ({len(cands)})")
        if cands:
            print(f"{'RANK':>4} {'SYMBOL':<14} {'STATUS':<14} {'QTY':>6} {'LTP':>10} {'ENTRY ZONE':>20} {'INIT SL':>10}")
            print("-" * 85)
            for c in cands:
                sym = c["symbol"]
                ltp = ltp_map.get(sym)
                ltp_str = f"₹{ltp:,.2f}" if ltp is not None else "N/A"
                ez_str = f"₹{float(c['entry_min']):.1f} - ₹{float(c['entry_max']):.1f}"
                print(
                    f"{c['scan_rank']:>4} {sym:<14} {c['status']:<14} {c['recommended_qty']:>6} "
                    f"{ltp_str:>10} {ez_str:>20} ₹{float(c['initial_sl']):>9,.2f}"
                )
            print("-" * 85)
        else:
            print("  (none)")

        # Group 3: Already in Position (Fresh Scan Signal — Alert Only, No Duplicate Buy)
        print(f"\n[ALREADY IN POSITION - FRESH SIGNAL] ({len(held_cands)})")
        if held_cands:
            print(f"{'RANK':>4} {'SYMBOL':<14} {'POS STATUS':<14} {'HELD QTY':>8} {'AVG BUY':>10} {'LTP':>10} {'NEW ENTRY ZONE':>22}")
            print("-" * 92)
            for h in held_cands:
                sym = h["symbol"]
                ltp = ltp_map.get(sym)
                ltp_str = f"₹{ltp:,.2f}" if ltp is not None else "N/A"
                ez_str = f"₹{float(h['entry_min']):.1f} - ₹{float(h['entry_max']):.1f}"
                print(
                    f"{h['scan_rank']:>4} {sym:<14} {h['pos_status']:<14} {h['pos_qty']:>8} "
                    f"₹{float(h['pos_avg_buy']):>9,.2f} {ltp_str:>10} {ez_str:>22}"
                )
            print("-" * 92)
        else:
            print("  (none)")

    # --------------------------------------------------------------- entries
    def evaluate_entries(self, ltp_map: Dict[str, float]) -> None:
        self._ensure_db()
        open_pos = self.get_active_positions()
        cands = self.get_pending_candidates()
        held_cands = self.get_held_signal_candidates()
        acct = self.get_account_summary()

        max_slots = int(self.config["max_concurrent_slots"])
        sector_cap = int(self.config["sector_cap_max"])
        max_risk = float(self.config["max_risk_per_trade_inr"])
        is_dry = int(self.config["dry_run"])

        active_count = len(open_pos)
        open_symbols = {p["symbol"] for p in open_pos}
        sector_counts: Dict[str, int] = {}
        for p in open_pos:
            sec = p["sector"].strip().upper()
            sector_counts[sec] = sector_counts.get(sec, 0) + 1

        avail_cash = acct["available_cash"]
        cur = self.cn.cursor()

        try:
            # 1. Evaluate new candidates for Paper Buy + Live MTF Mirror
            for cand in cands:
                if active_count >= max_slots:
                    break

                sym = cand["symbol"]
                if sym in open_symbols:
                    continue

                ltp = ltp_map.get(sym)
                if ltp is None:
                    continue

                low = float(cand["entry_min"])
                high = float(cand["entry_max"])
                init_sl = float(cand["initial_sl"])

                if ltp <= init_sl:
                    cur.execute(
                        "UPDATE db_scan_candidates SET status = 'INVALIDATED' WHERE candidate_id = %s",
                        (cand["candidate_id"],),
                    )
                    self.cn.commit()
                    self.send_push_alert(
                        title=f"Setup Invalidated: {sym}",
                        message=f"LTP ₹{ltp:.2f} breached Initial SL ₹{init_sl:.2f} before entry.",
                        priority="low",
                        tags="warning",
                    )
                    continue

                if low <= ltp <= high:
                    sec_key = cand["sector"].strip().upper()
                    if sector_counts.get(sec_key, 0) >= sector_cap:
                        logger.info(f"Skipping {sym}: sector cap ({sector_cap}) reached for {cand['sector']}.")
                        continue

                    alloc_cap = min(float(cand["allocated_capital"]), avail_cash)
                    risk_per_share = max(0.5, ltp - init_sl)
                    qty = min(math.floor(alloc_cap / ltp), math.floor(max_risk / risk_per_share))
                    if qty < 1:
                        continue

                    deployed = round(qty * ltp, 2)
                    now_dt = now_ist()
                    order_ref = f"PAPER_BUY_{int(time.time())}"

                    cur.execute(
                        "UPDATE db_scan_candidates SET status = 'TRIGGERED' WHERE candidate_id = %s",
                        (cand["candidate_id"],),
                    )
                    cur.execute(
                        """
                        INSERT INTO db_positions
                            (strategy_id, candidate_id, security_id, symbol, sector, exchange, tier,
                             status, entry_date, initial_qty, filled_qty, avg_buy_price,
                             initial_sl, current_sl, target_1, target_1_exit_pct, target_2,
                             trailing_sl_pct, t1_booked, highest_ltp)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 'OPEN', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0, %s)
                        """,
                        (
                            self.strategy_id, cand["candidate_id"], cand["security_id"], sym,
                            cand["sector"], cand["exchange"], cand["tier"], now_dt.strftime("%Y-%m-%d"),
                            qty, qty, ltp, init_sl, init_sl, float(cand["target_1"]),
                            float(cand["target_1_exit_pct"]), float(cand["target_2"]),
                            float(self.config["trailing_sl_pct"]), ltp,
                        ),
                    )
                    pos_id = cur.lastrowid
                    cur.execute(
                        """
                        INSERT INTO db_trade_ledger
                            (strategy_id, position_id, exec_time, symbol, sector, side, action_reason,
                             qty, price, buy_price_ref, gross_value, realized_pnl, order_ref, is_dry_run)
                        VALUES (%s, %s, %s, %s, %s, 'BUY', 'PAPER_BUY', %s, %s, %s, %s, 0.00, %s, %s)
                        """,
                        (
                            self.strategy_id, pos_id, now_dt.strftime("%Y-%m-%d %H:%M:%S"),
                            sym, cand["sector"], qty, ltp, ltp, deployed, order_ref, is_dry,
                        ),
                    )
                    self.cn.commit()

                    avail_cash = round(avail_cash - deployed, 2)
                    active_count += 1
                    open_symbols.add(sym)
                    sector_counts[sec_key] = sector_counts.get(sec_key, 0) + 1

                    self.send_push_alert(
                        title=f"PAPER BUY: {sym} ({qty} qty)",
                        message=(
                            f"Entry: ₹{ltp:.2f} | Deployed: ₹{deployed:,.0f}\n"
                            f"SL: ₹{init_sl:.2f} | T1: ₹{cand['target_1']} | T2: ₹{cand['target_2']}\n"
                            f"Cash Left: ₹{avail_cash:,.0f}"
                        ),
                        priority="high",
                        tags="white_check_mark",
                    )

                    if self.dealer_allow_entry:
                        self.dealer.execute_buy(
                            symbol=sym,
                            qty=qty,
                            ref_price=ltp,
                            remark=f"rcpos{pos_id}",
                        )
                    else:
                        logger.info(
                            f"[DEALER] allow_entry=false in INI; skipped live MTF BUY {sym} ({qty} qty @ ₹{ltp:.2f})"
                        )

            # 2. Send remark alert (once per day) when already-held positions hit fresh scan entry zones
            today_str = now_ist().strftime("%Y-%m-%d")
            for h in held_cands:
                sym = h["symbol"]
                ltp = ltp_map.get(sym)
                if ltp is None:
                    continue

                low = float(h["entry_min"])
                high = float(h["entry_max"])
                dedup_key = f"{today_str}:{sym}"

                if low <= ltp <= high and dedup_key not in self.held_signal_alerted:
                    self.held_signal_alerted.add(dedup_key)
                    self.send_push_alert(
                        title=f"FRESH SIGNAL: {sym} (Already in position)",
                        message=(
                            f"LTP ₹{ltp:.2f} in new entry zone ₹{low:.1f}-₹{high:.1f} (Rank #{h['scan_rank']})\n"
                            f"Holding: {h['pos_qty']} qty @ ₹{float(h['pos_avg_buy']):.2f} ({h['pos_status']}) | "
                            f"Curr SL: ₹{float(h['pos_curr_sl']):.2f} (No duplicate buy)"
                        ),
                        priority="low",
                        tags="information_source",
                    )
        finally:
            cur.close()

    # ----------------------------------------------------------------- exits
    def evaluate_exits(self, ltp_map: Dict[str, float]) -> None:
        self._ensure_db()
        open_pos = self.get_active_positions()
        is_dry = int(self.config["dry_run"])
        intraday_buf = float(self.config["intraday_sl_buffer_pct"])
        cur = self.cn.cursor()

        try:
            for pos in open_pos:
                sym = pos["symbol"]
                ltp = ltp_map.get(sym)
                if ltp is None:
                    continue

                pid = pos["position_id"]
                rem_qty = int(pos["filled_qty"])
                avg_buy = float(pos["avg_buy_price"])
                curr_sl = float(pos["current_sl"])
                highest_ltp = float(pos["highest_ltp"])
                t1_booked = bool(pos["t1_booked"])
                t1 = float(pos["target_1"])
                t2 = float(pos["target_2"])
                trail_pct = float(pos["trailing_sl_pct"])
                now_dt = now_ist()
                now_sql = now_dt.strftime("%Y-%m-%d %H:%M:%S")

                if ltp > highest_ltp:
                    highest_ltp = ltp
                    if t1_booked:
                        new_trail_sl = round(highest_ltp * (1.0 - trail_pct), 2)
                        if new_trail_sl > curr_sl:
                            old_sl = curr_sl
                            curr_sl = new_trail_sl
                            cur.execute(
                                """
                                INSERT INTO db_sl_trail_log (position_id, changed_at, trigger_ltp, old_sl, new_sl, reason)
                                VALUES (%s, %s, %s, %s, %s, 'TRAIL_3.5PCT')
                                """,
                                (pid, now_sql, ltp, old_sl, curr_sl),
                            )
                            logger.info(
                                f"[TRAILING SL] {sym} (pos_id={pid}) | LTP Rs {ltp:.2f} | "
                                f"SL moved Rs {old_sl:.2f} -> Rs {curr_sl:.2f}"
                            )
                    cur.execute(
                        "UPDATE db_positions SET highest_ltp = %s, current_sl = %s WHERE position_id = %s",
                        (highest_ltp, curr_sl, pid),
                    )
                    self.cn.commit()

                hard_intraday_sl = round(curr_sl * (1.0 - intraday_buf), 2)
                sl_triggered = (ltp <= hard_intraday_sl) or (self.is_eod_sl_window() and ltp <= curr_sl)

                if sl_triggered:
                    reason = "Hard Intraday SL" if ltp <= hard_intraday_sl else "EOD 15:15 Closing SL"
                    gross = round(rem_qty * ltp, 2)
                    pnl = round((ltp - avg_buy) * rem_qty, 2)
                    order_ref = f"PAPER_SL_{int(time.time())}"

                    cur.execute(
                        """
                        UPDATE db_positions
                        SET filled_qty = 0, status = 'STOPPED_OUT',
                            realized_pnl = realized_pnl + %s, closed_date = %s
                        WHERE position_id = %s
                        """,
                        (pnl, now_dt.strftime("%Y-%m-%d"), pid),
                    )
                    cur.execute(
                        """
                        INSERT INTO db_trade_ledger
                            (strategy_id, position_id, exec_time, symbol, sector, side, action_reason,
                             qty, price, buy_price_ref, gross_value, realized_pnl, order_ref, is_dry_run)
                        VALUES (%s, %s, %s, %s, %s, 'SELL', %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            self.strategy_id, pid, now_sql, sym, pos["sector"], f"SELL ({reason})",
                            rem_qty, ltp, avg_buy, gross, pnl, order_ref, is_dry,
                        ),
                    )
                    self.cn.commit()

                    acct = self.get_account_summary()
                    self.send_push_alert(
                        title=f"PAPER SL EXIT: {sym} ({reason})",
                        message=(
                            f"Sold {rem_qty} @ ₹{ltp:.2f} (Avg Buy ₹{avg_buy:.2f})\n"
                            f"Trade P&L: ₹{pnl:+,.2f} | Total Realized P&L: ₹{acct['realized_pnl']:+,.2f}"
                        ),
                        priority="urgent",
                        tags="rotating_light",
                    )

                    if self.dealer_allow_exit:
                        self.dealer.execute_sell(
                            symbol=sym,
                            qty=rem_qty,
                            ref_price=ltp,
                            reason=reason,
                            remark=f"rcsl{pid}",
                        )
                    else:
                        logger.info(
                            f"[DEALER] allow_exit=false in INI; skipped live MTF SELL {sym} ({reason})"
                        )
                    continue

                if not t1_booked and ltp >= t1:
                    sell_qty = max(1, math.floor(rem_qty * float(pos["target_1_exit_pct"])))
                    new_rem_qty = rem_qty - sell_qty
                    gross = round(sell_qty * ltp, 2)
                    pnl = round((ltp - avg_buy) * sell_qty, 2)
                    new_sl = avg_buy if pos["move_sl_be_after_t1"] else curr_sl
                    new_status = "PARTIAL_EXIT" if new_rem_qty > 0 else "CLOSED"
                    order_ref = f"PAPER_T1_{int(time.time())}"

                    cur.execute(
                        """
                        UPDATE db_positions
                        SET filled_qty = %s, t1_booked = 1, current_sl = %s,
                            status = %s, realized_pnl = realized_pnl + %s
                        WHERE position_id = %s
                        """,
                        (new_rem_qty, new_sl, new_status, pnl, pid),
                    )
                    if new_sl != curr_sl:
                        cur.execute(
                            """
                            INSERT INTO db_sl_trail_log (position_id, changed_at, trigger_ltp, old_sl, new_sl, reason)
                            VALUES (%s, %s, %s, %s, %s, 'T1_BREAKEVEN')
                            """,
                            (pid, now_sql, ltp, curr_sl, new_sl),
                        )
                    cur.execute(
                        """
                        INSERT INTO db_trade_ledger
                            (strategy_id, position_id, exec_time, symbol, sector, side, action_reason,
                             qty, price, buy_price_ref, gross_value, realized_pnl, order_ref, is_dry_run)
                        VALUES (%s, %s, %s, %s, %s, 'SELL', 'SELL (Target 1 - 50%)', %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            self.strategy_id, pid, now_sql, sym, pos["sector"],
                            sell_qty, ltp, avg_buy, gross, pnl, order_ref, is_dry,
                        ),
                    )
                    self.cn.commit()

                    self.send_push_alert(
                        title=f"TARGET 1 HIT: {sym} (+₹{pnl:,.0f})",
                        message=(
                            f"Booked {sell_qty} qty @ ₹{ltp:.2f} | Remaining: {new_rem_qty} qty\n"
                            f"SL moved to Breakeven: ₹{new_sl:.2f} | Trailing 3.5% active"
                        ),
                        priority="high",
                        tags="moneybag",
                    )

                    if self.dealer_allow_exit:
                        self.dealer.execute_sell(
                            symbol=sym,
                            qty=sell_qty,
                            ref_price=ltp,
                            reason="Target 1 (50%)",
                            remark=f"rct1{pid}",
                        )
                    else:
                        logger.info(
                            f"[DEALER] allow_exit=false in INI; skipped live MTF SELL {sym} (Target 1)"
                        )
                    continue

                if ltp >= t2:
                    gross = round(rem_qty * ltp, 2)
                    pnl = round((ltp - avg_buy) * rem_qty, 2)
                    order_ref = f"PAPER_T2_{int(time.time())}"

                    cur.execute(
                        """
                        UPDATE db_positions
                        SET filled_qty = 0, status = 'TARGET_ACHIEVED',
                            realized_pnl = realized_pnl + %s, closed_date = %s
                        WHERE position_id = %s
                        """,
                        (pnl, now_dt.strftime("%Y-%m-%d"), pid),
                    )
                    cur.execute(
                        """
                        INSERT INTO db_trade_ledger
                            (strategy_id, position_id, exec_time, symbol, sector, side, action_reason,
                             qty, price, buy_price_ref, gross_value, realized_pnl, order_ref, is_dry_run)
                        VALUES (%s, %s, %s, %s, %s, 'SELL', 'SELL (Target 2 Full)', %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            self.strategy_id, pid, now_sql, sym, pos["sector"],
                            rem_qty, ltp, avg_buy, gross, pnl, order_ref, is_dry,
                        ),
                    )
                    self.cn.commit()

                    acct = self.get_account_summary()
                    self.send_push_alert(
                        title=f"TARGET 2 ACHIEVED: {sym} (+₹{pnl:,.0f})",
                        message=(
                            f"Closed remaining {rem_qty} qty @ ₹{ltp:.2f}\n"
                            f"Total Realized P&L: ₹{acct['realized_pnl']:+,.2f}"
                        ),
                        priority="high",
                        tags="trophy",
                    )

                    if self.dealer_allow_exit:
                        self.dealer.execute_sell(
                            symbol=sym,
                            qty=rem_qty,
                            ref_price=ltp,
                            reason="Target 2 Full",
                            remark=f"rct2{pid}",
                        )
                    else:
                        logger.info(
                            f"[DEALER] allow_exit=false in INI; skipped live MTF SELL {sym} (Target 2)"
                        )
        finally:
            cur.close()

    # ----------------------------------------------------------- EOD summary
    def send_eod_summary_if_due(self, ltp_map: Dict[str, float]) -> None:
        today_dt = now_ist()
        today_str = today_dt.strftime("%Y-%m-%d")
        summary_t = datetime.strptime("15:20", "%H:%M").time()

        if today_dt.time() >= summary_t and self.eod_summary_sent_date != today_str:
            open_pos = self.get_active_positions()
            acct = self.get_account_summary()
            unrealized = 0.0
            open_lines = []
            stale_symbols = []

            for p in open_pos:
                sym = p["symbol"]
                qty = int(p["filled_qty"])
                buy_p = float(p["avg_buy_price"])
                ltp = ltp_map.get(sym, buy_p)
                u_pnl = (ltp - buy_p) * qty
                unrealized += u_pnl
                open_lines.append(f"{sym}: {qty}q @ ₹{ltp:.1f} ({u_pnl:+,.0f})")

                if not p["t1_booked"] and p["entry_date"]:
                    days_held = (today_dt.date() - p["entry_date"]).days
                    if days_held >= 21:
                        stale_symbols.append(f"{sym} ({days_held}d)")

            total_equity = round(acct["available_cash"] + acct["deployed_capital"] + unrealized, 2)
            cur = self.cn.cursor()
            cur.execute(
                """
                INSERT INTO db_eod_portfolio_log
                    (strategy_id, trade_date, available_cash, deployed_capital, realized_pnl_cum,
                     unrealized_pnl, total_equity, open_positions_cnt, stale_positions_cnt)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    available_cash = VALUES(available_cash),
                    deployed_capital = VALUES(deployed_capital),
                    realized_pnl_cum = VALUES(realized_pnl_cum),
                    unrealized_pnl = VALUES(unrealized_pnl),
                    total_equity = VALUES(total_equity),
                    open_positions_cnt = VALUES(open_positions_cnt),
                    stale_positions_cnt = VALUES(stale_positions_cnt)
                """,
                (
                    self.strategy_id, today_str, acct["available_cash"], acct["deployed_capital"],
                    acct["realized_pnl"], round(unrealized, 2), total_equity, len(open_pos), len(stale_symbols),
                ),
            )
            self.cn.commit()
            cur.close()

            self.eod_summary_sent_date = today_str
            summary_body = (
                f"Realized P&L: ₹{acct['realized_pnl']:+,.2f}\n"
                f"Unrealized P&L: ₹{unrealized:+,.2f}\n"
                f"Cash Balance: ₹{acct['available_cash']:,.0f}\n"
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
        poll_sec = max(5, int(self.config.get("poll_interval_sec", 30)))
        self.send_startup_alert()

        open_pos = self.get_active_positions()
        cands = self.get_pending_candidates()
        held_cands = self.get_held_signal_candidates()
        initial_ltp = self.fetch_batch_ltp(open_pos, cands, held_cands)
        self.print_cycle_snapshot(initial_ltp, open_pos, cands, held_cands)

        was_market_open = self.is_market_open()

        while True:
            try:
                self.config = self._load_strategy_config()
                self._sync_runtime_ini()
                self.send_hourly_heartbeat_if_due()

                market_open = self.is_market_open()
                if market_open:
                    if not was_market_open:
                        # Re-verify ICICI Direct dealer session right as NSE opens
                        self.dealer._init_breeze()
                        ic_ok, ic_detail = self.dealer.check_session()
                        self.dealer.notify(
                            title=f"Market Open: ICICI Dealer {'READY' if ic_ok else 'NOT READY'}",
                            message=f"{ic_detail} | entry={self.dealer_allow_entry}, exit={self.dealer_allow_exit}",
                            priority="high" if ic_ok else "urgent",
                            tags="bell" if ic_ok else "rotating_light",
                        )
                    was_market_open = True

                    open_pos = self.get_active_positions()
                    cands = self.get_pending_candidates()
                    held_cands = self.get_held_signal_candidates()
                    ltp_map = self.fetch_batch_ltp(open_pos, cands, held_cands)
                    if ltp_map:
                        self.print_cycle_snapshot(ltp_map, open_pos, cands, held_cands)
                        self.evaluate_exits(ltp_map)
                        self.evaluate_entries(ltp_map)
                        self.send_eod_summary_if_due(ltp_map)
                else:
                    was_market_open = False
                    logger.info(
                        f"NSE closed ({now_ist().strftime('%H:%M:%S')} IST). Waiting..."
                    )
            except KeyboardInterrupt:
                logger.info("Paper bot stopped by user.")
                break
            except Exception as e:
                logger.exception(f"Loop error: {e}")

            time.sleep(poll_sec)


if __name__ == "__main__":
    args = set(sys.argv[1:])
    bot = KitePaperBotDB()

    if "--skip-check" not in args:
        ready = bot.run_startup_diagnostics()
        if "--check" in args:
            sys.exit(0 if ready else 1)
        if not ready:
            logger.error("Startup diagnostics failed - bot NOT started.")
            sys.exit(1)
    elif "--check" in args:
        print("--check and --skip-check cannot be combined.")
        sys.exit(2)

    bot.run()