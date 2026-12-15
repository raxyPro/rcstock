"""
h100sma_trading.py
Hourly 100-SMA Paper-Trading & Mobile Push Alert Bot (Zerodha Kite Connect).

Features:
- Reads watchlist & optional Support/Resistance levels from `h100sma_trading.json`.
- Auto-resolves active near-month MCX futures (e.g., GOLDM, CRUDEOILM) daily.
- Runs every 15 minutes during NSE (09:15 - 15:30 IST) and MCX (09:00 - 23:30 IST).
- Fetches 60-minute historical candles (~48 calendar days) to compute:
  - 100-period Hourly SMA (`SMA100`)
  - 14-period Wilder RSI (`RSI14`)
  - 20-period Hourly Average Volume (`VOL_SMA20`) & Volume Ratio
- Evaluates 4 Core Signal Conditions:
  1. Resistance (R1 / R2) Breakout (LTP > Resistance) + SMA100, RSI & Volume confirmation
  2. Support Breakdown (LTP < Support) + SMA100, RSI & Volume confirmation
  3. 100-SMA Breakout / Breakdown (>= 1.0% above or below Hourly 100 SMA)
  4. Support / Resistance Bounce at 100 SMA (wick/shadow rejection or green/red candle
     touching/near 100 SMA)
- Executes paper LONG/SHORT trades (skipping spot indices where `paper_trade: false`)
  with configurable SL/Target and logs all activity to `h100sma_trading.log` and
  `h100sma_paper_ledger.json`.

Usage:
    python h100sma_trading.py              # diagnostics, then run every 15 min
    python h100sma_trading.py --check      # diagnostics only
    python h100sma_trading.py --skip-check # skip diagnostics
    python h100sma_trading.py --once       # run a single scan cycle immediately
"""

import json
import logging
import math
import os
import platform
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
from kiteconnect import KiteConnect


# ---------------------------------------------------------------------- ENV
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


def _resolve_config_file() -> str:
    explicit = (_local_boot.get("H100_CONFIG_FILE") or os.getenv("H100_CONFIG_FILE", "")).strip()
    if explicit:
        return explicit
    for candidate in (
        os.path.join(SCRIPT_DIR, "h100sma_trading.json"),
        os.path.join(BASE_DIR, "h100sma_trading.json"),
        os.path.join(BASE_DIR, "market", "h100sma_trading.json"),
    ):
        if os.path.exists(candidate):
            return candidate
    return os.path.join(SCRIPT_DIR, "h100sma_trading.json")


def _resolve_ledger_file() -> str:
    explicit = (_local_boot.get("H100_LEDGER_FILE") or os.getenv("H100_LEDGER_FILE", "")).strip()
    if explicit:
        return explicit
    local_ledger = os.path.join(SCRIPT_DIR, "h100sma_paper_ledger.json")
    if os.path.exists(local_ledger):
        return local_ledger
    if DATA_DIR and os.path.isdir(DATA_DIR):
        return os.path.join(DATA_DIR, "h100sma_paper_ledger.json")
    return local_ledger


