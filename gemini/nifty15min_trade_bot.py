"""
nifty15min_trade_bot.py
ICICI Direct Breeze Automated Day-Trading & Backtesting Bot for NIFTY Weekly Options.

Strategy Logic:
  1. Trend Filter (1H chart): 100 SMA. Price < 100 SMA => BEARISH; else BULLISH.
  2. Entry (15m chart): When BEARISH and 15m close crosses bearish below 15 SMA,
     buy 1 lot of current-week ATM NIFTY Put (PE).
  3. Exit (15m chart): Book profit when 15m RSI(14) drops below 30 (or EOD / emergency SL).

Modes:
  - PAPER : Live market data, simulated order fills, JSON logging, ntfy two-way alerts.
  - LIVE  : Live Breeze order placement, JSON logging, ntfy two-way alerts.
  - TEST  : Historical simulation from `from_date` to `to_date` with performance report.
"""

import argparse
import configparser
import json
import math
import os
import socket
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import urllib3.util.connection as urllib3_cn

# Force IPv4 if running on dual-stack networks where only IPv4 is whitelisted
urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

SCRIPT_DIR = Path(__file__).resolve().parent
INI_PATH = SCRIPT_DIR / "nifty15min_trade_bot.ini"
STATE_PATH = SCRIPT_DIR / "nifty15min_state.json"

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist() -> datetime:
    return datetime.now(IST)


def _bootstrap_libs() -> None:
    """Loads .env from current or parent folders and adds BASE_DIR/libs to sys.path."""
    for parent in [SCRIPT_DIR, *SCRIPT_DIR.parents]:
        env_file = parent / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            break

    base_dir = Path(os.environ.get("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock")).resolve()
    libs_dir = base_dir / "libs"
    if str(libs_dir) not in sys.path:
        sys.path.insert(0, str(libs_dir))


_bootstrap_libs()

from srvBreeze import BreezeError, BreezeSessionError, BreezeTradingDisabled, SrvBreeze  # noqa: E402


# ---------------------------------------------------------------------------
# Structured JSON Activity Logger
# ---------------------------------------------------------------------------
class JsonActivityLogger:
    def __init__(self, log_dir: Path):
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _log_path(self) -> Path:
        return self.log_dir / f"nifty15min_activity_{now_ist().strftime('%Y%m%d')}.jsonl"

    def log(self, event: str, level: str = "INFO", **payload: Any) -> None:
        record = {
            "timestamp_ist": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            "level": level.upper(),
            "event": event,
            **payload,
        }
        line = json.dumps(record, default=str)
        with self._lock:
            with open(self._log_path(), "a", encoding="utf-8") as f:
                f.write(line + "\n")
        print(f"[{record['timestamp_ist']}] [{level.upper()}] {event} | {json.dumps(payload, default=str)}")


# ---------------------------------------------------------------------------
# INI Configuration Loader
# ---------------------------------------------------------------------------
def load_config(ini_path: Path) -> Dict[str, Any]:
    cp = configparser.ConfigParser()
    if not ini_path.exists():
        raise FileNotFoundError(f"Configuration file missing: {ini_path}")
    cp.read(ini_path, encoding="utf-8")

    return {
        "mode": cp.get("general", "mode", fallback="PAPER").strip().upper(),
        "run": cp.getboolean("general", "run", fallback=True),
        "broker_profile": cp.get("general", "broker_profile", fallback="ic-rax").strip(),
        "spot_symbol": cp.get("general", "spot_symbol", fallback="NIFTY").strip().upper(),
        "option_symbol": cp.get("general", "option_symbol", fallback="NIFTY").strip().upper(),
        "lots": max(1, cp.getint("general", "lots", fallback=1)),
        "poll_interval_sec": max(5, cp.getint("general", "poll_interval_sec", fallback=15)),
        "htf_minutes": cp.getint("strategy", "htf_minutes", fallback=60),
        "htf_sma_period": cp.getint("strategy", "htf_sma_period", fallback=100),
        "ltf_minutes": cp.getint("strategy", "ltf_minutes", fallback=15),
        "ltf_sma_period": cp.getint("strategy", "ltf_sma_period", fallback=15),
        "rsi_period": cp.getint("strategy", "rsi_period", fallback=14),
        "rsi_exit_threshold": cp.getfloat("strategy", "rsi_exit_threshold", fallback=30.0),
        "entry_start_time": cp.get("safeguards", "entry_start_time", fallback="09:30").strip(),
        "entry_cutoff_time": cp.get("safeguards", "entry_cutoff_time", fallback="15:00").strip(),
        "eod_squareoff_time": cp.get("safeguards", "eod_squareoff_time", fallback="15:20").strip(),
        "max_trades_per_day": cp.getint("safeguards", "max_trades_per_day", fallback=3),
        "option_sl_pct": cp.getfloat("safeguards", "option_sl_pct", fallback=30.0),
        "order_type": cp.get("safeguards", "order_type", fallback="market").strip().lower(),
        "limit_buffer_pct": cp.getfloat("safeguards", "limit_buffer_pct", fallback=0.50),
        "from_date": cp.get("test", "from_date", fallback="").strip(),
        "to_date": cp.get("test", "to_date", fallback="").strip(),
        "approx_atm_iv_pct": cp.getfloat("test", "approx_atm_iv_pct", fallback=0.85),
        "approx_put_delta": cp.getfloat("test", "approx_put_delta", fallback=0.50),
        "ntfy_topic": cp.get("ntfy", "topic", fallback="").strip(),
        "ntfy_command_topic": cp.get("ntfy", "command_topic", fallback="").strip(),
    }


