import json
import logging
import os
import platform
import re
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
from breeze_connect import BreezeConnect
from kiteconnect import KiteConnect

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), "IST")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


# ==========================================
# ENVIRONMENT & CONFIG LOADERS (rcstock style)
# ==========================================
def load_env(filepath: str) -> Dict[str, str]:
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

DATA_BROKER_KEY = "zerodha-rax"   # Read 5m candles & live quote from Zerodha
TRADE_BROKER_KEY = "ic-llp"       # Place 1-lot ATM CE orders on ICICI Direct LLP
NTFY_TOPIC = "rcstock_5min_trade" # Push alert topic on https://ntfy.sh/rcstock_5min_trade


def _resolve_file(filename: str, env_override_key: str) -> str:
    explicit = (_local_boot.get(env_override_key) or os.getenv(env_override_key, "")).strip()
    if explicit and os.path.exists(explicit):
        return explicit

    candidates = [
        os.path.join(BASE_DIR, "libs", filename),
        os.path.join(BASE_DIR, filename),
        os.path.join(BASE_DIR, "market", filename),
        os.path.join(BASE_DIR, "autotrade", filename),
        os.path.join(SCRIPT_DIR, filename),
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
        return os.path.join(log_dir, "nifty_5m_kite_icllp.log")
    return os.path.join(SCRIPT_DIR, "nifty_5m_kite_icllp.log")


BROKER_SESSION_PATH = _resolve_file("broker_session.json", "BROKER_SESSION")
BROKER_CONFIG_PATH = _resolve_file("broker.config", "BROKER_CONFIG")
LOG_FILE = _resolve_log_file()

# ==========================================
# TRADING PARAMETERS (5-Minute Execution)
# ==========================================
NIFTY_INSTRUMENT_TOKEN = 256265           # Zerodha NSE:NIFTY 50 instrument token
NIFTY_QUOTE_SYMBOL = "NSE:NIFTY 50"

STOCK_CODE = "NIFTY"
EXCHANGE_CODE = "NFO"
EXPIRY_DATE = "2026-12-29T06:00:00.000Z"  # Next Tuesday weekly expiry (ISO format for Breeze)
LOT_SIZE = 65                             # Current NIFTY lot size (1 lot = 65 units)
STRIKE_STEP = 50                          # NIFTY strike interval

SMA_PERIOD = 100
RSI_PERIOD = 14
ENTRY_TRIGGER_SPOT = 25425.0              # Set to 0.0 to rely purely on 5m Close > 100-SMA
STOP_LOSS_POINTS = 55.0                   # Spot SL below entry spot
TARGET_POINTS = 95.0                      # Spot Target above entry spot
USE_CLOSED_CANDLE = True                  # True = evaluate confirmed closed 5m candle (matches TradingView)
DRY_RUN = True                            # Set to False for LIVE order placement on ic-llp

# ==========================================
# LOGGING SETUP
# ==========================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("Nifty5mKiteIciciBot")


def now_ist() -> datetime:
    return datetime.now(IST)


def _mask_secret(val: str, visible: int = 4) -> str:
    if not val:
        return "<EMPTY>"
    if len(val) <= visible * 2:
        return "*" * len(val)
    return f"{val[:visible]}...{val[-visible:]}"


def get_atm_strike(spot_price: float) -> int:
    return int(round(spot_price / STRIKE_STEP) * STRIKE_STEP)


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Computes Wilder's RSI(14) matching TradingView's ta.rsi()."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))


def wait_until_next_5min_candle():
    """Sleeps until 3 seconds after the next 5-minute mark (e.g., 11:05:03)."""
    current = now_ist()
    minutes_to_add = 5 - (current.minute % 5)
    next_run = (current + timedelta(minutes=minutes_to_add)).replace(second=3, microsecond=0)
    sleep_seconds = (next_run - current).total_seconds()
    if sleep_seconds > 0:
        logger.info(f"Waiting {sleep_seconds:.1f}s until next 5-min check at {next_run.strftime('%H:%M:%S')} IST...")
        time.sleep(sleep_seconds)


class HybridNifty5mBot:
    def __init__(self):
        self.env_cfg = {
            **load_env(MARKET_ENV),
            **load_env(LIBS_ENV),
            **_local_boot,
        }
        self.ntfy_topic = NTFY_TOPIC
        self.broker_configs = self._load_broker_config()
        self.sessions = self._load_broker_sessions()

        # Zerodha (Data Feed)
        self.kite_api_key = ""
        self.kite_access_token = ""
        self.kite: Optional[KiteConnect] = None

        # ICICI Direct Breeze (ic-llp Order Execution)
        self.ic_api_key = ""
        self.ic_api_secret = ""
        self.ic_session_token = ""
        self.ic_allow_trading = False
        self.breeze: Optional[BreezeConnect] = None

        # Position State
        self.in_position = False
        self.active_strike: Optional[int] = None
        self.entry_spot = 0.0
        self.sl_spot = 0.0
        self.target_spot = 0.0
        self.entry_order_id: Optional[str] = None

    # ==========================================
    # NTFY PUSH NOTIFICATIONS
    # ==========================================
    def send_ntfy(
        self,
        title: str,
        message: str,
        priority: str = "default",
        tags: str = "chart_with_upwards_trend",
    ) -> bool:
        safe_title = title.replace("₹", "Rs ").encode("ascii", "ignore").decode().strip() or "rcstock 5m bot"
        logger.info(f"[NTFY -> {self.ntfy_topic}] {safe_title} | {message.replace(chr(10), ' ; ')}")
        try:
            r = requests.post(
                f"https://ntfy.sh/{self.ntfy_topic}",
                data=message.encode("utf-8"),
                headers={
                    "Title": safe_title,
                    "Priority": priority,
                    "Tags": tags,
                },
                timeout=10,
            )
            if not r.ok:
                logger.warning(f"ntfy.sh returned HTTP {r.status_code}: {r.text[:120]}")
            return r.ok
        except Exception as e:
            logger.warning(f"ntfy.sh push error: {type(e).__name__}: {e}")
            return False

    # ==========================================
    # CONFIG & SESSION HELPERS
    # ==========================================
    def _get_env(self, key: str, default: str = "") -> str:
        val = self.env_cfg.get(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
        return os.getenv(key, default).strip()

    def _resolve_placeholders(self, obj: Any) -> Any:
        """Resolves ${VAR_NAME} placeholders inside broker.config from .env."""
        if isinstance(obj, str):
            def repl(match):
                var_name = match.group(1)
                return self._get_env(var_name, "")
            return re.sub(r"\$\{([A-Za-z0-9_]+)\}", repl, obj)
        if isinstance(obj, dict):
            return {k: self._resolve_placeholders(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._resolve_placeholders(v) for v in obj]
        return obj

    def _load_broker_config(self) -> Dict[str, Any]:
        if not os.path.exists(BROKER_CONFIG_PATH):
            logger.warning(f"broker.config not found at {BROKER_CONFIG_PATH}; falling back to .env keys.")
            return {}
        with open(BROKER_CONFIG_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return self._resolve_placeholders(raw)

    def _load_broker_sessions(self) -> Dict[str, Any]:
        if not os.path.exists(BROKER_SESSION_PATH):
            return {}
        with open(BROKER_SESSION_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    # ==========================================
    # STARTUP DIAGNOSTICS (QUIT IF EITHER FAILS)
    # ==========================================
    def run_startup_diagnostics(self) -> bool:
        results: List[Tuple[str, str, str, bool]] = []

        def report(ok: bool, name: str, detail: str = "", critical: bool = True) -> bool:
            status = "PASS" if ok else ("FAIL" if critical else "WARN")
            results.append((status, name, detail, critical))
            msg = f"[{status}] {name:<26} {detail}"
            if ok or not critical:
                logger.info(msg)
            else:
                logger.error(msg)
            return ok

        print("\n" + "=" * 84)
        print(" STARTUP API DIAGNOSTICS (Zerodha Data + ICICI ic-llp Execution + ntfy)")
        print("=" * 84)

        report(True, "Machine / Clock", f"{platform.node()} | {now_ist().strftime('%Y-%m-%d %H:%M:%S IST')}", critical=False)
        report(os.path.exists(BROKER_SESSION_PATH), "broker_session.json", BROKER_SESSION_PATH)
        report(os.path.exists(BROKER_CONFIG_PATH), "broker.config", BROKER_CONFIG_PATH, critical=False)

        if not os.path.exists(BROKER_SESSION_PATH):
            self._abort_if_failed(results)
            return False

        self.sessions = self._load_broker_sessions()

        # ------------------------------------------
        # 1. VERIFY ZERODHA API (zerodha-rax)
        # ------------------------------------------
        z_cfg = self.broker_configs.get(DATA_BROKER_KEY, {})
        z_sess = self.sessions.get(DATA_BROKER_KEY, {})

        self.kite_api_key = (
            str(z_cfg.get("api_key", "")).strip()
            or str(z_sess.get("api_key", "")).strip()
            or self._get_env("ZERODHA_RAX_API_KEY")
        )
        self.kite_access_token = (
            str(z_sess.get("token", "")).strip()
            or self._get_env("ZERODHA_RAX_ACCESS_TOKEN")
        )

        z_creds_ok = report(
            bool(self.kite_api_key and self.kite_access_token),
            f"Zerodha Creds ({DATA_BROKER_KEY})",
            f"key={_mask_secret(self.kite_api_key)} | token={_mask_secret(self.kite_access_token)}",
        )

        live_spot_test = 0.0
        if z_creds_ok:
            try:
                socket.gethostbyname("api.kite.trade")
                self.kite = KiteConnect(api_key=self.kite_api_key)
                self.kite.set_access_token(self.kite_access_token)

                t0 = time.time()
                profile = self.kite.profile()
                ms_prof = (time.time() - t0) * 1000
                report(
                    True,
                    "Zerodha API (profile)",
                    f"{profile.get('user_name', '?')} ({profile.get('user_id', '?')}) | {ms_prof:.0f} ms",
                )

                t1 = time.time()
                q = self.kite.quote([NIFTY_QUOTE_SYMBOL])
                ms_q = (time.time() - t1) * 1000
                live_spot_test = float(q[NIFTY_QUOTE_SYMBOL]["last_price"])
                report(
                    live_spot_test > 0,
                    "Zerodha API (NIFTY Quote)",
                    f"{NIFTY_QUOTE_SYMBOL} = {live_spot_test:.2f} | {ms_q:.0f} ms",
                )
            except Exception as e:
                report(False, "Zerodha API Check", f"{type(e).__name__}: {e}")

        # ------------------------------------------
        # 2. VERIFY ICICI BREEZE API (ic-llp)
        # ------------------------------------------
        ic_cfg = self.broker_configs.get(TRADE_BROKER_KEY, {})
        ic_sess = self.sessions.get(TRADE_BROKER_KEY, {})

        self.ic_api_key = (
            str(ic_cfg.get("api_key", "")).strip()
            or self._get_env("IC_LLP_API_KEY")
        )
        self.ic_api_secret = (
            str(ic_cfg.get("api_secret", "")).strip()
            or self._get_env("IC_LLP_API_SECRET")
        )
        self.ic_session_token = str(ic_sess.get("token", "")).strip()
        self.ic_allow_trading = bool(ic_cfg.get("allow_trading", True))

        ic_creds_ok = report(
            bool(self.ic_api_key and self.ic_api_secret and self.ic_session_token),
            f"ICICI Creds ({TRADE_BROKER_KEY})",
            f"key={_mask_secret(self.ic_api_key)} | token={_mask_secret(self.ic_session_token)} | client={ic_sess.get('client_code', '?')}",
        )

        if not DRY_RUN:
            report(
                self.ic_allow_trading,
                f"ICICI allow_trading",
                f"allow_trading={self.ic_allow_trading} in broker.config",
            )

        if ic_creds_ok:
            try:
                socket.gethostbyname("api.icicidirect.com")
                self.breeze = BreezeConnect(api_key=self.ic_api_key)

                t0 = time.time()
                self.breeze.generate_session(
                    api_secret=self.ic_api_secret,
                    session_token=self.ic_session_token,
                )
                ms_sess = (time.time() - t0) * 1000

                # Verify active session using get_customer_details + option quote
                cust = self.breeze.get_customer_details(api_session=self.ic_session_token)
                cust_ok = isinstance(cust, dict) and cust.get("Status") == 200
                if not cust_ok:
                    raise RuntimeError(f"get_customer_details failed: {cust}")

                user_info = cust.get("Success", {})
                client_name = user_info.get("idirect_user_name") or ic_sess.get("client_name", "RCPRO VENTURES LLP")
                report(
                    True,
                    "ICICI Breeze (Session)",
                    f"{client_name} ({ic_sess.get('client_code', 'AK326606')}) | {ms_sess:.0f} ms",
                )

                # Test NFO option quote lookup on Breeze
                test_strike = get_atm_strike(live_spot_test) if live_spot_test > 0 else 25400
                t1 = time.time()
                opt_resp = self.breeze.get_quotes(
                    stock_code=STOCK_CODE,
                    exchange_code=EXCHANGE_CODE,
                    expiry_date=EXPIRY_DATE,
                    product_type="options",
                    right="call",
                    strike_price=str(test_strike),
                )
                ms_opt = (time.time() - t1) * 1000
                opt_ok = isinstance(opt_resp, dict) and opt_resp.get("Status") == 200 and bool(opt_resp.get("Success"))
                if not opt_ok:
                    raise RuntimeError(f"NFO Option Quote failed for {test_strike} CE ({EXPIRY_DATE[:10]}): {opt_resp}")

                opt_ltp = float(opt_resp["Success"][0]["ltp"])
                report(
                    True,
                    "ICICI Breeze (NFO Quote)",
                    f"{STOCK_CODE} {EXPIRY_DATE[:10]} {test_strike} CE LTP = {opt_ltp:.2f} | {ms_opt:.0f} ms",
                )
            except Exception as e:
                report(False, "ICICI Breeze API Check", f"{type(e).__name__}: {e}")

        # ------------------------------------------
        # 3. CHECK RESULT & NTFY NOTIFICATION
        # ------------------------------------------
        failures = [r for r in results if r[0] == "FAIL"]
        print("=" * 84)
        if failures:
            print(f" RESULT: FAILED ({len(failures)} critical error(s)) -> QUITTING BOT")
            print("=" * 84 + "\n")
            self._abort_if_failed(results)
            return False

        print(" RESULT: ALL APIS HEALTHY -> STARTING 5-MIN BOT")
        print("=" * 84 + "\n")

        self.send_ntfy(
            title="5-Min NIFTY Bot STARTED",
            message=(
                f"Host: {platform.node()} | Time: {now_ist().strftime('%H:%M:%S IST')}\n"
                f"Data: Zerodha ({DATA_BROKER_KEY}) | Spot: {live_spot_test:.2f}\n"
                f"Exec: ICICI ({TRADE_BROKER_KEY}) | Lot: {LOT_SIZE} | Expiry: {EXPIRY_DATE[:10]} | DRY_RUN={DRY_RUN}"
            ),
            priority="high",
            tags="rocket",
        )
        return True

    def _abort_if_failed(self, results: List[Tuple[str, str, str, bool]]):
        failures = [f"- {name}: {detail}" for status, name, detail, _ in results if status == "FAIL"]
        err_summary = "\n".join(failures)
        logger.critical(f"Startup check failed. Exiting immediately:\n{err_summary}")
        self.send_ntfy(
            title="5-Min NIFTY Bot STOPPED (API Check Failed)",
            message=f"Time: {now_ist().strftime('%Y-%m-%d %H:%M:%S IST')}\n{err_summary}",
            priority="urgent",
            tags="rotating_light",
        )

    def refresh_tokens_if_updated(self):
        """Hot-reloads Zerodha & ICICI session tokens if broker_session.json changed on disk."""
        if not os.path.exists(BROKER_SESSION_PATH):
            return
        latest_sessions = self._load_broker_sessions()

        new_z_tok = str(latest_sessions.get(DATA_BROKER_KEY, {}).get("token", "")).strip()
        if new_z_tok and new_z_tok != self.kite_access_token and self.kite:
            self.kite_access_token = new_z_tok
            self.kite.set_access_token(self.kite_access_token)
            logger.info(f"Hot-reloaded {DATA_BROKER_KEY} token from broker_session.json.")

        new_ic_tok = str(latest_sessions.get(TRADE_BROKER_KEY, {}).get("token", "")).strip()
        if new_ic_tok and new_ic_tok != self.ic_session_token and self.breeze:
            self.ic_session_token = new_ic_tok
            self.breeze.generate_session(api_secret=self.ic_api_secret, session_token=self.ic_session_token)
            logger.info(f"Hot-reloaded {TRADE_BROKER_KEY} session token from broker_session.json.")

    # ==========================================
    # ZERODHA MARKET DATA (5m + Resampled 1H)
    # ==========================================
    def get_zerodha_live_spot(self) -> float:
        q = self.kite.quote([NIFTY_QUOTE_SYMBOL])
        return float(q[NIFTY_QUOTE_SYMBOL]["last_price"])

    def fetch_zerodha_market_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        to_dt = now_ist()
        from_dt = to_dt - timedelta(days=25)

        records = self.kite.historical_data(
            instrument_token=NIFTY_INSTRUMENT_TOKEN,
            from_date=from_dt.strftime("%Y-%m-%d %H:%M:%S"),
            to_date=to_dt.strftime("%Y-%m-%d %H:%M:%S"),
            interval="5minute",
            continuous=False,
            oi=False,
        )

        if not records:
            raise RuntimeError("Zerodha historical_data returned empty list for NIFTY 50.")

        df_5m = pd.DataFrame(records)
        df_5m["dt"] = pd.to_datetime(df_5m["date"])
        if df_5m["dt"].dt.tz is None:
            df_5m["dt"] = df_5m["dt"].dt.tz_localize(IST)
        else:
            df_5m["dt"] = df_5m["dt"].dt.tz_convert(IST)

        df_5m = df_5m.sort_values("dt").drop_duplicates(subset=["dt"]).reset_index(drop=True)
        for col in ["open", "high", "low", "close"]:
            df_5m[col] = df_5m[col].astype(float)

        # 5-Minute Indicators
        df_5m["sma100"] = df_5m["close"].rolling(window=SMA_PERIOD).mean()
        df_5m["rsi14"] = compute_rsi(df_5m["close"], RSI_PERIOD)

        # Resample 5m -> 1-Hour Candles aligned to NSE 09:15 market open
        df_indexed = df_5m.set_index("dt")
        df_1h = df_indexed.resample("60min", origin="start_day", offset="15min").agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
        }).dropna().reset_index()

        # 1-Hour Indicators
        df_1h["sma100"] = df_1h["close"].rolling(window=SMA_PERIOD).mean()
        df_1h["rsi14"] = compute_rsi(df_1h["close"], RSI_PERIOD)

        return df_5m, df_1h

    # ==========================================
    # ICICI DIRECT BREEZE (ic-llp) EXECUTION
    # ==========================================
    def get_icici_option_ltp(self, strike: int) -> float:
        resp = self.breeze.get_quotes(
            stock_code=STOCK_CODE,
            exchange_code=EXCHANGE_CODE,
            expiry_date=EXPIRY_DATE,
            product_type="options",
            right="call",
            strike_price=str(strike),
        )
        if resp.get("Status") == 200 and resp.get("Success"):
            return float(resp["Success"][0]["ltp"])
        logger.warning(f"ICICI Breeze option quote warning for {strike} CE: {resp}")
        return 0.0

    def place_icici_atm_call_order(self, action: str, strike: int) -> Tuple[str, float]:
        """Places a 1-lot (65 qty) buy/sell ATM Call order in ICICI Direct (ic-llp)."""
        if not self.ic_allow_trading:
            raise RuntimeError(f"Trading blocked: allow_trading=false for '{TRADE_BROKER_KEY}' in broker.config.")

        validity_date = now_ist().strftime("%Y-%m-%dT06:00:00.000Z")
        opt_ltp = self.get_icici_option_ltp(strike)

        logger.info(
            f"[ICICI {TRADE_BROKER_KEY.upper()} ORDER] Action: {action.upper()} | "
            f"{STOCK_CODE} {EXPIRY_DATE[:10]} {strike} CE | Qty: {LOT_SIZE} (1 Lot) | Est. LTP: {opt_ltp:.2f}"
        )

        if DRY_RUN:
            fake_id = f"DRYRUN_ICLLP_{int(time.time())}"
            logger.info(f"[DRY RUN] Simulated {action.upper()} order on {TRADE_BROKER_KEY}. Order ID: {fake_id}")
            return fake_id, opt_ltp

        order_resp = self.breeze.place_order(
            stock_code=STOCK_CODE,
            exchange_code=EXCHANGE_CODE,
            product="options",
            action=action.lower(),          # "buy" or "sell"
            order_type="market",
            stoploss="",
            quantity=str(LOT_SIZE),
            price="",
            validity="day",
            validity_date=validity_date,
            disclosed_quantity="0",
            expiry_date=EXPIRY_DATE,
            right="call",
            strike_price=str(strike),
            user_remark="KiteData_Icici5mATMCall",
        )

        logger.info(f"[ICICI {TRADE_BROKER_KEY.upper()} RESPONSE] {order_resp}")
        if order_resp.get("Status") == 200 and order_resp.get("Success"):
            return str(order_resp["Success"]["order_id"]), opt_ltp
        raise RuntimeError(f"ICICI Breeze order failed: {order_resp}")

    # ==========================================
    # VERIFICATION DASHBOARD & ANALYSIS
    # ==========================================
    def print_verification_dashboard(self, live_ltp: float, df_5m: pd.DataFrame, df_1h: pd.DataFrame) -> Dict[str, Any]:
        c5_closed = df_5m.iloc[-2]
        c5_live = df_5m.iloc[-1]
        c5_prev = df_5m.iloc[-3]

        c1_closed = df_1h.iloc[-2]
        c1_live = df_1h.iloc[-1]

        eval_5m = c5_closed if USE_CLOSED_CANDLE else c5_live
        spot = float(eval_5m["close"])
        sma_5m = float(eval_5m["sma100"]) if pd.notna(eval_5m["sma100"]) else 0.0
        rsi_5m = float(eval_5m["rsi14"]) if pd.notna(eval_5m["rsi14"]) else 50.0

        sma_1h_live = float(c1_live["sma100"]) if pd.notna(c1_live["sma100"]) else 0.0
        rsi_1h_live = float(c1_live["rsi14"]) if pd.notna(c1_live["rsi14"]) else 50.0
        sma_1h_closed = float(c1_closed["sma100"]) if pd.notna(c1_closed["sma100"]) else 0.0
        rsi_1h_closed = float(c1_closed["rsi14"]) if pd.notna(c1_closed["rsi14"]) else 50.0

        atm_strike = get_atm_strike(live_ltp if live_ltp > 0 else spot)
        atm_ce_ltp = self.get_icici_option_ltp(atm_strike)

        bias_1h = "BULLISH" if (sma_1h_live > 0 and spot > sma_1h_live) else "BEARISH"
        bias_5m = "BULLISH" if (sma_5m > 0 and spot > sma_5m) else "BEARISH"

        sep = "=" * 88
        logger.info(sep)
        logger.info(
            f"VERIFICATION SNAPSHOT (Data: {DATA_BROKER_KEY} | Exec: {TRADE_BROKER_KEY}) | "
            f"{now_ist().strftime('%Y-%m-%d %H:%M:%S')} IST"
        )
        logger.info(
            f"  Zerodha Live Spot: {live_ltp:.2f} | ICICI {atm_strike} CE LTP: {atm_ce_ltp:.2f} | "
            f"Expiry: {EXPIRY_DATE[:10]} | Lot: {LOT_SIZE}"
        )
        logger.info("-" * 88)
        logger.info("  [5-MINUTE CHART LEVELS - Zerodha Feed] (Execution Timeframe)")
        logger.info(
            f"    • Closed Bar ({c5_closed['dt'].strftime('%Y-%m-%d %H:%M')}): "
            f"O={c5_closed['open']:.2f} H={c5_closed['high']:.2f} L={c5_closed['low']:.2f} C={c5_closed['close']:.2f} | "
            f"100-SMA={c5_closed['sma100']:.2f} | RSI(14)={c5_closed['rsi14']:.2f}"
        )
        logger.info(
            f"    • Latest Bar ({c5_live['dt'].strftime('%Y-%m-%d %H:%M')}): "
            f"O={c5_live['open']:.2f} H={c5_live['high']:.2f} L={c5_live['low']:.2f} C={c5_live['close']:.2f} | "
            f"100-SMA={c5_live['sma100']:.2f} | RSI(14)={c5_live['rsi14']:.2f}"
        )
        logger.info("-" * 88)
        logger.info("  [1-HOUR CHART LEVELS - NSE 09:15 Aligned] (Trend Context)")
        logger.info(
            f"    • Closed 1H  ({c1_closed['dt'].strftime('%Y-%m-%d %H:%M')}): "
            f"O={c1_closed['open']:.2f} H={c1_closed['high']:.2f} L={c1_closed['low']:.2f} C={c1_closed['close']:.2f} | "
            f"100-SMA={sma_1h_closed:.2f} | RSI(14)={rsi_1h_closed:.2f}"
        )
        logger.info(
            f"    • Current 1H ({c1_live['dt'].strftime('%Y-%m-%d %H:%M')}): "
            f"O={c1_live['open']:.2f} H={c1_live['high']:.2f} L={c1_live['low']:.2f} C={c1_live['close']:.2f} | "
            f"100-SMA={sma_1h_live:.2f} | RSI(14)={rsi_1h_live:.2f}"
        )
        logger.info("-" * 88)
        logger.info("  [TRACKED STRATEGY LEVELS]")
        if self.in_position:
            logger.info(
                f"    • Active ICICI Position: LONG 1 Lot {self.active_strike} CE | Entry Spot: {self.entry_spot:.2f} | "
                f"Spot SL: {self.sl_spot:.2f} | Spot Target: {self.target_spot:.2f} | 5M 100-SMA Exit: {sma_5m:.2f}"
            )
        else:
            logger.info(
                f"    • Flat (No Position) | Entry Trigger Spot: {ENTRY_TRIGGER_SPOT:.2f} | "
                f"5M 100-SMA Hurdle: {sma_5m:.2f} ({spot - sma_5m:+.2f} pts) | "
                f"Planned SL: -{STOP_LOSS_POINTS:.0f} pts | Planned Target: +{TARGET_POINTS:.0f} pts"
            )
        logger.info("-" * 88)

        if bias_1h == "BULLISH" and bias_5m == "BULLISH":
            thought = "Both 1H and 5M are above their 100-SMAs — bullish alignment favors 5M ATM Call entries."
        elif bias_1h == "BEARISH" and bias_5m == "BULLISH":
            thought = "5M reclaimed its 100-SMA while 1H is still below its 100-SMA — counter-trend bounce; respect tight 5M SL."
        elif bias_1h == "BULLISH" and bias_5m == "BEARISH":
            thought = "1H is bullish, but 5M is below its 100-SMA — waiting for 5M reclaim before buying ATM CE."
        else:
            thought = (
                f"Both 1H ({spot - sma_1h_live:+.1f} pts vs 100-SMA) and 5M ({spot - sma_5m:+.1f} pts vs 100-SMA) "
                f"remain bearish — holding off on Call entries."
            )
        logger.info(f"  [THOUGHTS] {thought}")
        logger.info(sep)

        return {
            "spot": spot,
            "sma_5m": sma_5m,
            "rsi_5m": rsi_5m,
            "prev_close_5m": float(c5_prev["close"]) if USE_CLOSED_CANDLE else float(c5_closed["close"]),
            "bias_1h": bias_1h,
            "bias_5m": bias_5m,
        }

    # ==========================================
    # 5-MINUTE TRADE EXECUTION LOOP
    # ==========================================
    def evaluate_and_trade(self):
        self.refresh_tokens_if_updated()
        live_ltp = self.get_zerodha_live_spot()
        df_5m, df_1h = self.fetch_zerodha_market_data()
        ctx = self.print_verification_dashboard(live_ltp, df_5m, df_1h)

        spot_close = ctx["spot"]
        sma100_5m = ctx["sma_5m"]

        if sma100_5m == 0.0:
            logger.warning("Insufficient 5-minute candles to calculate 100-SMA. Skipping trade evaluation.")
            return

        # 1. Manage Open Position on ICICI Direct (ic-llp)
        if self.in_position:
            exit_reason = None
            if spot_close <= self.sl_spot:
                exit_reason = f"5M Stop-Loss hit (Spot {spot_close:.2f} <= {self.sl_spot:.2f})"
            elif spot_close >= self.target_spot:
                exit_reason = f"5M Target hit (Spot {spot_close:.2f} >= {self.target_spot:.2f})"
            elif spot_close < sma100_5m:
                exit_reason = f"5M Bearish 100-SMA breakdown (Spot {spot_close:.2f} < {sma100_5m:.2f})"

            if exit_reason:
                logger.info(f"[5M ACTION] EXIT TRIGGERED: {exit_reason}")
                exited_strike = self.active_strike
                order_id, exit_opt_ltp = self.place_icici_atm_call_order(action="sell", strike=exited_strike)
                spot_pnl = spot_close - self.entry_spot
                self.in_position = False
                self.active_strike = None

                self.send_ntfy(
                    title=f"EXIT {exited_strike} CE ({'DRY' if DRY_RUN else 'LIVE'})",
                    message=(
                        f"Reason: {exit_reason}\n"
                        f"Spot Exit: {spot_close:.2f} (Spot P&L: {spot_pnl:+.1f} pts)\n"
                        f"Option LTP: Rs {exit_opt_ltp:.2f} | Qty: {LOT_SIZE} | Order: {order_id}"
                    ),
                    priority="urgent",
                    tags="rotating_light",
                )
            else:
                opt_ltp = self.get_icici_option_ltp(self.active_strike)
                logger.info(
                    f"[5M ACTION] HOLD {self.active_strike} CE (ICICI {TRADE_BROKER_KEY}) | "
                    f"Option LTP: {opt_ltp:.2f} | 5M SL: {self.sl_spot:.2f} | 5M Target: {self.target_spot:.2f}"
                )
            return

        # 2. Evaluate New Entry (Always on 5-Minute Chart -> Execute on ICICI ic-llp)
        bullish_5m_sma = spot_close > sma100_5m
        trigger_ok = (spot_close >= ENTRY_TRIGGER_SPOT) if ENTRY_TRIGGER_SPOT > 0 else True
        momentum_up_5m = spot_close > ctx["prev_close_5m"]

        if bullish_5m_sma and trigger_ok and momentum_up_5m:
            atm_strike = get_atm_strike(live_ltp if live_ltp > 0 else spot_close)
            logger.info(
                f"[5M ACTION] BUY SIGNAL CONFIRMED (1H Context: {ctx['bias_1h']}) | "
                f"5M Spot {spot_close:.2f} > 5M 100-SMA {sma100_5m:.2f}. "
                f"Placing 1 Lot {atm_strike} CE on ICICI ({TRADE_BROKER_KEY})."
            )
            order_id, entry_opt_ltp = self.place_icici_atm_call_order(action="buy", strike=atm_strike)
            self.in_position = True
            self.active_strike = atm_strike
            self.entry_spot = spot_close
            self.sl_spot = round(spot_close - STOP_LOSS_POINTS, 2)
            self.target_spot = round(spot_close + TARGET_POINTS, 2)
            self.entry_order_id = order_id

            self.send_ntfy(
                title=f"BUY 1 Lot {atm_strike} CE ({'DRY' if DRY_RUN else 'LIVE'})",
                message=(
                    f"Account: {TRADE_BROKER_KEY} | Expiry: {EXPIRY_DATE[:10]} | Qty: {LOT_SIZE}\n"
                    f"Entry Spot: {spot_close:.2f} | Est. Option LTP: Rs {entry_opt_ltp:.2f}\n"
                    f"Spot SL: {self.sl_spot:.2f} | Spot Target: {self.target_spot:.2f} | Order: {order_id}"
                ),
                priority="high",
                tags="white_check_mark",
            )
        else:
            logger.info("[5M ACTION] NO TRADE — Waiting for 5-minute bullish setup.")

    def run(self):
        logger.info(
            f"5-Min Loop Active | Data={DATA_BROKER_KEY} | Trade={TRADE_BROKER_KEY} | "
            f"ntfy={self.ntfy_topic} | DRY_RUN={DRY_RUN}"
        )

        while True:
            current = now_ist()
            market_open = current.replace(hour=9, minute=15, second=0, microsecond=0)
            eod_cutoff = current.replace(hour=15, minute=15, second=0, microsecond=0)
            market_close = current.replace(hour=15, minute=30, second=0, microsecond=0)

            if current < market_open:
                logger.info("Market not open yet. Sleeping 60 seconds...")
                time.sleep(60)
                continue

            if current >= market_close:
                logger.info("Market closed (15:30 IST). Stopping bot for the day.")
                self.send_ntfy(
                    title="5-Min NIFTY Bot CLOSED (EOD)",
                    message=f"Market closed at {current.strftime('%H:%M:%S IST')}. Bot exited cleanly.",
                    priority="default",
                    tags="checkered_flag",
                )
                break

            if current >= eod_cutoff and self.in_position:
                logger.info("EOD Square-Off time (15:15 IST) reached. Closing open ICICI CE position.")
                exited_strike = self.active_strike
                order_id, exit_opt_ltp = self.place_icici_atm_call_order(action="sell", strike=exited_strike)
                self.in_position = False
                self.active_strike = None
                self.send_ntfy(
                    title=f"EOD SQUARE-OFF {exited_strike} CE",
                    message=f"15:15 IST intraday cutoff reached. Option LTP: Rs {exit_opt_ltp:.2f} | Order: {order_id}",
                    priority="high",
                    tags="alarm_clock",
                )
                break

            try:
                self.evaluate_and_trade()
            except KeyboardInterrupt:
                logger.info("Bot stopped by user.")
                break
            except Exception as exc:
                logger.exception(f"Error during 5-minute cycle: {exc}")
                self.send_ntfy(
                    title="5-Min NIFTY Bot Cycle Error",
                    message=f"{type(exc).__name__}: {exc}",
                    priority="high",
                    tags="warning",
                )

            wait_until_next_5min_candle()


if __name__ == "__main__":
    args = set(sys.argv[1:])
    bot = HybridNifty5mBot()

    ready = bot.run_startup_diagnostics()
    if "--check" in args:
        sys.exit(0 if ready else 1)
    if not ready:
        sys.exit(1)

    bot.run()