def _resolve_log_file() -> str:
    explicit = (_local_boot.get("H100_LOG_FILE") or os.getenv("H100_LOG_FILE", "")).strip()
    if explicit:
        return explicit
    if DATA_DIR and os.path.isdir(DATA_DIR):
        log_dir = os.path.join(DATA_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        return os.path.join(log_dir, "h100sma_trading.log")
    return os.path.join(SCRIPT_DIR, "h100sma_trading.log")


BROKER_SESSION = _resolve_broker_session_path()
CONFIG_FILE = _resolve_config_file()
LEDGER_FILE = _resolve_ledger_file()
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
logger = logging.getLogger("h100sma_trading")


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


class Hourly100SMABot:
    def __init__(self, config_path: str = CONFIG_FILE, ledger_path: str = LEDGER_FILE):
        self.local_cfg = load_env(LOCAL_ENV)
        self.market_cfg = {**load_env(MARKET_ENV), **load_env(LIBS_ENV)}

        self.base_dir = self._get_local_cfg("BASE_DIR", BASE_DIR)
        self.data_dir = self._get_local_cfg("DATA_DIR", DATA_DIR)
        self.broker_session_path = _resolve_broker_session_path()

        self.config_path = config_path
        self.ledger_path = ledger_path
        self.cfg = self._load_config()
        self.ledger = self._load_ledger()

        # Notification queue read from local .env (NTFY_TOPIC_H100 first)
        self.ntfy_topic = (
            self._get_local_cfg("NTFY_TOPIC_H100")
            or self._get_local_cfg("NTFY_H100_TOPIC")
            or self._get_local_cfg("NTFY_QUEUE")
            or self._get_cfg("NTFY_TOPIC")
        )
        self.tg_token = self._get_local_cfg("TELEGRAM_BOT_TOKEN") or self._get_cfg("TELEGRAM_BOT_TOKEN")
        self.tg_chat_id = self._get_local_cfg("TELEGRAM_CHAT_ID") or self._get_cfg("TELEGRAM_CHAT_ID")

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

        self.instrument_tokens: Dict[str, int] = {}
        self.resolved_symbols: Dict[str, str] = {}
        self._tokens_loaded_date: str = ""
        # Deduplication map: { "RELIANCE:SMA100_UP": "2026-12-14 11:00" }
        self.alert_cooldown: Dict[str, str] = {}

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

    # ------------------------------------------------------------ Config/IO
    def _load_config(self) -> Dict[str, Any]:
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Watchlist JSON not found: {self.config_path}")
        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _load_ledger(self) -> Dict[str, Any]:
        if os.path.exists(self.ledger_path):
            with open(self.ledger_path, "r", encoding="utf-8") as f:
                return json.load(f)
        default_ledger = {
            "initial_capital": float(self.cfg.get("capital_inr", 500000)),
            "realized_pnl": 0.0,
            "open_positions": [],
            "closed_trades": [],
        }
        self._save_ledger(default_ledger)
        return default_ledger

    def _save_ledger(self, data: Optional[Dict[str, Any]] = None) -> None:
        if data is not None:
            self.ledger = data
        with open(self.ledger_path, "w", encoding="utf-8") as f:
            json.dump(self.ledger, f, indent=2, default=str)

    # ------------------------------------------------------------------ Kite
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

    def resolve_instrument_tokens(self, force_refresh: bool = False) -> None:
        stocks = self.cfg.get("stocks", [])
        today = now_ist().date()
        today_str = today.strftime("%Y-%m-%d")

        # Re-apply cached resolutions if already fetched today
        if (
            not force_refresh
            and self._tokens_loaded_date == today_str
            and self.instrument_tokens
        ):
            for s in stocks:
                exch = s.get("exchange", "NSE").upper()
                base_sym = s["symbol"].strip().upper()
                cache_key = f"{exch}:{base_sym}"
                if cache_key in self.resolved_symbols:
                    s["resolved_symbol"] = self.resolved_symbols[cache_key]
            return

        exchanges = {s.get("exchange", "NSE").upper() for s in stocks}
        exact_lookup: Dict[str, int] = {}
        mcx_futs: Dict[str, List[Dict[str, Any]]] = {}

        for exch in exchanges:
            logger.info(f"Loading Kite instrument master for {exch}...")
            inst_list = self.kite.instruments(exch)
            for item in inst_list:
                tsym = item["tradingsymbol"]
                exact_lookup[f"{exch}:{tsym}"] = int(item["instrument_token"])

                if exch == "MCX" and item.get("instrument_type") == "FUT":
                    exp = item.get("expiry")
                    if exp and exp >= today:
                        mcx_futs.setdefault(item["name"].upper(), []).append(item)

        self.instrument_tokens.clear()
        self.resolved_symbols.clear()

        for s in stocks:
            exch = s.get("exchange", "NSE").upper()
            base_sym = s["symbol"].strip().upper()
            cache_key = f"{exch}:{base_sym}"

            if s.get("auto_near_future"):
                contracts = sorted(mcx_futs.get(base_sym, []), key=lambda x: x["expiry"])
                if contracts:
                    near = contracts[0]
                    resolved_sym = near["tradingsymbol"]
                    s["resolved_symbol"] = resolved_sym
                    self.resolved_symbols[cache_key] = resolved_sym
                    self.instrument_tokens[f"{exch}:{resolved_sym}"] = int(near["instrument_token"])
                    logger.info(f"Resolved {base_sym} -> {exch}:{resolved_sym} (Expiry: {near['expiry']})")
                else:
                    logger.warning(f"No active MCX future found for {base_sym}")
            else:
                s["resolved_symbol"] = base_sym
                self.resolved_symbols[cache_key] = base_sym
                if cache_key in exact_lookup:
                    self.instrument_tokens[cache_key] = exact_lookup[cache_key]
                else:
                    logger.warning(f"Instrument token not found for {cache_key}")

        self._tokens_loaded_date = today_str

    # ---------------------------------------------------------- Diagnostics
    def run_startup_diagnostics(self) -> bool:
        results: List[Tuple[str, str, str, bool]] = []

        def report(ok: bool, name: str, detail: str = "", critical: bool = True, warn: bool = False) -> bool:
            status = "PASS" if ok else ("WARN" if (warn or not critical) else "FAIL")
            results.append((status, name, detail, critical))
            print(f" [{status}] {name:<26} {detail}")
            return ok

        print("\n" + "=" * 78)
        print(" STARTUP DIAGNOSTICS  (Hourly 100-SMA Paper Trading Bot)")
        print("=" * 78)

        ist_now = now_ist()
        report(True, "Machine", f"{platform.node()} | Python {platform.python_version()}")
        report(os.path.exists(LOCAL_ENV), "LOCAL_ENV", LOCAL_ENV, critical=False)
        report(os.path.isdir(self.base_dir), "BASE_DIR", self.base_dir, critical=False)
        report(os.path.isdir(self.data_dir), "DATA_DIR", self.data_dir, critical=False)
        report(os.path.exists(LIBS_ENV), "LIBS_ENV", LIBS_ENV, critical=False)
        report(os.path.exists(self.broker_session_path), "BROKER_SESSION", self.broker_session_path)
        report(
            os.path.exists(self.config_path),
            "Watchlist JSON",
            f"{self.config_path} ({len(self.cfg.get('stocks', []))} symbols)",
        )
        report(True, "Ledger File", self.ledger_path, critical=False)
        report(True, "Log File", LOG_FILE, critical=False)
        report(bool(self.ntfy_topic), "Notification Queue", self.ntfy_topic or "NTFY_TOPIC_H100 not set", critical=False)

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

        if creds_ok and net_ok:
            try:
                profile = self.kite.profile()
                report(True, "Kite login (profile)", f"{profile.get('user_name', '?')} ({profile.get('user_id', '?')})")
                self.resolve_instrument_tokens(force_refresh=True)
                report(
                    len(self.instrument_tokens) > 0,
                    "Instrument Tokens",
                    f"Resolved {len(self.instrument_tokens)}/{len(self.cfg.get('stocks', []))} symbols",
                )
            except Exception as e:
                report(False, "Kite login / tokens", f"{type(e).__name__}: {e}")
        else:
            report(False, "Kite login (profile)", "skipped")

        crit_fail = [r for r in results if r[0] == "FAIL"]
        print("=" * 78)
        print(" RESULT: READY" if not crit_fail else f" RESULT: NOT READY ({len(crit_fail)} failures)")
        print("=" * 78 + "\n")
        return not crit_fail

    # --------------------------------------------------------- Notifications
    def _ntfy_post(self, title: str, message: str, priority: str, tags: str) -> Tuple[bool, str]:
        safe_title = title.replace("₹", "Rs ").encode("ascii", "ignore").decode().strip() or "H100SMA Alert"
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

    def send_alert(
        self,
        alert_key: str,
        candle_stamp: str,
        title: str,
        message: str,
        priority: str = "default",
        tags: str = "chart_with_upwards_trend",
    ) -> None:
        # Prevent duplicate spam within the same hourly candle
        if self.alert_cooldown.get(alert_key) == candle_stamp:
            logger.debug(f"Suppressed duplicate alert for {alert_key} on candle {candle_stamp}")
            return

        self.alert_cooldown[alert_key] = candle_stamp
        logger.info(f"[ALERT] {title} | {message.replace(chr(10), ' ; ')}")

        if self.ntfy_topic:
            ok, detail = self._ntfy_post(title, message, priority, tags)
            if not ok:
                logger.error(f"ntfy push failed: {detail}")

        if self.tg_token and self.tg_chat_id:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                    json={"chat_id": self.tg_chat_id, "text": f"*{title}*\n{message}", "parse_mode": "Markdown"},
                    timeout=10,
                )
            except Exception as e:
                logger.error(f"Telegram push failed: {e}")

    def send_startup_alert(self, mode_label: str = "LOOP") -> None:
        """Unconditionally sends a high-priority startup push alert on every launch."""
        now_dt = now_ist()
        stocks = self.cfg.get("stocks", [])
        symbols_preview = ", ".join(
            s.get("resolved_symbol", s["symbol"]).strip().upper() for s in stocks[:8]
        )
        if len(stocks) > 8:
            symbols_preview += f" (+{len(stocks) - 8} more)"

        open_cnt = len(self.ledger.get("open_positions", []))
        rpnl = float(self.ledger.get("realized_pnl", 0.0))
        interval_min = max(1, int(self.cfg.get("check_interval_minutes", 15)))

        title = f"H100SMA Bot RUNNING ({mode_label})"
        message = (
            f"Host: {platform.node()} | Time: {now_dt.strftime('%Y-%m-%d %H:%M:%S IST')}\n"
            f"Queue: {self.ntfy_topic or 'NONE'} | Interval: {interval_min}m\n"
            f"Watchlist ({len(stocks)}): {symbols_preview or 'None'}\n"
            f"Open Trades: {open_cnt} | Realized P&L: ₹{rpnl:+,.2f}"
        )

        logger.info(f"[STARTUP ALERT] {title} | {message.replace(chr(10), ' ; ')}")

        if self.ntfy_topic:
            ok, detail = self._ntfy_post(title, message, priority="high", tags="rocket")
            if not ok:
                logger.error(f"Startup ntfy push failed: {detail}")
        else:
            logger.warning("Startup alert skipped for ntfy: NTFY_TOPIC_H100 is empty in .env")

        if self.tg_token and self.tg_chat_id:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                    json={"chat_id": self.tg_chat_id, "text": f"*{title}*\n{message}", "parse_mode": "Markdown"},
                    timeout=10,
                )
            except Exception as e:
                logger.error(f"Startup Telegram push failed: {e}")

    # -------------------------------------------------- Indicators & Candles
    @staticmethod
    def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)
        avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        return 100.0 - (100.0 / (1.0 + rs))

    def fetch_hourly_indicators(self, token: Optional[int]) -> Optional[pd.DataFrame]:
        if not token:
            return None

        sma_period = int(self.cfg.get("sma_period", 100))
        rsi_period = int(self.cfg.get("rsi_period", 14))

        to_dt = now_ist()
        # ~48 days of 60-minute candles guarantees >= 180-220 bars for clean 100 SMA & RSI
        from_dt = to_dt - timedelta(days=48)

        candles = self.kite.historical_data(
            instrument_token=token,
            from_date=from_dt.strftime("%Y-%m-%d %H:%M:%S"),
            to_date=to_dt.strftime("%Y-%m-%d %H:%M:%S"),
            interval="60minute",
        )
        if not candles or len(candles) < sma_period + 2:
            return None

        df = pd.DataFrame(candles)
        df["sma100"] = df["close"].rolling(window=sma_period).mean()
        df["rsi14"] = self.compute_rsi(df["close"], period=rsi_period)
        df["vol_sma20"] = df["volume"].rolling(window=20).mean()
        return df

    # --------------------------------------------------- Signal Evaluation
    def analyze_symbol(self, stock_cfg: Dict[str, Any], ltp: float) -> Dict[str, Any]:
        exch = stock_cfg.get("exchange", "NSE").upper()
        sym = stock_cfg.get("resolved_symbol", stock_cfg["symbol"]).strip().upper()
        key = f"{exch}:{sym}"
        token = self.instrument_tokens.get(key)

        support = float(stock_cfg["support"]) if stock_cfg.get("support") is not None else None
        resistance = float(stock_cfg["resistance"]) if stock_cfg.get("resistance") is not None else None
        resistance_2 = float(stock_cfg["resistance_2"]) if stock_cfg.get("resistance_2") is not None else None

        buf_pct = float(self.cfg.get("sma_breakout_buffer_pct", 1.0)) / 100.0
        touch_tol_pct = float(self.cfg.get("sma_touch_tolerance_pct", 0.35)) / 100.0

        df = self.fetch_hourly_indicators(token)
        if df is None:
            logger.warning(f"{sym}: insufficient hourly candles for 100 SMA.")
            return {}

        curr = df.iloc[-1]
        prev = df.iloc[-2]

        sma100 = float(curr["sma100"])
        prev_sma100 = float(prev["sma100"])
        rsi14 = float(curr["rsi14"]) if not pd.isna(curr["rsi14"]) else 50.0
        vol_curr = float(curr["volume"])
        vol_avg = (
            float(curr["vol_sma20"])
            if not pd.isna(curr["vol_sma20"]) and curr["vol_sma20"] > 0
            else max(1.0, vol_curr)
        )
        vol_ratio = round(vol_curr / vol_avg, 2)

        c_open = float(curr["open"])
        c_high = float(curr["high"])
        c_low = float(curr["low"])
        c_close = float(ltp)  # Real-time LTP for current forming hourly candle
        candle_stamp = str(curr["date"])

        # Contextual interpretations
        sma_diff_pct = ((c_close - sma100) / sma100) * 100.0
        sma_pos = (
            f"ABOVE 100-SMA ({sma_diff_pct:+.2f}%)"
            if c_close >= sma100
            else f"BELOW 100-SMA ({sma_diff_pct:+.2f}%)"
        )

        if rsi14 >= 60:
            rsi_state = f"Bullish ({rsi14:.1f})"
        elif rsi14 <= 40:
            rsi_state = f"Bearish ({rsi14:.1f})"
        else:
            rsi_state = f"Neutral ({rsi14:.1f})"

        vol_state = (
            "N/A (Spot Index)"
            if vol_curr == 0
            else (f"High ({vol_ratio:.2f}x avg)" if vol_ratio >= 1.25 else f"Normal ({vol_ratio:.2f}x avg)")
        )
        vol_confirmed = True if vol_curr == 0 else (vol_ratio >= 1.1)

        signals: List[Dict[str, str]] = []

        # ------------------------------------------------------------------
        # RULE 1: Support / Resistance (R1 & R2) Break Up or Down
        # ------------------------------------------------------------------
        if resistance is not None and c_close > resistance and float(prev["close"]) <= resistance:
            confirmed = (c_close > sma100) and (rsi14 > 55) and vol_confirmed
            tag_txt = "CONFIRMED" if confirmed else "UNCONFIRMED"
            signals.append({
                "code": "RES_BREAKUP",
                "direction": "LONG" if confirmed else "WATCH",
                "title": f"{sym}: Resistance Break UP ({tag_txt})",
                "detail": (
                    f"LTP ₹{c_close:.2f} broke Resistance ₹{resistance:.2f}\n"
                    f"100-SMA (₹{sma100:.2f}): {sma_pos}\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        if resistance_2 is not None and c_close > resistance_2 and float(prev["close"]) <= resistance_2:
            confirmed = (c_close > sma100) and (rsi14 > 55) and vol_confirmed
            tag_txt = "CONFIRMED" if confirmed else "UNCONFIRMED"
            signals.append({
                "code": "RES2_BREAKUP",
                "direction": "LONG" if confirmed else "WATCH",
                "title": f"{sym}: Resistance-2 Break UP ({tag_txt})",
                "detail": (
                    f"LTP ₹{c_close:.2f} broke R2 ₹{resistance_2:.2f}\n"
                    f"100-SMA (₹{sma100:.2f}): {sma_pos}\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        if support is not None and c_close < support and float(prev["close"]) >= support:
            confirmed = (c_close < sma100) and (rsi14 < 45) and vol_confirmed
            tag_txt = "CONFIRMED" if confirmed else "UNCONFIRMED"
            signals.append({
                "code": "SUP_BREAKDOWN",
                "direction": "SHORT" if confirmed else "WATCH",
                "title": f"{sym}: Support Break DOWN ({tag_txt})",
                "detail": (
                    f"LTP ₹{c_close:.2f} broke Support ₹{support:.2f}\n"
                    f"100-SMA (₹{sma100:.2f}): {sma_pos}\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        # ------------------------------------------------------------------
        # RULE 2: 100-SMA Broken Either Side AND >= 1% Above or Below It
        # ------------------------------------------------------------------
        upper_1pct = sma100 * (1.0 + buf_pct)
        lower_1pct = sma100 * (1.0 - buf_pct)

        if c_close >= upper_1pct and float(prev["close"]) < prev_sma100 * (1.0 + buf_pct):
            signals.append({
                "code": "SMA100_BREAK_UP_1PCT",
                "direction": "LONG",
                "title": f"{sym}: 100-SMA Bullish Break (+{sma_diff_pct:.2f}%)",
                "detail": (
                    f"LTP ₹{c_close:.2f} is >=1% above Hourly 100-SMA (₹{sma100:.2f})\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        if c_close <= lower_1pct and float(prev["close"]) > prev_sma100 * (1.0 - buf_pct):
            signals.append({
                "code": "SMA100_BREAK_DOWN_1PCT",
                "direction": "SHORT",
                "title": f"{sym}: 100-SMA Bearish Break ({sma_diff_pct:.2f}%)",
                "detail": (
                    f"LTP ₹{c_close:.2f} is >=1% below Hourly 100-SMA (₹{sma100:.2f})\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        # ------------------------------------------------------------------
        # RULE 3: Support / Resistance Taken at 100-SMA
        # (Shadow/wick rejection OR green/red candle touching/near 100 SMA)
        # ------------------------------------------------------------------
        candle_range = max(0.05, c_high - c_low)
        body_low = min(c_open, c_close)
        body_high = max(c_open, c_close)
        lower_shadow = body_low - c_low
        upper_shadow = c_high - body_high
        is_green = c_close > c_open
        is_red = c_close < c_open

        near_band = sma100 * touch_tol_pct

        touched_support_sma = (c_low <= sma100 + near_band) and (c_close >= sma100 - near_band * 0.5)
        bullish_wick = lower_shadow >= (0.40 * candle_range)
        if touched_support_sma and (bullish_wick or is_green):
            pattern = (
                "Lower Shadow Rejection + Green"
                if (bullish_wick and is_green)
                else ("Lower Shadow Rejection" if bullish_wick else "Green Candle Near/Touch")
            )
            signals.append({
                "code": "SMA100_SUPPORT_BOUNCE",
                "direction": "LONG",
                "title": f"{sym}: Support Taken at 100-SMA",
                "detail": (
                    f"Pattern: {pattern} at 100-SMA ₹{sma100:.2f}\n"
                    f"Candle O:{c_open:.2f} H:{c_high:.2f} L:{c_low:.2f} C:{c_close:.2f}\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        touched_res_sma = (c_high >= sma100 - near_band) and (c_close <= sma100 + near_band * 0.5)
        bearish_wick = upper_shadow >= (0.40 * candle_range)
        if touched_res_sma and (bearish_wick or is_red):
            pattern = (
                "Upper Shadow Rejection + Red"
                if (bearish_wick and is_red)
                else ("Upper Shadow Rejection" if bearish_wick else "Red Candle Near/Touch")
            )
            signals.append({
                "code": "SMA100_RESISTANCE_REJECT",
                "direction": "SHORT",
                "title": f"{sym}: Resistance Taken at 100-SMA",
                "detail": (
                    f"Pattern: {pattern} at 100-SMA ₹{sma100:.2f}\n"
                    f"Candle O:{c_open:.2f} H:{c_high:.2f} L:{c_low:.2f} C:{c_close:.2f}\n"
                    f"RSI(14): {rsi_state} | Volume: {vol_state}"
                ),
            })

        for sig in signals:
            self.send_alert(
                alert_key=f"{sym}:{sig['code']}",
                candle_stamp=candle_stamp,
                title=sig["title"],
                message=sig["detail"],
                priority="high" if sig["direction"] in ("LONG", "SHORT") else "default",
                tags="rotating_light" if sig["direction"] == "SHORT" else "chart_with_upwards_trend",
            )

        res_display = (
            f"{resistance}/{resistance_2}"
            if (resistance is not None and resistance_2 is not None)
            else (f"{resistance}" if resistance is not None else "-")
        )

        return {
            "symbol": sym,
            "exchange": exch,
            "paper_trade": stock_cfg.get("paper_trade", True),
            "ltp": c_close,
            "sma100": round(sma100, 2),
            "sma_diff_pct": round(sma_diff_pct, 2),
            "rsi14": round(rsi14, 1),
            "vol_ratio": vol_ratio,
            "support": support,
            "resistance_display": res_display,
            "signals": signals,
        }

    # ------------------------------------------------ Paper Trade Execution
    def manage_paper_positions(self, ltp_map: Dict[str, float]) -> None:
        open_pos = self.ledger.get("open_positions", [])
        if not open_pos:
            return

        still_open = []
        now_str = now_ist().strftime("%Y-%m-%d %H:%M:%S")

        for pos in open_pos:
            sym = pos["symbol"]
            ltp = ltp_map.get(sym)
            if ltp is None:
                still_open.append(pos)
                continue

            side = pos["side"]  # LONG or SHORT
            qty = int(pos["qty"])
            entry = float(pos["entry_price"])
            sl = float(pos["sl"])
            target = float(pos["target"])

            exit_reason = None
            if side == "LONG":
                if ltp <= sl:
                    exit_reason = "SL_HIT"
                elif ltp >= target:
                    exit_reason = "TARGET_HIT"
            else:  # SHORT
                if ltp >= sl:
                    exit_reason = "SL_HIT"
                elif ltp <= target:
                    exit_reason = "TARGET_HIT"

            if exit_reason:
                pnl = round((ltp - entry) * qty if side == "LONG" else (entry - ltp) * qty, 2)
                self.ledger["realized_pnl"] = round(float(self.ledger["realized_pnl"]) + pnl, 2)
                pos["exit_time"] = now_str
                pos["exit_price"] = ltp
                pos["exit_reason"] = exit_reason
                pos["realized_pnl"] = pnl
                self.ledger["closed_trades"].append(pos)

                self.send_alert(
                    alert_key=f"EXIT:{sym}:{pos['position_id']}",
                    candle_stamp=now_str,
                    title=f"PAPER EXIT ({exit_reason}): {sym}",
                    message=(
                        f"{side} {qty} qty | Entry ₹{entry:.2f} -> Exit ₹{ltp:.2f}\n"
                        f"Trade P&L: ₹{pnl:+,.2f} | Total P&L: ₹{self.ledger['realized_pnl']:+,.2f}"
                    ),
                    priority="high",
                    tags="moneybag" if pnl >= 0 else "warning",
                )
            else:
                still_open.append(pos)

        self.ledger["open_positions"] = still_open
        self._save_ledger()

    def maybe_open_paper_trade(self, analysis: Dict[str, Any]) -> None:
        if not analysis or not analysis.get("paper_trade", True):
            return
        if not analysis.get("signals"):
            return

        sym = analysis["symbol"]
        ltp = float(analysis["ltp"])
        open_pos = self.ledger.get("open_positions", [])

        if len(open_pos) >= int(self.cfg.get("max_open_positions", 5)):
            return
        if any(p["symbol"] == sym for p in open_pos):
            return

        actionable = [s for s in analysis["signals"] if s["direction"] in ("LONG", "SHORT")]
        if not actionable:
            return

        sig = actionable[0]
        side = sig["direction"]
        alloc = float(self.cfg.get("allocation_per_trade_inr", 100000))
        qty = math.floor(alloc / ltp)
        if qty < 1:
            return

        sl_pct = float(self.cfg.get("sl_pct", 1.5)) / 100.0
        tgt_pct = float(self.cfg.get("target_pct", 3.0)) / 100.0

        if side == "LONG":
            sl = round(ltp * (1.0 - sl_pct), 2)
            target = round(ltp * (1.0 + tgt_pct), 2)
        else:
            sl = round(ltp * (1.0 + sl_pct), 2)
            target = round(ltp * (1.0 - tgt_pct), 2)

        pos_id = f"H100_{sym}_{int(time.time())}"
        position = {
            "position_id": pos_id,
            "symbol": sym,
            "side": side,
            "trigger_signal": sig["code"],
            "qty": qty,
            "entry_time": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            "entry_price": ltp,
            "sl": sl,
            "target": target,
            "sma100_at_entry": analysis["sma100"],
            "rsi14_at_entry": analysis["rsi14"],
        }
        self.ledger["open_positions"].append(position)
        self._save_ledger()

        self.send_alert(
            alert_key=f"ENTRY:{pos_id}",
            candle_stamp=position["entry_time"],
            title=f"PAPER {side}: {sym} ({qty} qty)",
            message=(
                f"Trigger: {sig['code']} @ ₹{ltp:.2f}\n"
                f"SL: ₹{sl:.2f} | Target: ₹{target:.2f} | 100-SMA: ₹{analysis['sma100']:.2f}"
            ),
            priority="high",
            tags="white_check_mark",
        )

    # ------------------------------------------------------------ Main Cycle
    def is_nse_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        t = now.time()
        return datetime.strptime("09:15", "%H:%M").time() <= t <= datetime.strptime("15:30", "%H:%M").time()

    def is_mcx_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        t = now.time()
        return datetime.strptime("09:00", "%H:%M").time() <= t <= datetime.strptime("23:30", "%H:%M").time()

    def is_market_open(self) -> bool:
        return self.is_nse_open() or self.is_mcx_open()

    def run_cycle(self) -> None:
        self._refresh_kite_token()
        self.cfg = self._load_config()
        self.resolve_instrument_tokens()
        stocks = self.cfg.get("stocks", [])
        if not stocks:
            logger.warning("No stocks configured in h100sma_trading.json.")
            return

        active_stocks = [
            s for s in stocks
            if (s.get("exchange", "NSE").upper() == "NSE" and self.is_nse_open())
            or (s.get("exchange", "NSE").upper() == "MCX" and self.is_mcx_open())
        ]
        if not active_stocks:
            return

        instruments = [
            f"{s.get('exchange', 'NSE').upper()}:{s.get('resolved_symbol', s['symbol']).strip().upper()}"
            for s in active_stocks
        ]
        quotes = self.kite.quote(instruments)
        ltp_map = {k.split(":")[1]: float(v["last_price"]) for k, v in quotes.items()}

        # 1. Check exits on existing paper positions first
        self.manage_paper_positions(ltp_map)

        # 2. Scan hourly candles for each active symbol
        print(f"\n--- H100-SMA SCAN [{now_ist().strftime('%Y-%m-%d %H:%M:%S IST')}] ---")
        print(f"{'SYMBOL':<16} {'LTP':>10} {'100-SMA':>10} {'DIFF%':>8} {'RSI14':>7} {'VOL_X':>7} {'SUP / RES':>22}")
        print("-" * 88)

        for s in active_stocks:
            sym = s.get("resolved_symbol", s["symbol"]).strip().upper()
            ltp = ltp_map.get(sym)
            if ltp is None:
                continue

            res = self.analyze_symbol(s, ltp)
            if not res:
                continue

            sr_str = f"{res['support'] or '-'} / {res['resistance_display']}"
            print(
                f"{sym:<16} ₹{res['ltp']:>9,.2f} ₹{res['sma100']:>9,.2f} "
                f"{res['sma_diff_pct']:>+7.2f}% {res['rsi14']:>7.1f} {res['vol_ratio']:>6.2f}x {sr_str:>22}"
            )
            self.maybe_open_paper_trade(res)

        print("-" * 88)
        logger.info(
            f"Cycle complete | Open Positions: {len(self.ledger.get('open_positions', []))} | "
            f"Realized P&L: ₹{self.ledger.get('realized_pnl', 0.0):+,.2f}"
        )

    def run(self, run_once: bool = False) -> None:
        if not self.instrument_tokens:
            self.resolve_instrument_tokens(force_refresh=True)

        interval_min = max(1, int(self.cfg.get("check_interval_minutes", 15)))

        # Always fire startup notification on every start (no daily deduplication)
        self.send_startup_alert(mode_label="ONCE" if run_once else "15M_LOOP")

        if run_once:
            self.run_cycle()
            return

        while True:
            try:
                if self.is_market_open():
                    self.run_cycle()
                else:
                    logger.info(f"Market closed ({now_ist().strftime('%H:%M:%S')} IST). Waiting...")
            except KeyboardInterrupt:
                logger.info("H100SMA bot stopped by user.")
                break
            except Exception as e:
                logger.exception(f"Cycle error: {e}")

            # Align sleep to exact 15-minute clock boundaries (:00, :15, :30, :45)
            now = now_ist()
            mins_to_next = interval_min - (now.minute % interval_min)
            sleep_sec = max(10, mins_to_next * 60 - now.second + 2)
            logger.info(f"Sleeping {sleep_sec}s until next {interval_min}-minute boundary...")
            time.sleep(sleep_sec)


if __name__ == "__main__":
    args = set(sys.argv[1:])
    bot = Hourly100SMABot()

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

    bot.run(run_once="--once" in args)