# ---------------------------------------------------------------------------
# Technical Indicators & Multi-Timeframe Resampling
# ---------------------------------------------------------------------------
def compute_wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(100.0)


def build_mtf_indicators(df_5m: pd.DataFrame, cfg: Dict[str, Any]) -> pd.DataFrame:
    """
    Takes 5-minute OHLC bars (indexed by timezone-naive IST datetime) and produces
    closed 15-minute bars merged with the latest closed 1-hour 100-SMA trend filter.
    """
    if df_5m.empty:
        return pd.DataFrame()

    df = df_5m.copy().sort_index()
    df = df[~df.index.duplicated(keep="last")]

    # Filter strictly to NSE cash session 09:15 - 15:30
    df = df.between_time("09:15", "15:29")
    if df.empty:
        return pd.DataFrame()

    ohlc_agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in df.columns:
        ohlc_agg["volume"] = "sum"

    # Resample to 15m anchored at 09:15 (offset='15min')
    ltf_rule = f"{cfg['ltf_minutes']}min"
    df_15m = df.resample(ltf_rule, offset="15min", label="left", closed="left").agg(ohlc_agg).dropna(subset=["close"])
    df_15m["bar_end"] = df_15m.index + pd.Timedelta(minutes=cfg["ltf_minutes"])
    df_15m["sma_15"] = df_15m["close"].rolling(cfg["ltf_sma_period"]).mean()
    df_15m["rsi_14"] = compute_wilder_rsi(df_15m["close"], cfg["rsi_period"])

    # Resample to 1H anchored at 09:15 (09:15, 10:15, 11:15, 12:15, 13:15, 14:15, 15:15)
    htf_rule = f"{cfg['htf_minutes']}min"
    df_1h = df.resample(htf_rule, offset="15min", label="left", closed="left").agg(ohlc_agg).dropna(subset=["close"])
    df_1h["bar_end_1h"] = df_1h.index + pd.Timedelta(minutes=cfg["htf_minutes"])
    df_1h["sma_100_1h"] = df_1h["close"].rolling(cfg["htf_sma_period"]).mean()
    df_1h["close_1h"] = df_1h["close"]

    # Map each completed 15m candle to the most recently completed 1H candle (no lookahead)
    df_15m_sorted = df_15m.sort_values("bar_end")
    df_1h_valid = df_1h[["bar_end_1h", "close_1h", "sma_100_1h"]].dropna(subset=["sma_100_1h"]).sort_values("bar_end_1h")

    if df_1h_valid.empty:
        df_15m_sorted["close_1h"] = np.nan
        df_15m_sorted["sma_100_1h"] = np.nan
        df_15m_sorted["trend"] = "UNKNOWN"
        return df_15m_sorted

    merged = pd.merge_asof(
        df_15m_sorted,
        df_1h_valid,
        left_on="bar_end",
        right_on="bar_end_1h",
        direction="backward",
    )
    merged["trend"] = np.where(
        merged["sma_100_1h"].isna(),
        "UNKNOWN",
        np.where(merged["close_1h"] < merged["sma_100_1h"], "BEARISH", "BULLISH"),
    )
    return merged


