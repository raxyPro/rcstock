"""
ai_breeze_tools.py
JSON-sanitized ICICI Direct Breeze toolset & background SL/Target watcher
for Gemini function calling (`ai_breeze_autonomous_strategy_bot.py`).
"""

import json
import math
import os
import socket
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd
import urllib3.util.connection as urllib3_cn

# Force IPv4 on dual-stack networks where only IPv4 is whitelisted
urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

SCRIPT_DIR = Path(__file__).resolve().parent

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

from srvBreeze import BreezeError, BreezeSessionError, BreezeTradingDisabled, SrvBreeze, to_breeze_date, to_frame  # noqa: E402


def _parse_any_date(raw_dt: str) -> Optional[datetime]:
    s = raw_dt.strip()
    if not s:
        return None
    if "T" in s:
        s = s.split("T")[0]
    for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%b-%y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _normalize_date_ymd(raw_dt: str) -> str:
    """Converts '25-Jan-27', '25-Jan-2027', or '2027-01-25' into 'YYYY-MM-DD'."""
    dt = _parse_any_date(raw_dt)
    if dt is not None:
        return dt.strftime("%Y-%m-%d")
    iso = to_breeze_date(raw_dt.strip())
    return iso.split("T")[0] if isinstance(iso, str) and "T" in iso else raw_dt.strip()


def _format_expiry(raw_dt: str, target_fmt: str = "%d-%b-%Y") -> str:
    """Formats any input date into the exact string format configured in INI (e.g. '25-Jan-2027')."""
    dt = _parse_any_date(raw_dt)
    if dt is not None:
        return dt.strftime(target_fmt)
    return raw_dt.strip()