# ---------------------------------------------------------------------------
# Main Trading & Backtesting Engine
# ---------------------------------------------------------------------------
class Nifty15MinTradeBot:
    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.mode = cfg["mode"]
        self.jlog = JsonActivityLogger(SCRIPT_DIR / "logs")
        self.breeze = SrvBreeze(cfg["broker_profile"])
        self.started_at = now_ist()
        self._stop_event = threading.Event()
        self._lock = threading.RLock()
        self._ntfy_thread: Optional[threading.Thread] = None

        self.spot_ic_code = self._resolve_icici_code(cfg["spot_symbol"], "NSE")
        self.opt_ic_code = self._resolve_icici_code(cfg["option_symbol"], "NFO")

        self.state = self._load_state()
        self.latest_status: Dict[str, Any] = {
            "trend": "INITIALIZING",
            "spot": None,
            "sma_100_1h": None,
            "sma_15_15m": None,
            "rsi_14_15m": None,
            "last_bar_end": None,
        }

    def _resolve_icici_code(self, symbol: str, exchange: str) -> str:
        try:
            res = self.breeze.names(exchange_code=exchange, stock_code=symbol, raw=True)
            if isinstance(res, dict) and res.get("isec_stock_code"):
                return str(res["isec_stock_code"]).strip().upper()
        except Exception:
            pass
        return symbol.upper()

    def _load_state(self) -> Dict[str, Any]:
        today_str = now_ist().strftime("%Y-%m-%d")
        default_state = {
            "date": today_str,
            "last_processed_bar": "",
            "trades_today": 0,
            "realized_pnl": 0.0,
            "open_position": None,
            "closed_trades": [],
        }
        if STATE_PATH.exists():
            try:
                data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
                if data.get("date") == today_str:
                    return data
            except Exception:
                pass
        return default_state

    def _save_state(self) -> None:
        if self.mode == "TEST":
            return
        with self._lock:
            tmp = STATE_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state, indent=2, default=str), encoding="utf-8")
            tmp.replace(STATE_PATH)
    def _is_run_enabled(self) -> bool:
        """Hot-reloads `run` from nifty15min_trade_bot.ini so the bot can be paused live."""
        cp = configparser.ConfigParser()
        if INI_PATH.exists():
            cp.read(INI_PATH, encoding="utf-8")
        enabled = cp.getboolean("general", "run", fallback=True)
        if enabled != self.cfg.get("run"):
            self.cfg["run"] = enabled
            self.jlog.log("run_flag_changed", run=enabled)
            self.send_ntfy(
                title=f"Bot {'RESUMED' if enabled else 'PAUSED'} ({self.mode})",
                message=f"INI run={enabled}. Trading actions are now {'ACTIVE' if enabled else 'SUSPENDED'}.",
            )
        return enabled

    # ------------------------------------------------------------------ ntfy
    def send_ntfy(self, title: str, message: str, priority: str = "default", tags: str = "robot") -> None:
        if self.mode not in ("PAPER", "LIVE"):
            return
        topic = self.cfg.get("ntfy_topic", "")
        if not topic:
            return
        safe_title = title.replace("₹", "Rs ").encode("ascii", "ignore").decode().strip() or "Nifty15mBot"
        try:
            requests.post(
                f"https://ntfy.sh/{topic}",
                data=message.encode("utf-8"),
                headers={"Title": safe_title, "Priority": priority, "Tags": tags},
                timeout=8,
            )
        except Exception as e:
            self.jlog.log("ntfy_send_failed", level="WARN", error=str(e))

    def start_ntfy_listener(self) -> None:
        """Listens for inbound ntfy messages ('hi' -> status reply) in PAPER and LIVE modes."""
        if self.mode not in ("PAPER", "LIVE"):
            return
        listen_topic = self.cfg.get("ntfy_command_topic") or self.cfg.get("ntfy_topic")
        if not listen_topic:
            return

        self._ntfy_thread = threading.Thread(
            target=self._ntfy_listen_loop,
            args=(listen_topic,),
            daemon=True,
        )
        self._ntfy_thread.start()
        self.jlog.log("ntfy_listener_started", mode=self.mode, listen_topic=listen_topic)

    def _ntfy_listen_loop(self, topic: str) -> None:
        url = f"https://ntfy.sh/{topic}/json"
        while not self._stop_event.is_set():
            try:
                with requests.get(url, stream=True, timeout=65) as resp:
                    for raw_line in resp.iter_lines(decode_unicode=True):
                        if self._stop_event.is_set():
                            break
                        if not raw_line:
                            continue
                        try:
                            pkt = json.loads(raw_line)
                        except Exception:
                            continue

                        if pkt.get("event") != "message":
                            continue

                        # Ignore our own status replies to prevent echo loops
                        title = str(pkt.get("title", ""))
                        if title.startswith("Bot Status:"):
                            continue

                        text = str(pkt.get("message", "")).strip().lower()
                        if text in ("hi", "hello", "status", "ping"):
                            self.jlog.log("ntfy_command_received", command=text, sender_id=pkt.get("id"))
                            self._reply_bot_status()
            except Exception as e:
                if not self._stop_event.is_set():
                    time.sleep(5)

    def _reply_bot_status(self) -> None:
        uptime_min = int((now_ist() - self.started_at).total_seconds() // 60)
        pos = self.state.get("open_position")
        pos_str = (
            f"{pos['contract']} | Qty: {pos['qty']} | Entry: Rs {pos['entry_price']:.2f}"
            if pos
            else "None"
        )
        st = self.latest_status
        msg = (
            f"Bot is UP & RUNNING ({self.mode} mode | run={self.cfg.get('run', True)})\n"
            f"Account: {self.cfg['broker_profile']} | Uptime: {uptime_min}m\n"
            f"1H Trend: {st['trend']} (Spot: {st['spot']} vs 100SMA: {st['sma_100_1h']})\n"
            f"15m SMA15: {st['sma_15_15m']} | 15m RSI14: {st['rsi_14_15m']}\n"
            f"Open Position: {pos_str}\n"
            f"Trades Today: {self.state['trades_today']} | Realized P&L: Rs {self.state['realized_pnl']:+,.2f}"
        )
        self.send_ntfy(title=f"Bot Status: UP ({self.mode})", message=msg, priority="default", tags="white_check_mark")

    # ----------------------------------------------------------- Historical Data
    def fetch_spot_5m_history(self, from_dt: datetime, to_dt: datetime) -> pd.DataFrame:
        """Fetches 5-minute NIFTY spot candles in 30-day chunks via SrvBreeze."""
        frames: List[pd.DataFrame] = []
        cursor = from_dt
        while cursor <= to_dt:
            chunk_end = min(cursor + timedelta(days=28), to_dt)
            f_str = cursor.strftime("%Y-%m-%d")
            t_str = chunk_end.strftime("%Y-%m-%d")
            try:
                df = self.breeze.historical_v2(
                    interval="5minute",
                    from_date=f_str,
                    to_date=t_str,
                    stock_code=self.spot_ic_code,
                    exchange_code="NSE",
                    product_type="cash",
                )
            except Exception:
                df = self.breeze.historical(
                    interval="5minute",
                    from_date=f_str,
                    to_date=t_str,
                    stock_code=self.spot_ic_code,
                    exchange_code="NSE",
                    product_type="cash",
                )

            if isinstance(df, pd.DataFrame) and not df.empty:
                frames.append(df)
            cursor = chunk_end + timedelta(days=1)

        if not frames:
            return pd.DataFrame()

        full = pd.concat(frames, ignore_index=True)
        dt_col = "dt" if "dt" in full.columns else "datetime"
        full["ts"] = pd.to_datetime(full[dt_col])
        for col in ("open", "high", "low", "close"):
            full[col] = pd.to_numeric(full[col], errors="coerce")
        full = full.dropna(subset=["ts", "close"]).set_index("ts").sort_index()
        return full

    # ------------------------------------------------------- Option Chain & Execution
    def get_current_weekly_atm_put(self, spot_price: float) -> Tuple[str, int, int, float]:
        """
        Finds the nearest active weekly expiry on NFO for NIFTY, picks the ATM Put strike,
        and returns (expiry_yyyy_mm_dd, atm_strike, lot_size, option_ltp).
        """
        atm_strike = int(round(spot_price / 50.0) * 50)
        today_str = now_ist().strftime("%Y-%m-%d")

        # Try fetching live option chain for nearest expiry
        expiry_date = ""
        lot_size = 75
        opt_ltp = 0.0

        # Scan upcoming 10 calendar days to locate current week's expiry in Breeze option_chain
        for offset in range(0, 11):
            cand_dt = (now_ist() + timedelta(days=offset)).strftime("%Y-%m-%d")
            try:
                oc = self.breeze.option_chain(
                    stock_code=self.opt_ic_code,
                    expiry_date=cand_dt,
                    right="put",
                )
                if isinstance(oc, pd.DataFrame) and not oc.empty:
                    expiry_date = cand_dt
                    row = oc[oc["stk"].astype(float) == float(atm_strike)]
                    if not row.empty:
                        r0 = row.iloc[0]
                        opt_ltp = float(r0.get("ltp") or r0.get("bop") or r0.get("close") or 0.0)
                        if "lot_size" in r0 and pd.notna(r0["lot_size"]):
                            lot_size = int(float(r0["lot_size"]))
                    break
            except Exception:
                continue

        if not expiry_date:
            # Fallback to upcoming Thursday if option chain lookup failed
            days_ahead = (3 - now_ist().weekday()) % 7
            expiry_date = (now_ist() + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

        if opt_ltp <= 0:
            try:
                cont_str = f"{self.opt_ic_code}|{expiry_date}|{atm_strike}|Put"
                q = self.breeze.contract_quote(cont_str, exchange_code="NFO")
                if isinstance(q, pd.DataFrame) and not q.empty:
                    opt_ltp = float(q.iloc[0].get("ltp") or q.iloc[0].get("close") or 0.0)
                    if "lot_size" in q.columns and pd.notna(q.iloc[0]["lot_size"]):
                        lot_size = int(float(q.iloc[0]["lot_size"]))
                elif isinstance(q, dict):
                    opt_ltp = float(q.get("ltp") or q.get("close") or 0.0)
            except Exception as e:
                self.jlog.log("option_quote_fallback_error", level="WARN", error=str(e))

        return expiry_date, atm_strike, lot_size, opt_ltp

    def get_specific_option_ltp(self, expiry_date: str, strike: int) -> Optional[float]:
        try:
            cont_str = f"{self.opt_ic_code}|{expiry_date}|{strike}|Put"
            q = self.breeze.contract_quote(cont_str, exchange_code="NFO")
            if isinstance(q, pd.DataFrame) and not q.empty:
                val = float(q.iloc[0].get("ltp") or q.iloc[0].get("close") or 0.0)
                return val if val > 0 else None
            if isinstance(q, dict):
                val = float(q.get("ltp") or q.get("close") or 0.0)
                return val if val > 0 else None
        except Exception as e:
            self.jlog.log("option_ltp_fetch_failed", level="WARN", expiry=expiry_date, strike=strike, error=str(e))
        return None

    def _place_option_order(self, action: str, expiry_date: str, strike: int, qty: int, ref_ltp: float) -> Tuple[bool, float, str]:
        """Executes PAPER or LIVE option order and returns (success, fill_price, order_id)."""
        if self.mode == "PAPER":
            oid = f"PAPER_{int(time.time())}"
            return True, round(ref_ltp, 2), oid

        # LIVE execution via SrvBreeze
        otype = self.cfg["order_type"]
        if otype == "market":
            price_str = "0"
            expected_fill = ref_ltp
        else:
            buf = self.cfg["limit_buffer_pct"] / 100.0
            raw_p = ref_ltp * (1.0 + buf) if action == "buy" else max(0.05, ref_ltp * (1.0 - buf))
            tick_p = round(round(raw_p / 0.05) * 0.05, 2)
            price_str = f"{tick_p:.2f}"
            expected_fill = tick_p

        today_str = now_ist().strftime("%Y-%m-%d")
        try:
            resp = self.breeze.place_order(
                stock_code=self.opt_ic_code,
                exchange_code="NFO",
                product="options",
                action=action.lower(),
                order_type=otype,
                stoploss="0",
                quantity=str(qty),
                price=price_str,
                validity="day",
                validity_date=today_str,
                disclosed_quantity="0",
                expiry_date=expiry_date,
                right="put",
                strike_price=str(strike),
                user_remark="nifty15m_bot",
            )
            oid = str(resp.get("oid")) if isinstance(resp, dict) else str(resp)
            return True, round(expected_fill, 2), oid
        except (BreezeTradingDisabled, BreezeSessionError, BreezeError) as e:
            self.jlog.log("live_order_rejected", level="ERROR", action=action, strike=strike, expiry=expiry_date, error=str(e))
            self.send_ntfy(f"ORDER FAILED ({action.upper()})", f"{self.cfg['option_symbol']} {strike} PE: {e}", priority="urgent", tags="rotating_light")
            return False, 0.0, ""

    # ----------------------------------------------------------- Live / Paper Loop
    def _parse_hhmm(self, hhmm: str) -> datetime.time:
        return datetime.strptime(hhmm, "%H:%M").time()

    def _is_market_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        return datetime.strptime("09:15", "%H:%M").time() <= now.time() <= datetime.strptime("15:30", "%H:%M").time()

    def run_realtime(self) -> None:
        self.jlog.log(
            "bot_started",
            mode=self.mode,
            profile=self.cfg["broker_profile"],
            allow_trading=self.breeze.allow_trading,
            ntfy_topic=self.cfg["ntfy_topic"],
        )
        self.start_ntfy_listener()
        self.send_ntfy(
            title=f"Nifty15m Bot Started ({self.mode})",
            message=f"Profile: {self.cfg['broker_profile']} | Send 'hi' anytime for live status.",
            priority="high",
            tags="rocket",
        )

        poll_sec = self.cfg["poll_interval_sec"]

        try:
            while not self._stop_event.is_set():
                now = now_ist()
                today_str = now.strftime("%Y-%m-%d")

                # Reset daily counters on new trading day
                if self.state.get("date") != today_str:
                    self.state = {
                        "date": today_str,
                        "last_processed_bar": "",
                        "trades_today": 0,
                        "realized_pnl": 0.0,
                        "open_position": None,
                        "closed_trades": [],
                    }
                    self._save_state()

                    if not self._is_run_enabled():
                            time.sleep(poll_sec)
                            continue
                    
                if not self._is_market_open():
                    self.jlog.log("market_closed_waiting", time_ist=now.strftime("%H:%M:%S"))
                    time.sleep(max(30, poll_sec))
                    continue

                # Fetch last ~35 calendar days of 5m data so 1H 100-SMA has full warmup
                from_dt = now - timedelta(days=38)
                df_5m = self.fetch_spot_5m_history(from_dt, now)
                if df_5m.empty:
                    self.jlog.log("empty_market_data", level="WARN")
                    time.sleep(poll_sec)
                    continue

                mtf = build_mtf_indicators(df_5m, self.cfg)
                # Filter only fully closed 15m candles (bar_end <= current IST time)
                now_naive = now.replace(tzinfo=None)
                closed_bars = mtf[mtf["bar_end"] <= now_naive].dropna(subset=["sma_15", "rsi_14"])

                if len(closed_bars) < 2:
                    time.sleep(poll_sec)
                    continue

                curr = closed_bars.iloc[-1]
                prev = closed_bars.iloc[-2]
                bar_id = curr["bar_end"].strftime("%Y-%m-%d %H:%M:%S")

                self.latest_status = {
                    "trend": str(curr["trend"]),
                    "spot": round(float(curr["close"]), 2),
                    "sma_100_1h": round(float(curr["sma_100_1h"]), 2) if pd.notna(curr["sma_100_1h"]) else None,
                    "sma_15_15m": round(float(curr["sma_15"]), 2),
                    "rsi_14_15m": round(float(curr["rsi_14"]), 2),
                    "last_bar_end": bar_id,
                }

                # 1. Check intra-bar safeguards on open position (EOD squareoff & Emergency SL)
                pos = self.state.get("open_position")
                if pos:
                    curr_opt_ltp = self.get_specific_option_ltp(pos["expiry_date"], int(pos["strike"]))
                    if curr_opt_ltp is not None:
                        sl_price = pos.get("sl_price")
                        if now.time() >= self._parse_hhmm(self.cfg["eod_squareoff_time"]):
                            self._exit_position(curr_opt_ltp, reason="EOD_SQUAREOFF")
                        elif sl_price and curr_opt_ltp <= float(sl_price):
                            self._exit_position(curr_opt_ltp, reason=f"OPTION_SL_HIT ({sl_price})")

                # 2. Evaluate strategy rules once per newly closed 15-minute candle
                if bar_id != self.state.get("last_processed_bar"):
                    self.state["last_processed_bar"] = bar_id
                    self._save_state()

                    self.jlog.log(
                        "bar_evaluated",
                        bar_end=bar_id,
                        trend_1h=curr["trend"],
                        spot_close=round(float(curr["close"]), 2),
                        sma_100_1h=round(float(curr["sma_100_1h"]), 2) if pd.notna(curr["sma_100_1h"]) else None,
                        sma_15_15m=round(float(curr["sma_15"]), 2),
                        rsi_14_15m=round(float(curr["rsi_14"]), 2),
                    )

                    pos = self.state.get("open_position")
                    if pos:
                        # Exit rule: book profit when 15m RSI goes below 30
                        if float(curr["rsi_14"]) < self.cfg["rsi_exit_threshold"]:
                            exit_ltp = self.get_specific_option_ltp(pos["expiry_date"], int(pos["strike"])) or pos["entry_price"]
                            self._exit_position(exit_ltp, reason=f"RSI_BELOW_{self.cfg['rsi_exit_threshold']} ({curr['rsi_14']:.2f})")
                    else:
                        # Entry rule: 1H trend is BEARISH AND 15m close crosses bearish below 15 SMA
                        is_bearish_trend = curr["trend"] == "BEARISH"
                        crossed_below_15sma = (float(prev["close"]) >= float(prev["sma_15"])) and (float(curr["close"]) < float(curr["sma_15"]))
                        within_hours = self._parse_hhmm(self.cfg["entry_start_time"]) <= now.time() <= self._parse_hhmm(self.cfg["entry_cutoff_time"])
                        under_trade_cap = int(self.state["trades_today"]) < int(self.cfg["max_trades_per_day"])

                        if is_bearish_trend and crossed_below_15sma:
                            if not within_hours:
                                self.jlog.log("signal_skipped_time_window", bar_end=bar_id, time_ist=now.strftime("%H:%M"))
                            elif not under_trade_cap:
                                self.jlog.log("signal_skipped_max_trades", bar_end=bar_id, trades_today=self.state["trades_today"])
                            else:
                                self._enter_atm_put(spot_price=float(curr["close"]), bar_id=bar_id, indicator_snap=self.latest_status)

                time.sleep(poll_sec)

        except KeyboardInterrupt:
            self.jlog.log("bot_stopped_by_user")
        finally:
            self._stop_event.set()

    def _enter_atm_put(self, spot_price: float, bar_id: str, indicator_snap: Dict[str, Any]) -> None:
        expiry_date, strike, lot_size, opt_ltp = self.get_current_weekly_atm_put(spot_price)
        if opt_ltp <= 0:
            self.jlog.log("entry_aborted_zero_ltp", strike=strike, expiry=expiry_date)
            return

        qty = int(lot_size * self.cfg["lots"])
        ok, fill_price, oid = self._place_option_order("buy", expiry_date, strike, qty, opt_ltp)
        if not ok:
            return

        sl_pct = self.cfg["option_sl_pct"]
        sl_price = round(fill_price * (1.0 - sl_pct / 100.0), 2) if sl_pct > 0 else None
        contract_label = f"{self.cfg['option_symbol']} {expiry_date} {strike} PE"

        self.state["open_position"] = {
            "contract": contract_label,
            "expiry_date": expiry_date,
            "strike": strike,
            "qty": qty,
            "entry_price": fill_price,
            "sl_price": sl_price,
            "entry_time": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            "entry_bar": bar_id,
            "entry_spot": spot_price,
            "order_id": oid,
        }
        self.state["trades_today"] = int(self.state["trades_today"]) + 1
        self._save_state()

        self.jlog.log(
            "trade_entry",
            mode=self.mode,
            contract=contract_label,
            qty=qty,
            fill_price=fill_price,
            sl_price=sl_price,
            order_id=oid,
            indicators=indicator_snap,
        )
        self.send_ntfy(
            title=f"[{self.mode}] BUY PUT: {contract_label}",
            message=(
                f"Qty: {qty} ({self.cfg['lots']} lot) @ Rs {fill_price:.2f}\n"
                f"Spot: {spot_price:.2f} | 1H 100SMA: {indicator_snap['sma_100_1h']} | 15m SMA15: {indicator_snap['sma_15_15m']}\n"
                f"Emergency SL: {f'Rs {sl_price:.2f}' if sl_price else 'None'}"
            ),
            priority="high",
            tags="chart_with_downwards_trend",
        )

    def _exit_position(self, ref_ltp: float, reason: str) -> None:
        pos = self.state.get("open_position")
        if not pos:
            return

        ok, fill_price, oid = self._place_option_order(
            "sell", pos["expiry_date"], int(pos["strike"]), int(pos["qty"]), ref_ltp
        )
        if not ok:
            return

        pnl = round((fill_price - float(pos["entry_price"])) * int(pos["qty"]), 2)
        self.state["realized_pnl"] = round(float(self.state["realized_pnl"]) + pnl, 2)
        closed_rec = {
            **pos,
            "exit_price": fill_price,
            "exit_time": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            "exit_reason": reason,
            "exit_order_id": oid,
            "pnl": pnl,
        }
        self.state["closed_trades"].append(closed_rec)
        self.state["open_position"] = None
        self._save_state()

        self.jlog.log(
            "trade_exit",
            mode=self.mode,
            contract=pos["contract"],
            qty=pos["qty"],
            entry_price=pos["entry_price"],
            exit_price=fill_price,
            pnl=pnl,
            reason=reason,
            total_pnl_today=self.state["realized_pnl"],
        )
        self.send_ntfy(
            title=f"[{self.mode}] EXIT PUT: {pos['contract']} (Rs {pnl:+,.2f})",
            message=(
                f"Reason: {reason}\n"
                f"Entry: Rs {pos['entry_price']:.2f} -> Exit: Rs {fill_price:.2f} (Qty: {pos['qty']})\n"
                f"Today's Realized P&L: Rs {self.state['realized_pnl']:+,.2f}"
            ),
            priority="high",
            tags="moneybag" if pnl >= 0 else "warning",
        )

    # ----------------------------------------------------------- TEST Backtest Mode
    def run_backtest(self, from_date_str: str, to_date_str: str = "") -> None:
        if not from_date_str:
            raise ValueError("TEST mode requires `from_date` in nifty15min_trade_bot.ini or --from-date YYYY-MM-DD.")

        eval_start = datetime.strptime(from_date_str, "%Y-%m-%d")
        eval_end = datetime.strptime(to_date_str, "%Y-%m-%d") if to_date_str else now_ist().replace(tzinfo=None)
        # Fetch 35 extra calendar days prior to from_date to warm up 1H 100-SMA
        warmup_start = eval_start - timedelta(days=38)

        self.jlog.log("backtest_started", from_date=from_date_str, to_date=eval_end.strftime("%Y-%m-%d"))
        df_5m = self.fetch_spot_5m_history(warmup_start, eval_end)
        if df_5m.empty:
            print("[ERROR] No historical spot data returned from ICICI Breeze for the given date range.")
            return

        mtf = build_mtf_indicators(df_5m, self.cfg).dropna(subset=["sma_15", "rsi_14", "sma_100_1h"]).reset_index(drop=True)
        lot_size = 75 * self.cfg["lots"]
        iv_pct = self.cfg["approx_atm_iv_pct"] / 100.0
        delta = self.cfg["approx_put_delta"]
        sl_pct = self.cfg["option_sl_pct"]

        trades: List[Dict[str, Any]] = []
        open_pos: Optional[Dict[str, Any]] = None
        daily_trade_count: Dict[str, int] = {}

        for i in range(1, len(mtf)):
            prev = mtf.iloc[i - 1]
            curr = mtf.iloc[i]
            bar_end: pd.Timestamp = curr["bar_end"]
            if bar_end < eval_start:
                continue

            day_key = bar_end.strftime("%Y-%m-%d")
            bar_t = bar_end.time()
            spot = float(curr["close"])

            if open_pos is not None:
                # Estimate current ATM Put premium from spot move since entry
                spot_drop = open_pos["entry_spot"] - spot
                est_opt_price = max(1.0, round(open_pos["entry_opt"] + (spot_drop * delta), 2))
                sl_hit = bool(open_pos["sl_price"] and est_opt_price <= open_pos["sl_price"])
                rsi_hit = float(curr["rsi_14"]) < self.cfg["rsi_exit_threshold"]
                eod_hit = bar_t >= self._parse_hhmm(self.cfg["eod_squareoff_time"])

                if sl_hit or rsi_hit or eod_hit:
                    reason = (
                        f"RSI < {self.cfg['rsi_exit_threshold']} ({curr['rsi_14']:.1f})"
                        if rsi_hit
                        else ("OPTION_SL" if sl_hit else "EOD_SQUAREOFF")
                    )
                    pnl = round((est_opt_price - open_pos["entry_opt"]) * lot_size, 2)
                    rec = {
                        "date": day_key,
                        "entry_time": open_pos["entry_time"],
                        "exit_time": bar_end.strftime("%Y-%m-%d %H:%M"),
                        "strike": open_pos["strike"],
                        "entry_spot": open_pos["entry_spot"],
                        "exit_spot": round(spot, 2),
                        "entry_opt": open_pos["entry_opt"],
                        "exit_opt": est_opt_price,
                        "qty": lot_size,
                        "pnl": pnl,
                        "exit_reason": reason,
                    }
                    trades.append(rec)
                    self.jlog.log("backtest_trade", **rec)
                    open_pos = None
                continue

            # Check entry conditions on flat state
            is_bearish = curr["trend"] == "BEARISH"
            crossed_below_15 = (float(prev["close"]) >= float(prev["sma_15"])) and (spot < float(curr["sma_15"]))
            in_window = self._parse_hhmm(self.cfg["entry_start_time"]) <= bar_t <= self._parse_hhmm(self.cfg["entry_cutoff_time"])
            cnt_today = daily_trade_count.get(day_key, 0)

            if is_bearish and crossed_below_15 and in_window and cnt_today < self.cfg["max_trades_per_day"]:
                strike = int(round(spot / 50.0) * 50)
                est_entry_opt = round(spot * iv_pct, 2)
                sl_price = round(est_entry_opt * (1.0 - sl_pct / 100.0), 2) if sl_pct > 0 else None
                open_pos = {
                    "entry_time": bar_end.strftime("%Y-%m-%d %H:%M"),
                    "strike": strike,
                    "entry_spot": round(spot, 2),
                    "entry_opt": est_entry_opt,
                    "sl_price": sl_price,
                }
                daily_trade_count[day_key] = cnt_today + 1

        self._print_backtest_report(from_date_str, eval_end.strftime("%Y-%m-%d"), trades)

    def _print_backtest_report(self, from_dt: str, to_dt: str, trades: List[Dict[str, Any]]) -> None:
        print("\n" + "=" * 96)
        print(f" BACKTEST PERFORMANCE REPORT: {from_dt} to {to_dt} ({self.cfg['spot_symbol']} 1H 100SMA + 15m 15SMA/RSI30)")
        print("=" * 96)
        if not trades:
            print(" No trades triggered during this period.")
            print("=" * 96)
            return

        df_t = pd.DataFrame(trades)
        total = len(df_t)
        wins = df_t[df_t["pnl"] > 0]
        losses = df_t[df_t["pnl"] <= 0]
        net_pnl = df_t["pnl"].sum()
        win_rate = (len(wins) / total) * 100.0
        gross_profit = wins["pnl"].sum() if not wins.empty else 0.0
        gross_loss = abs(losses["pnl"].sum()) if not losses.empty else 0.0
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else float("inf")
        cum_pnl = df_t["pnl"].cumsum()
        max_dd = (cum_pnl.cummax() - cum_pnl).max()

        print(f" Total Trades   : {total}  (Wins: {len(wins)} | Losses: {len(losses)} | Win Rate: {win_rate:.1f}%)")
        print(f" Net P&L        : Rs {net_pnl:+,.2f}  (Avg/Trade: Rs {df_t['pnl'].mean():+,.2f})")
        print(f" Best / Worst   : Rs {df_t['pnl'].max():+,.2f} / Rs {df_t['pnl'].min():+,.2f}")
        print(f" Profit Factor  : {profit_factor} | Max Drawdown: Rs {max_dd:,.2f}")
        print("-" * 96)
        print(f"{'ENTRY TIME':<17} {'EXIT TIME':<17} {'STRIKE':>7} {'SPOT IN->OUT':<19} {'OPT IN->OUT':<16} {'P&L':>10} {'REASON'}")
        print("-" * 96)
        for _, r in df_t.iterrows():
            spot_mv = f"{r['entry_spot']:.0f}->{r['exit_spot']:.0f}"
            opt_mv = f"{r['entry_opt']:.1f}->{r['exit_opt']:.1f}"
            print(
                f"{r['entry_time']:<17} {r['exit_time']:<17} {int(r['strike']):>7} "
                f"{spot_mv:<19} {opt_mv:<16} {r['pnl']:>+10,.2f} {r['exit_reason']}"
            )
        print("=" * 96 + "\n")
        self.jlog.log(
            "backtest_completed",
            total_trades=total,
            win_rate_pct=round(win_rate, 2),
            net_pnl=round(float(net_pnl), 2),
            profit_factor=profit_factor,
            max_drawdown=round(float(max_dd), 2),
        )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="ICICI Breeze NIFTY 15m Automated Trader")
    parser.add_argument("--ini", default=str(INI_PATH), help="Path to nifty15min_trade_bot.ini")
    parser.add_argument("--mode", choices=["PAPER", "LIVE", "TEST"], help="Override mode from INI")
    parser.add_argument("--from-date", dest="from_date", help="Start date (YYYY-MM-DD) for TEST mode")
    parser.add_argument("--to-date", dest="to_date", help="End date (YYYY-MM-DD) for TEST mode")
    args = parser.parse_args()

    cfg = load_config(Path(args.ini))
    if args.mode:
        cfg["mode"] = args.mode.upper()
    if args.from_date:
        cfg["from_date"] = args.from_date.strip()
    if args.to_date:
        cfg["to_date"] = args.to_date.strip()

    bot = Nifty15MinTradeBot(cfg)
    if cfg["mode"] == "TEST":
        bot.run_backtest(cfg["from_date"], cfg["to_date"])
    else:
        bot.run_realtime()


if __name__ == "__main__":
    main()