# ---------------------------------------------------------------------------
# Strict JSON Sanitizer (prevents `NaN` / `Inf` / Pandas scalar errors in Gemini API)
# ---------------------------------------------------------------------------
def sanitize_for_json(obj: Any) -> Any:
    """Recursively converts NaN/Inf, Pandas/NumPy objects, and datetimes into strict JSON primitives."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, pd.DataFrame):
        if obj.empty:
            return []
        return sanitize_for_json(obj.to_dict(orient="records"))
    if isinstance(obj, pd.Series):
        return sanitize_for_json(obj.to_dict())
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, np.bool_):
        return bool(obj)
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


# ---------------------------------------------------------------------------
# Breeze Toolset & Background SL / Target Risk Engine
# ---------------------------------------------------------------------------
class BreezeAiToolset:
    def __init__(
        self,
        cfg: Dict[str, Any],
        log_fn: Callable[[str], None],
        notify_fn: Callable[[str, str, str], None],
        state_file: Path,
    ):
        self.cfg = cfg
        self.mode = cfg["mode"]  # PAPER or LIVE
        self.log = log_fn
        self.notify = notify_fn
        self.state_file = state_file
        self.breeze = SrvBreeze(cfg["broker_profile"])
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._watcher_thread: Optional[threading.Thread] = None
        self._sym_cache: Dict[str, str] = {}
        self.state = self._load_state()

    def _load_state(self) -> Dict[str, Any]:
        default_state: Dict[str, Any] = {
            "active_legs": [],
            "exit_rules": {},
            "closed_history": [],
        }
        if self.state_file.exists():
            try:
                loaded = json.loads(self.state_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    default_state["active_legs"] = list(loaded.get("active_legs") or [])
                    default_state["exit_rules"] = dict(loaded.get("exit_rules") or {})
                    default_state["closed_history"] = list(loaded.get("closed_history") or [])
            except Exception:
                pass
        return default_state

    def _save_state(self) -> None:
        payload = json.dumps(self.state, indent=2, default=str)
        with self._lock:
            tmp = self.state_file.with_suffix(".tmp")
            for attempt in range(8):
                try:
                    tmp.write_text(payload, encoding="utf-8")
                    tmp.replace(self.state_file)
                    return
                except PermissionError:
                    time.sleep(0.08 * (attempt + 1))

            for attempt in range(5):
                try:
                    with open(self.state_file, "w", encoding="utf-8") as f:
                        f.write(payload)
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                    return
                except PermissionError:
                    time.sleep(0.1)

    def _resolve_ic_sym(self, symbol: str, exchange: str = "NSE") -> str:
        lookup_exg = "NSE" if exchange.upper() in ("NFO", "NSE") else exchange.upper()
        key = f"{lookup_exg}:{symbol.strip().upper()}"
        if key in self._sym_cache:
            return self._sym_cache[key]
        try:
            res = self.breeze.names(exchange_code=lookup_exg, stock_code=symbol.strip().upper(), raw=True)
            if isinstance(res, dict) and res.get("isec_stock_code"):
                ic_code = str(res["isec_stock_code"]).strip().upper()
                self._sym_cache[key] = ic_code
                return ic_code
        except Exception:
            pass
        fallback = symbol.strip().upper()
        self._sym_cache[key] = fallback
        return fallback

    def _calc_limit_price(self, action: str, ltp: float) -> str:
        buf = self.cfg.get("limit_buffer_pct", 0.50) / 100.0
        raw_p = ltp * (1.0 + buf) if action.lower() == "buy" else max(0.05, ltp * (1.0 - buf))
        tick_p = round(round(raw_p / 0.05) * 0.05, 2)
        return f"{tick_p:.2f}"

    def _fetch_actual_fill_price(self, oid: str, fallback_price: float) -> float:
        """Queries Breeze trade_detail briefly in LIVE mode to capture actual executed price."""
        if self.mode != "LIVE" or not oid:
            return fallback_price
        for _ in range(3):
            time.sleep(0.4)
            try:
                td = self.breeze.trade_detail(order_id=oid)
                if isinstance(td, pd.DataFrame) and not td.empty and "avg" in td.columns:
                    avg_val = float(td["avg"].astype(float).mean())
                    if avg_val > 0:
                        return round(avg_val, 2)
                elif isinstance(td, dict) and float(td.get("avg") or 0) > 0:
                    return round(float(td["avg"]), 2)
            except Exception:
                pass
        return fallback_price

    def _query_raw_option_chain_df(self, ic_sym: str, expiry_date: str, right_norm: str) -> pd.DataFrame:
        """
        Calls `isec.get_option_chain_quotes` directly with `expiry_date` formatted per `expiry_date_format`
        in `ai_breeze_bot.ini`, `right` ('call'/'put'), and `strike_price=''`.
        """
        exp_fmt = _format_expiry(expiry_date, self.cfg.get("expiry_date_format", "%d-%b-%Y"))
      
        print(f"Fetching option chain for {ic_sym} on {exp_fmt} ({right_norm})...")
        
        raw_res = self.breeze.isec.get_option_chain_quotes(
            stock_code=ic_sym,
            exchange_code="NFO",
            product_type="options",
            expiry_date=exp_fmt,
            right=right_norm,
            strike_price="",
        )
        if not isinstance(raw_res, dict):
            raise BreezeError(f"Unexpected option chain response: {raw_res}")
        if raw_res.get("Status") not in (200, None) or (raw_res.get("Error") and not raw_res.get("Success")):
            raise BreezeError(str(raw_res.get("Error") or f"Status {raw_res.get('Status')}"))
        df = to_frame(raw_res.get("Success"))
        return df if isinstance(df, pd.DataFrame) else pd.DataFrame()

    def _fetch_option_ltp(self, ic_sym: str, expiry_date: str, strike_price: float, right: str) -> Optional[float]:
        try:
            exp_ymd = _normalize_date_ymd(expiry_date)
            stk_fmt = int(strike_price) if float(strike_price).is_integer() else strike_price
            cont_str = f"{ic_sym}|{exp_ymd}|{stk_fmt}|{right.capitalize()}"
            q = self.breeze.contract_quote(cont_str, exchange_code="NFO")
            if isinstance(q, pd.DataFrame) and not q.empty:
                val = float(q.iloc[0].get("ltp") or q.iloc[0].get("close") or 0.0)
                return val if val > 0 else None
            if isinstance(q, dict):
                val = float(q.get("ltp") or q.get("close") or 0.0)
                return val if val > 0 else None
        except Exception:
            pass
        return None

    def _fetch_cash_ltp(self, ic_sym: str, exchange: str = "NSE") -> Optional[float]:
        try:
            q = self.breeze.cash_quote(ic_sym, exchange_code=exchange.upper())
            if isinstance(q, pd.DataFrame) and not q.empty:
                val = float(q.iloc[0].get("ltp") or q.iloc[0].get("close") or 0.0)
                return val if val > 0 else None
            if isinstance(q, dict):
                val = float(q.get("ltp") or q.get("close") or 0.0)
                return val if val > 0 else None
        except Exception:
            pass
        return None

    # -----------------------------------------------------------------------
    # Tools Exposed to Gemini Function Calling
    # -----------------------------------------------------------------------
    def get_gemini_tools(self) -> List[Callable[..., Any]]:
        """Returns the list of Python callables registered with Gemini."""
        return [
            self.get_spot_quote,
            self.get_option_chain,
            self.get_positions_and_funds,
            self.place_option_order,
            self.place_cash_order,
            self.arm_strategy_exit_rules,
            self.square_off_all_strategy_legs,
        ]

    def get_spot_quote(self, symbol: str, exchange_code: str = "NSE") -> Dict[str, Any]:
        """
        Fetches the live spot quote (LTP, open, high, low, previous close) for an equity or index
        such as BSE, NIFTY, BANKNIFTY, RELIANCE, TCS, etc.
        """
        ic_sym = self._resolve_ic_sym(symbol, exchange_code)
        try:
            q = self.breeze.cash_quote(ic_sym, exchange_code=exchange_code.upper())
            if isinstance(q, pd.DataFrame) and not q.empty:
                row = q.iloc[0].to_dict()
            elif isinstance(q, dict):
                row = q
            else:
                return sanitize_for_json({"ok": False, "error": f"No quote data returned for {ic_sym}"})

            return sanitize_for_json({
                "ok": True,
                "input_symbol": symbol.upper(),
                "icici_stock_code": ic_sym,
                "exchange_code": exchange_code.upper(),
                "ltp": row.get("ltp") or row.get("close"),
                "open": row.get("open"),
                "high": row.get("high"),
                "low": row.get("low"),
                "prev_close": row.get("pcls"),
            })
        except Exception as e:
            return sanitize_for_json({"ok": False, "error": str(e)})

    def get_option_chain(
        self,
        stock_code: str,
        expiry_date: str,
        right: str = "call",
        strikes_around_atm: int = 4,
    ) -> Dict[str, Any]:
        """
        Fetches the NFO option chain directly via Breeze `get_option_chain_quotes` for `stock_code`
        on `expiry_date` (e.g., '2027-01-25' or '25-Jan-2027') and filters to `right` ('call' or 'put').
        """
        if not expiry_date or not expiry_date.strip():
            return sanitize_for_json({
                "ok": False,
                "error": "expiry_date is required (e.g., '2027-01-25' or '25-Jan-2027').",
            })

        ic_sym = self._resolve_ic_sym(stock_code, "NSE")
        exp_fmt = _format_expiry(expiry_date, self.cfg.get("expiry_date_format", "%d-%b-%Y"))
        exp_ymd = _normalize_date_ymd(expiry_date)
        right_norm = "call" if right.lower() in ("ce", "call") else "put"

        # Fetch spot LTP directly via _fetch_cash_ltp (works whether stock_code is 'BEL' or 'BHAELE')
        spot_ltp = self._fetch_cash_ltp(ic_sym, "NSE") or 0.0
        if spot_ltp <= 0 and ic_sym != stock_code.strip().upper():
            spot_ltp = self._fetch_cash_ltp(stock_code.strip().upper(), "NSE") or 0.0

        try:
            df_chain = self._query_raw_option_chain_df(ic_sym, expiry_date, right_norm)
        except Exception as e:
            return sanitize_for_json({
                "ok": False,
                "icici_stock_code": ic_sym,
                "expiry_date_sent": exp_fmt,
                "error": str(e),
            })

        if not df_chain.empty and "right" in df_chain.columns:
            df_chain = df_chain[df_chain["right"].astype(str).str.lower() == right_norm]

        if df_chain.empty:
            return sanitize_for_json({
                "ok": False,
                "icici_stock_code": ic_sym,
                "expiry_date_sent": exp_fmt,
                "error": f"No option chain rows returned for {ic_sym} on {exp_fmt} ({right_norm}).",
            })

        if "stk" in df_chain.columns:
            df_chain["stk"] = pd.to_numeric(df_chain["stk"], errors="coerce")
            df_chain = df_chain.dropna(subset=["stk"])
            df_chain = df_chain[df_chain["stk"] > 0].sort_values("stk").reset_index(drop=True)

            # Drop completely dead rows where ltp, bbp, bop, and oi are all 0
            num_cols = [c for c in ("ltp", "bbp", "bop", "oi") if c in df_chain.columns]
            if num_cols:
                active_mask = df_chain[num_cols].apply(pd.to_numeric, errors="coerce").fillna(0).sum(axis=1) > 0
                if active_mask.any():
                    df_chain = df_chain[active_mask].reset_index(drop=True)

            # Slice tightly around spot_ltp (or middle of active strikes if spot_ltp is 0)
            if len(df_chain) > strikes_around_atm * 2 + 1:
                if spot_ltp > 0:
                    atm_idx = int((df_chain["stk"] - spot_ltp).abs().idxmin())
                else:
                    atm_idx = len(df_chain) // 2
                lo = max(0, atm_idx - strikes_around_atm)
                hi = min(len(df_chain), atm_idx + strikes_around_atm + 1)
                df_chain = df_chain.iloc[lo:hi]

        keep_cols = [c for c in ["stk", "ltp", "bbp", "bop", "oi", "lot_size", "expdt", "right"] if c in df_chain.columns]
        clean_df = df_chain[keep_cols] if keep_cols else df_chain

        return sanitize_for_json({
            "ok": True,
            "icici_stock_code": ic_sym,
            "spot_ltp": spot_ltp,
            "expiry_date": exp_ymd,
            "expiry_date_sent": exp_fmt,
            "right": right_norm,
            "strikes": clean_df,
        })

    def get_positions_and_funds(self) -> Dict[str, Any]:
        """Returns current Breeze F&O/intraday positions, allocated funds, and locally tracked strategy legs."""
        pos_data: Any = []
        funds_data: Any = {}
        try:
            pos_df = self.breeze.portfolio_positions()
            pos_data = pos_df if isinstance(pos_df, pd.DataFrame) else []
        except Exception as e:
            pos_data = {"error": str(e)}

        try:
            funds_data = self.breeze.funds()
        except Exception as e:
            funds_data = {"error": str(e)}

        with self._lock:
            tracked = list(self.state.get("active_legs", []))
            rules = dict(self.state.get("exit_rules", {}))

        return sanitize_for_json({
            "ok": True,
            "mode": self.mode,
            "allow_trading": self.breeze.allow_trading,
            "broker_positions": pos_data,
            "funds": funds_data,
            "tracked_strategy_legs": tracked,
            "armed_exit_rules": rules,
        })

    def place_option_order(
        self,
        stock_code: str,
        expiry_date: str,
        strike_price: float,
        right: str,
        action: str,
        lots: int = 1,
        lot_size: int = 0,
        strategy_tag: str = "default",
        allow_duplicate: bool = False,
    ) -> Dict[str, Any]:
        """
        Places an NFO option order ('buy' or 'sell') for `right` ('call' or 'put').
        Accepts `expiry_date` as 'YYYY-MM-DD' or 'DD-MMM-YYYY' (e.g. '25-Jan-2027' or '2027-01-25').
        Prevents accidental duplicate orders on the same strike/right/action/strategy_tag unless `allow_duplicate=True`.
        """
        ic_sym = self._resolve_ic_sym(stock_code, "NSE")
        exp_ymd = _normalize_date_ymd(expiry_date)
        right_norm = "call" if right.lower() in ("ce", "call") else "put"
        act_norm = action.strip().lower()
        lots_int = max(1, int(lots))

        if not allow_duplicate:
            with self._lock:
                for existing in self.state.get("active_legs", []):
                    if (
                        existing.get("kind") == "options"
                        and existing.get("strategy_tag") == strategy_tag
                        and existing.get("ic_sym") == ic_sym
                        and existing.get("expiry_date") == exp_ymd
                        and float(existing.get("strike_price", 0)) == float(strike_price)
                        and existing.get("right") == right_norm
                        and existing.get("action") == act_norm
                    ):
                        return sanitize_for_json({
                            "ok": False,
                            "error": f"Duplicate leg blocked: {act_norm.upper()} {ic_sym} {exp_ymd} {strike_price} {right_norm} is already open under '{strategy_tag}'.",
                        })

        ltp = self._fetch_option_ltp(ic_sym, exp_ymd, strike_price, right_norm) or 0.0
        resolved_lot_size = int(lot_size)
        if resolved_lot_size <= 0 or ltp <= 0:
            try:
                oc = self._query_raw_option_chain_df(ic_sym, expiry_date)
                if not oc.empty:
                    if "right" in oc.columns:
                        oc = oc[oc["right"].astype(str).str.lower() == right_norm]
                    row = oc[pd.to_numeric(oc["stk"], errors="coerce") == float(strike_price)]
                    if not row.empty:
                        r0 = row.iloc[0]
                        if ltp <= 0:
                            ltp = float(r0.get("ltp") or r0.get("bop") or r0.get("close") or 0.0)
                        if resolved_lot_size <= 0 and "lot_size" in r0 and pd.notna(r0["lot_size"]):
                            resolved_lot_size = int(float(r0["lot_size"]))
            except Exception:
                pass

        if resolved_lot_size <= 0 or ltp <= 0:
            try:
                oc = self._query_raw_option_chain_df(ic_sym, expiry_date, right_norm)
                if not oc.empty:
                    row = oc[pd.to_numeric(oc["stk"], errors="coerce") == float(strike_price)]
                    if not row.empty:
                        r0 = row.iloc[0]
                        if ltp <= 0:
                            ltp = float(r0.get("ltp") or r0.get("bop") or r0.get("close") or 0.0)
                        if resolved_lot_size <= 0 and "lot_size" in r0 and pd.notna(r0["lot_size"]):
                            resolved_lot_size = int(float(r0["lot_size"]))
            except Exception:
                pass
        if ltp <= 0:
            return sanitize_for_json({
                "ok": False,
                "error": f"Could not fetch valid live LTP for {ic_sym} {exp_ymd} {strike_price} {right_norm}",
            })

        total_qty = resolved_lot_size * lots_int
        otype = self.cfg.get("order_type", "limit")
        price_str = "0" if otype == "market" else self._calc_limit_price(act_norm, ltp)
        est_fill = ltp if otype == "market" else float(price_str)

        if self.mode == "PAPER":
            oid = f"PAPER_{int(time.time() * 1000)}"
            fill_price = est_fill
        else:
            today_str = now_ist().strftime("%Y-%m-%d")
            try:
                resp = self.breeze.place_order(
                    stock_code=ic_sym,
                    exchange_code="NFO",
                    product="options",
                    action=act_norm,
                    order_type=otype,
                    stoploss="0",
                    quantity=str(total_qty),
                    price=price_str,
                    validity="day",
                    validity_date=today_str,
                    disclosed_quantity="0",
                    expiry_date=exp_ymd,
                    right=right_norm,
                    strike_price=str(int(strike_price) if float(strike_price).is_integer() else strike_price),
                    user_remark="aibreezebot",
                )
                oid = str(resp.get("oid")) if isinstance(resp, dict) else str(resp)
                fill_price = self._fetch_actual_fill_price(oid, est_fill)
            except (BreezeTradingDisabled, BreezeSessionError, BreezeError) as e:
                self.log(f"[ORDER REJECTED] {act_norm.upper()} {ic_sym} {strike_price} {right_norm}: {e}")
                return sanitize_for_json({"ok": False, "error": str(e)})

        leg = {
            "leg_id": oid,
            "kind": "options",
            "strategy_tag": strategy_tag,
            "ic_sym": ic_sym,
            "exchange_code": "NFO",
            "expiry_date": exp_ymd,
            "strike_price": float(strike_price),
            "right": right_norm,
            "action": act_norm,
            "qty": total_qty,
            "fill_price": round(fill_price, 2),
            "opened_at": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
        }
        with self._lock:
            self.state.setdefault("active_legs", []).append(leg)
            self._save_state()

        r_short = "CE" if right_norm == "call" else "PE"
        msg = f"[{self.mode}] {act_norm.upper()} {total_qty} ({lots_int}L) {ic_sym} {exp_ymd} {strike_price}{r_short} @ Rs {fill_price:.2f} (OID: {oid})"
        self.log(msg)
        self.notify(f"Order Executed ({self.mode})", msg, "high")

        return sanitize_for_json({"ok": True, "order_id": oid, "leg": leg})

    def place_cash_order(
        self,
        symbol: str,
        action: str,
        quantity: int,
        product: str = "cash",
        strategy_tag: str = "default",
    ) -> Dict[str, Any]:
        """Places an NSE equity order ('buy' or 'sell') in 'cash' or 'mtf' product."""
        ic_sym = self._resolve_ic_sym(symbol, "NSE")
        act_norm = action.strip().lower()
        qty_int = max(1, int(quantity))
        ltp = self._fetch_cash_ltp(ic_sym, "NSE") or 0.0
        if ltp <= 0:
            return sanitize_for_json({"ok": False, "error": f"Unable to fetch live LTP for {ic_sym}"})

        otype = self.cfg.get("order_type", "limit")
        price_str = "0" if otype == "market" else self._calc_limit_price(act_norm, ltp)
        est_fill = ltp if otype == "market" else float(price_str)

        if self.mode == "PAPER":
            oid = f"PAPER_{int(time.time() * 1000)}"
            fill_price = est_fill
        else:
            today_str = now_ist().strftime("%Y-%m-%d")
            try:
                resp = self.breeze.place_order(
                    stock_code=ic_sym,
                    exchange_code="NSE",
                    product=product.lower(),
                    action=act_norm,
                    order_type=otype,
                    stoploss="0",
                    quantity=str(qty_int),
                    price=price_str,
                    validity="day",
                    validity_date=today_str,
                    disclosed_quantity="0",
                    expiry_date="",
                    right="",
                    strike_price="",
                    user_remark="aibreezebot",
                )
                oid = str(resp.get("oid")) if isinstance(resp, dict) else str(resp)
                fill_price = self._fetch_actual_fill_price(oid, est_fill)
            except (BreezeTradingDisabled, BreezeSessionError, BreezeError) as e:
                self.log(f"[CASH ORDER REJECTED] {act_norm.upper()} {ic_sym} x {qty_int}: {e}")
                return sanitize_for_json({"ok": False, "error": str(e)})

        leg = {
            "leg_id": oid,
            "kind": "cash",
            "strategy_tag": strategy_tag,
            "ic_sym": ic_sym,
            "exchange_code": "NSE",
            "product": product.lower(),
            "action": act_norm,
            "qty": qty_int,
            "fill_price": round(fill_price, 2),
            "opened_at": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
        }
        with self._lock:
            self.state.setdefault("active_legs", []).append(leg)
            self._save_state()

        msg = f"[{self.mode}] {act_norm.upper()} {qty_int} {ic_sym} ({product.upper()}) @ Rs {fill_price:.2f} (OID: {oid})"
        self.log(msg)
        self.notify(f"Cash Order Executed ({self.mode})", msg, "high")
        return sanitize_for_json({"ok": True, "order_id": oid, "leg": leg})

    def arm_strategy_exit_rules(
        self,
        strategy_tag: str = "default",
        underlying_symbol: str = "",
        target_spot_above: Optional[float] = None,
        target_spot_below: Optional[float] = None,
        stop_loss_premium_pct: Optional[float] = None,
        target_profit_inr: Optional[float] = None,
        stop_loss_inr: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Arms automated Stop-Loss and Target exit triggers monitored every 5 seconds in the background.
        - `stop_loss_premium_pct`: e.g., 30.0 exits all legs if combined MTM loses 30% of net premium paid/received.
        - `target_spot_above`: e.g., 4395.0 exits all legs when `underlying_symbol` spot crosses >= 4395.0.
        - `target_spot_below`: exits when underlying spot drops <= level.
        """
        with self._lock:
            legs = [l for l in self.state.get("active_legs", []) if l.get("strategy_tag") == strategy_tag]
            if not legs:
                return sanitize_for_json({
                    "ok": False,
                    "error": f"No active legs found under strategy_tag='{strategy_tag}' to attach exit rules.",
                })

            net_premium_inr = 0.0
            for l in legs:
                val = float(l["fill_price"]) * int(l["qty"])
                net_premium_inr += val if l["action"] == "buy" else -val

            computed_sl_inr = stop_loss_inr
            if stop_loss_premium_pct is not None and stop_loss_premium_pct > 0 and net_premium_inr != 0:
                computed_sl_inr = round(abs(net_premium_inr) * (float(stop_loss_premium_pct) / 100.0), 2)

            rule = {
                "strategy_tag": strategy_tag,
                "underlying_symbol": underlying_symbol.strip().upper(),
                "target_spot_above": float(target_spot_above) if target_spot_above is not None else None,
                "target_spot_below": float(target_spot_below) if target_spot_below is not None else None,
                "stop_loss_premium_pct": float(stop_loss_premium_pct) if stop_loss_premium_pct is not None else None,
                "net_premium_inr": round(net_premium_inr, 2),
                "max_loss_trigger_inr": computed_sl_inr,
                "target_profit_inr": float(target_profit_inr) if target_profit_inr is not None else None,
                "armed_at": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self.state.setdefault("exit_rules", {})[strategy_tag] = rule
            self._save_state()

        summary = (
            f"Armed Exit Rules [{strategy_tag}]: Net Premium=Rs {net_premium_inr:,.2f} | "
            f"SL Loss Limit={f'Rs {computed_sl_inr:,.2f} ({stop_loss_premium_pct}%)' if computed_sl_inr else 'None'} | "
            f"Spot Target Above={target_spot_above or 'None'} ({underlying_symbol or 'N/A'})"
        )
        self.log(summary)
        return sanitize_for_json({"ok": True, "rule": rule})

    def square_off_all_strategy_legs(
        self,
        strategy_tag: str = "",
        reason: str = "MANUAL_EXIT",
    ) -> Dict[str, Any]:
        """Squares off all tracked open legs (optionally filtered by `strategy_tag`, or all legs if blank)."""
        with self._lock:
            to_close = [
                l for l in self.state.get("active_legs", [])
                if (not strategy_tag or l.get("strategy_tag") == strategy_tag)
            ]

        if not to_close:
            return sanitize_for_json({"ok": True, "message": "No active strategy legs open to square off.", "closed": []})

        closed_results: List[Dict[str, Any]] = []
        total_realized_pnl = 0.0

        # Close short legs first to free margin before closing long legs
        to_close.sort(key=lambda x: 0 if x["action"] == "sell" else 1)

        for leg in to_close:
            exit_action = "sell" if leg["action"] == "buy" else "buy"
            qty = int(leg["qty"])
            ic_sym = leg["ic_sym"]

            if leg["kind"] == "options":
                curr_ltp = self._fetch_option_ltp(ic_sym, leg["expiry_date"], leg["strike_price"], leg["right"]) or float(leg["fill_price"])
            else:
                curr_ltp = self._fetch_cash_ltp(ic_sym, leg.get("exchange_code", "NSE")) or float(leg["fill_price"])

            otype = self.cfg.get("order_type", "limit")
            price_str = "0" if otype == "market" else self._calc_limit_price(exit_action, curr_ltp)
            est_exit = curr_ltp if otype == "market" else float(price_str)

            if self.mode == "PAPER":
                oid = f"PAPER_EXIT_{int(time.time() * 1000)}"
                exit_fill = est_exit
            else:
                today_str = now_ist().strftime("%Y-%m-%d")
                try:
                    resp = self.breeze.place_order(
                        stock_code=ic_sym,
                        exchange_code=leg["exchange_code"],
                        product="options" if leg["kind"] == "options" else leg.get("product", "cash"),
                        action=exit_action,
                        order_type=otype,
                        stoploss="0",
                        quantity=str(qty),
                        price=price_str,
                        validity="day",
                        validity_date=today_str,
                        disclosed_quantity="0",
                        expiry_date=leg.get("expiry_date", ""),
                        right=leg.get("right", ""),
                        strike_price=(
                            str(int(leg["strike_price"]) if float(leg["strike_price"]).is_integer() else leg["strike_price"])
                            if leg["kind"] == "options"
                            else ""
                        ),
                        user_remark="aibreezeexit",
                    )
                    oid = str(resp.get("oid")) if isinstance(resp, dict) else str(resp)
                    exit_fill = self._fetch_actual_fill_price(oid, est_exit)
                except Exception as e:
                    self.log(f"[EXIT ERROR] Failed closing {ic_sym} ({leg['leg_id']}): {e}")
                    closed_results.append({"leg_id": leg["leg_id"], "ok": False, "error": str(e)})
                    continue

            leg_pnl = (
                (exit_fill - float(leg["fill_price"])) * qty
                if leg["action"] == "buy"
                else (float(leg["fill_price"]) - exit_fill) * qty
            )
            total_realized_pnl += leg_pnl

            closed_rec = {
                **leg,
                "exit_action": exit_action,
                "exit_price": round(exit_fill, 2),
                "exit_order_id": oid,
                "pnl_inr": round(leg_pnl, 2),
                "reason": reason,
                "closed_at": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            }
            closed_results.append({"ok": True, **closed_rec})

            with self._lock:
                self.state["active_legs"] = [x for x in self.state.get("active_legs", []) if x["leg_id"] != leg["leg_id"]]
                self.state.setdefault("closed_history", []).append(closed_rec)

        with self._lock:
            if not strategy_tag:
                self.state.setdefault("exit_rules", {}).clear()
            else:
                self.state.setdefault("exit_rules", {}).pop(strategy_tag, None)
            self._save_state()

        summary = f"[{self.mode}] Squared off {len(closed_results)} leg(s) | Reason: {reason} | Realized P&L: Rs {total_realized_pnl:+,.2f}"
        self.log(summary)
        self.notify(f"Strategy Exit ({reason})", summary, "urgent" if "SL" in reason else "high")

        return sanitize_for_json({
            "ok": True,
            "reason": reason,
            "total_realized_pnl_inr": round(total_realized_pnl, 2),
            "closed_legs": closed_results,
        })

    # -----------------------------------------------------------------------
    # Background Risk Watcher (SL, Target, EOD Square-Off)
    # -----------------------------------------------------------------------
    def start_risk_watcher(self) -> None:
        if self._watcher_thread and self._watcher_thread.is_alive():
            return
        self._stop_event.clear()
        self._watcher_thread = threading.Thread(target=self._watch_loop, daemon=True)
        self._watcher_thread.start()

    def stop_risk_watcher(self) -> None:
        self._stop_event.set()
        if self._watcher_thread:
            self._watcher_thread.join(timeout=2)

    def _watch_loop(self) -> None:
        while not self._stop_event.is_set():
            time.sleep(5)
            if self._stop_event.is_set():
                break

            with self._lock:
                active_legs = list(self.state.get("active_legs", []))
                exit_rules = dict(self.state.get("exit_rules", {}))

            if not active_legs:
                continue

            now = now_ist()
            eod_str = self.cfg.get("eod_squareoff_time", "").strip()
            if eod_str and now.weekday() < 5:
                try:
                    eod_t = datetime.strptime(eod_str, "%H:%M").time()
                    if now.time() >= eod_t:
                        self.square_off_all_strategy_legs(reason=f"EOD_SQUAREOFF_{eod_str}")
                        continue
                except ValueError:
                    pass

            for tag, rule in exit_rules.items():
                tag_legs = [l for l in active_legs if l.get("strategy_tag") == tag]
                if not tag_legs:
                    continue

                u_sym = rule.get("underlying_symbol", "")
                tgt_above = rule.get("target_spot_above")
                tgt_below = rule.get("target_spot_below")
                if u_sym and (tgt_above is not None or tgt_below is not None):
                    ic_u = self._resolve_ic_sym(u_sym, "NSE")
                    u_ltp = self._fetch_cash_ltp(ic_u, "NSE")
                    if u_ltp is not None:
                        if tgt_above is not None and u_ltp >= float(tgt_above):
                            self.square_off_all_strategy_legs(
                                strategy_tag=tag,
                                reason=f"TARGET_HIT ({u_sym} {u_ltp:.2f} >= {tgt_above})",
                            )
                            continue
                        if tgt_below is not None and u_ltp <= float(tgt_below):
                            self.square_off_all_strategy_legs(
                                strategy_tag=tag,
                                reason=f"TARGET_HIT ({u_sym} {u_ltp:.2f} <= {tgt_below})",
                            )
                            continue

                mtm_pnl = 0.0
                quotes_ok = True
                for l in tag_legs:
                    if l["kind"] == "options":
                        ltp = self._fetch_option_ltp(l["ic_sym"], l["expiry_date"], l["strike_price"], l["right"])
                    else:
                        ltp = self._fetch_cash_ltp(l["ic_sym"], l.get("exchange_code", "NSE"))
                    if ltp is None:
                        quotes_ok = False
                        break
                    diff = (ltp - float(l["fill_price"])) if l["action"] == "buy" else (float(l["fill_price"]) - ltp)
                    mtm_pnl += diff * int(l["qty"])

                if not quotes_ok:
                    continue

                sl_limit = rule.get("max_loss_trigger_inr")
                hard_cap = float(self.cfg.get("max_loss_inr", 0) or 0)
                effective_sl = sl_limit if sl_limit is not None else (hard_cap if hard_cap > 0 else None)
                if effective_sl is not None and hard_cap > 0:
                    effective_sl = min(float(effective_sl), hard_cap)

                if effective_sl is not None and mtm_pnl <= -abs(float(effective_sl)):
                    self.square_off_all_strategy_legs(
                        strategy_tag=tag,
                        reason=f"STOP_LOSS_HIT (MTM Rs {mtm_pnl:,.2f} <= -Rs {abs(float(effective_sl)):,.2f})",
                    )
                    continue

                prof_tgt = rule.get("target_profit_inr")
                if prof_tgt is not None and mtm_pnl >= abs(float(prof_tgt)):
                    self.square_off_all_strategy_legs(
                        strategy_tag=tag,
                        reason=f"PROFIT_TARGET_HIT (MTM Rs {mtm_pnl:,.2f} >= Rs {abs(float(prof_tgt)):,.2f})",
                    )