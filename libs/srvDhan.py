"""srvDhan - one library for every DhanHQ v2 API function (dhanhq SDK 2.x).

    from srvDhan import SrvDhan
    d = SrvDhan("dhan-rax")                       # profile key from broker.config
    d.fund_limits()                               # dict
    d.positions()                                 # DataFrame, short column names + cont
    d.security_id("NIFTY|2026-11-25|24000|Put")   # -> ('NSE_FNO', '45123')  from Dhan scrip master
    d.chain("NIFTY", "2026-11-25")                # option chain, one row per strike (ce_* / pe_*)
    d.history("RELIANCE", "2026-10-01", "2026-10-30")
    d.contract_quote("NIFTY|2026-11-25|24000|Put")
    d.functions()                                 # list of all calls + parameters

Session: Dhan access token (valid until the expiry inside the token).
    login.bat dhan-rax            paste a new token from web.dhan.co (Enter = keep current one)
    login.bat dhan-rax renew      renew the current token before it expires
    login.bat dhan-rax <token>    register a token directly
Without a login the token from .env (DHAN_RAX_ACCESS_TOKEN) is used.

Every call goes through SrvDhan.call(name, **params): trade calls blocked when allow_trading is
false, dates -> YYYY-MM-DD, numbers coerced, Dhan columns -> short names, 'failure' -> DhanError.
"""
import base64
import inspect
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

import broker_cfg
from broker_api import BrokerClient, parse_date, ymd

BROKER = "dhan"
TOKEN_PAGE = "https://web.dhan.co/index/profile"           # Profile > DhanHQ Trading APIs
SCRIP_URL = "https://images.dhan.co/api-data/api-scrip-master.csv"
CACHE_DIR = Path(__file__).resolve().parent / ".cache"
INDEX_IDS = {"NIFTY": "13", "BANKNIFTY": "25", "FINNIFTY": "27", "MIDCPNIFTY": "442", "SENSEX": "51"}


class DhanError(Exception):
    pass


class DhanSessionError(DhanError):
    pass


class DhanTradingDisabled(DhanError):
    pass


# --------------------------------------------------------------------------- column map
COLMAP = {
    "dhanClientId": "cid", "orderId": "oid", "exchangeOrderId": "eoid", "correlationId": "corr_id",
    "orderStatus": "status", "transactionType": "side", "exchangeSegment": "seg", "productType": "prd",
    "orderType": "otype", "validity": "vadt", "tradingSymbol": "sym", "customSymbol": "csym",
    "securityId": "sec_id", "quantity": "qty", "disclosedQuantity": "disc_qty", "price": "price",
    "triggerPrice": "trigger", "afterMarketOrder": "amo", "boProfitValue": "target",
    "boStopLossValue": "sl", "legName": "leg", "createTime": "created_at", "updateTime": "updated_at",
    "exchangeTime": "exch_time", "drvExpiryDate": "expiry", "drvOptionType": "opt_type",
    "drvStrikePrice": "strike", "omsErrorCode": "err_code", "omsErrorDescription": "err_msg",
    "algoId": "algo_id", "remainingQuantity": "rem_qty", "averageTradedPrice": "avg",
    "filledQty": "fill_qty", "unrealizedProfit": "unrelpl", "realizedProfit": "realpl",
    "positionType": "postype", "crossCurrency": "cross_ccy",
    # positions
    "buyAvg": "buy_avg", "sellAvg": "sell_avg", "buyQty": "buy_qty", "sellQty": "sell_qty",
    "netQty": "net_qty", "costPrice": "cost", "multiplier": "mult",
    # trades
    "tradedQuantity": "trd_qty", "tradedPrice": "trd_prc", "tradeQuantity": "trd_qty",
    "exchangeTradeId": "exg_trd_id", "brokerageCharges": "brk",
    # holdings
    "exchange": "exg", "totalQty": "tot_qty", "dpQty": "dp_qty", "t1Qty": "t1_qty",
    "availableQty": "avl_qty", "collateralQty": "coll_qty", "avgCostPrice": "avg", "lastTradedPrice": "ltp",
    # funds / quotes
    "availabelBalance": "avl_bal", "availableBalance": "avl_bal", "sodLimit": "sod_limit",
    "utilizedAmount": "used", "withdrawableBalance": "withdrawable", "last_price": "ltp",
    "net_change": "chg", "volume": "volume", "oi": "oi", "average_price": "avg",
    "lower_circuit_limit": "lc", "upper_circuit_limit": "uc", "buy_quantity": "totbq", "sell_quantity": "totsq",
}
NUMERIC_COLS = ["qty", "price", "trigger", "avg", "fill_qty", "rem_qty", "strike", "buy_avg", "sell_avg",
                "buy_qty", "sell_qty", "net_qty", "cost", "unrelpl", "realpl", "trd_qty", "trd_prc", "ltp",
                "tot_qty", "avl_qty", "open", "high", "low", "close", "volume", "oi"]


def short_cols(columns):
    return [COLMAP.get(c, c) for c in columns]


# --------------------------------------------------------------------------- function registry
FUNCTIONS = {
    # funds / portfolio
    "fund_limits":        ("get_fund_limits", "read", "Available balance, utilised margin, withdrawable"),
    "holdings":           ("get_holdings", "read", "Demat holdings"),
    "positions":          ("get_positions", "read", "Open positions (adds cont for F&O)"),
    "ledger":             ("ledger_report", "read", "Ledger between from_date and to_date"),
    "edis_inquiry":       ("edis_inquiry", "read", "eDIS status for an isin"),
    # orders
    "order_list":         ("get_order_list", "read", "Today's order book"),
    "order_by_id":        ("get_order_by_id", "read", "One order by order_id"),
    "order_by_correlation": ("get_order_by_correlationID", "read", "One order by correlation_id"),
    "trade_book":         ("get_trade_book", "read", "Today's trades (optional order_id)"),
    "trade_history":      ("get_trade_history", "read", "Trades between from_date and to_date (page_number)"),
    "super_orders":       ("get_super_order_list", "read", "Super order book"),
    "forever_orders":     ("get_forever", "read", "Forever (GTT) orders"),
    "conditional_orders": ("get_conditional_orders", "read", "Conditional (alert) orders"),
    "margin_calculator":  ("margin_calculator", "read", "Margin for one order"),
    "margin_calculator_multi": ("margin_calculator_multi", "read", "Margin for a list of scrips"),
    "kill_switch_status": ("status_kill_switch", "read", "Kill switch status"),
    "pnl_exit_status":    ("get_pnl_exit", "read", "P&L based exit settings"),
    # market data
    "ltp":                ("ticker_data", "read", 'LTP; securities={"NSE_EQ":[1333]}'),
    "ohlc":               ("ohlc_data", "read", 'OHLC; securities={"NSE_EQ":[1333]}'),
    "quote":              ("quote_data", "read", 'Full quote + depth; securities={"NSE_FNO":[49081]}'),
    "expiry_list":        ("expiry_list", "read", "Expiries; under_security_id=13, under_exchange_segment=IDX_I"),
    "option_chain":       ("option_chain", "read", "Option chain (1 call / 3 s); one row per strike"),
    "historical_daily":   ("historical_daily_data", "read", "Daily candles (instrument_type EQUITY|INDEX|FUTIDX|...)"),
    "intraday":           ("intraday_minute_data", "read", "Minute candles (interval 1|5|15|25|60)"),
    "expired_options":    ("expired_options_data", "read", "Expired options rolling data"),
    # trading
    "place_order":        ("place_order", "trade", "Place an order"),
    "place_slice_order":  ("place_slice_order", "trade", "Place an order sliced above freeze qty"),
    "modify_order":       ("modify_order", "trade", "Modify an open order"),
    "cancel_order":       ("cancel_order", "trade", "Cancel an open order"),
    "place_super_order":  ("place_super_order", "trade", "Entry + target + stop loss"),
    "modify_super_order": ("modify_super_order", "trade", "Modify a super order leg"),
    "cancel_super_order": ("cancel_super_order", "trade", "Cancel a super order leg"),
    "place_forever":      ("place_forever", "trade", "Place forever (GTT) order"),
    "modify_forever":     ("modify_forever", "trade", "Modify forever order"),
    "cancel_forever":     ("cancel_forever", "trade", "Cancel forever order"),
    "place_conditional_order": ("place_conditional_order", "trade", "Place conditional order"),
    "modify_conditional_order": ("modify_conditional_order", "trade", "Modify conditional order"),
    "cancel_conditional_order": ("cancel_conditional_order", "trade", "Cancel conditional order"),
    "convert_position":   ("convert_position", "trade", "Convert intraday <-> carry"),
    "exit_all_positions": ("exit_all_positions", "trade", "Exit ALL positions and cancel orders"),
    "kill_switch":        ("kill_switch", "trade", "Kill switch action=ACTIVATE|DEACTIVATE"),
    "set_pnl_exit":       ("set_pnl_exit", "trade", "Set P&L based exit"),
    "stop_pnl_exit":      ("stop_pnl_exit", "trade", "Stop P&L based exit"),
}
TABLE_FUNCS = {"holdings", "positions", "ledger", "order_list", "trade_book", "trade_history",
               "super_orders", "forever_orders", "conditional_orders"}

DATE_PARAMS = {"from_date", "to_date", "expiry"}
INT_PARAMS = {"under_security_id", "expiry_code", "interval", "page_number", "quantity", "disclosed_quantity",
              "convert_qty", "quantity1"}
FLOAT_PARAMS = {"price", "trigger_price", "price1", "trigger_Price", "trigger_Price1", "targetPrice",
                "stopLossPrice", "trailingJump", "profit_value", "loss_value"}
BOOL_PARAMS = {"oi", "after_market_order", "include_position", "include_order", "should_slice",
               "enable_kill_switch"}


def _coerce(name, value):
    if value is None or value == "":
        return value
    if name in DATE_PARAMS:
        return ymd(value)
    if name in INT_PARAMS:
        return int(float(value))
    if name in FLOAT_PARAMS:
        return float(value)
    if name in BOOL_PARAMS and isinstance(value, str):
        return value.lower() in ("1", "true", "yes")
    if name == "securities" and isinstance(value, dict):  # {"NSE_EQ": ["1333"]} -> ints
        return {k: [int(x) for x in (v if isinstance(v, list) else [v])] for k, v in value.items()}
    return value


# --------------------------------------------------------------------------- token helpers
def token_expiry(token):
    """Expiry (datetime) read from the Dhan JWT access token, or None."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        exp = json.loads(base64.urlsafe_b64decode(payload)).get("exp")
        return datetime.fromtimestamp(int(exp)) if exp else None
    except Exception:
        return None


def current_token(profile):
    """(token, source) - today's login state first, then .env access_token."""
    s = broker_cfg.get_session(profile, today_only=False)
    if s and broker_cfg.session_valid(s):
        return s["token"], "login"
    cfg = broker_cfg.get_profile(profile, BROKER)
    tok = cfg.get("access_token", "")
    if tok:
        exp = token_expiry(tok)
        if exp is None or exp > datetime.now():
            return tok, ".env"
    return None, None


def save_token(profile, token, client_name=""):
    exp = token_expiry(token) or (datetime.now() + timedelta(hours=24))
    return broker_cfg.save_session(profile, token, expires=exp.isoformat(timespec="seconds"),
                                   client_code=broker_cfg.get_profile(profile, BROKER).get("client_id", ""),
                                   client_name=client_name)


_SESSIONS = {}


def _sdk():
    from dhanhq import dhanhq
    try:
        from dhanhq import DhanContext
    except ImportError:  # dhanhq < 2.1
        DhanContext = None
    return dhanhq, DhanContext


def connect(profile, token):
    cfg = broker_cfg.get_profile(profile, BROKER)
    if not cfg.get("client_id"):
        raise DhanSessionError(f"client_id empty for '{cfg['profile']}' (see broker.config / .env)")
    dhanhq, DhanContext = _sdk()
    if DhanContext:
        return dhanhq(DhanContext(str(cfg["client_id"]), token))
    return dhanhq(str(cfg["client_id"]), token)


def get_session(profile, refresh=False):
    profile = broker_cfg.resolve_name(profile)
    tok, _ = current_token(profile)
    if not tok:
        raise DhanSessionError(f"No valid Dhan access token for '{profile}' (expired or missing). "
                               f"Get a new one at {TOKEN_PAGE} and run:  login.bat {profile}")
    cached = _SESSIONS.get(profile)
    if refresh or not cached or cached[0] != tok:
        _SESSIONS[profile] = (tok, connect(profile, tok))
    return _SESSIONS[profile][1]


def sdk_params(name):
    try:
        fn = getattr(_sdk()[0], FUNCTIONS[name][0])
        return [p for p in inspect.signature(fn).parameters if p != "self"]
    except Exception:
        return []


def functions(with_params=True):
    rows = []
    for name, (sdk, kind, desc) in FUNCTIONS.items():
        row = {"name": name, "sdk": sdk, "kind": kind, "desc": desc}
        if with_params:
            row["params"] = sdk_params(name)
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- scrip master
_SCRIP = {}


def scrip_master():
    """Dhan scrip master (NSE rows), downloaded once a day to libs/.cache."""
    day = datetime.now().strftime("%Y%m%d")
    if day in _SCRIP:
        return _SCRIP[day]
    CACHE_DIR.mkdir(exist_ok=True)
    path = CACHE_DIR / f"dhan_scrip_{day}.csv"
    if not path.exists():
        import requests
        r = requests.get(SCRIP_URL, timeout=180)
        r.raise_for_status()
        path.write_bytes(r.content)
        for old in CACHE_DIR.glob("dhan_scrip_*.csv"):
            if old != path:
                try:
                    old.unlink()
                except OSError:
                    pass
    df = pd.read_csv(path, low_memory=False, dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df = df[df["SEM_EXM_EXCH_ID"].isin(["NSE", "BSE"])].copy()
    df["under"] = df["SEM_TRADING_SYMBOL"].str.split("-").str[0].str.upper()
    df["exp"] = df["SEM_EXPIRY_DATE"].str[:10]
    df["stk"] = pd.to_numeric(df["SEM_STRIKE_PRICE"], errors="coerce").round(2)
    _SCRIP.clear()
    _SCRIP[day] = df
    return df


# --------------------------------------------------------------------------- result shaping
def to_frame(rows):
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df.columns = short_cols(df.columns)
    df = df.loc[:, ~df.columns.duplicated()]
    for c in NUMERIC_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if {"sym", "expiry", "strike", "opt_type"}.issubset(df.columns):
        exp = pd.to_datetime(df["expiry"], errors="coerce")
        fo = exp.notna() & (exp.dt.year > 2000)
        right = df["opt_type"].astype(str).str.upper().map({"CALL": "Call", "PUT": "Put", "CE": "Call", "PE": "Put"})
        right = right.fillna("Fut")
        stk = df["strike"].fillna(0).astype(float).map(lambda x: f"{x:g}")
        cont = (df["sym"].astype(str).str.split("-").str[0] + "|" + exp.dt.strftime("%Y-%m-%d") + "|"
                + stk + "|" + right)
        df["cont"] = cont.where(fo, "")
    return df


def flatten_feed(data):
    """marketfeed data {'NSE_EQ': {'1333': {...}}} -> one row per security."""
    inner = data.get("data", data) if isinstance(data, dict) else data
    rows = []
    for seg, secs in (inner or {}).items():
        if not isinstance(secs, dict):
            continue
        for sid, q in secs.items():
            row = {"seg": seg, "sec_id": str(sid)}
            q = dict(q or {})
            depth = q.pop("depth", None)
            ohlc = q.pop("ohlc", None)
            row.update(q)
            if isinstance(ohlc, dict):
                row.update(ohlc)
            if isinstance(depth, dict):
                b, s = (depth.get("buy") or [{}])[0], (depth.get("sell") or [{}])[0]
                row.update(bbp=b.get("price"), bbq=b.get("quantity"), bop=s.get("price"), boq=s.get("quantity"))
            rows.append(row)
    return to_frame(rows)


def flatten_chain(data):
    """option_chain data {'last_price': x, 'oc': {'24000.000000': {'ce': {...}, 'pe': {...}}}} -> rows."""
    oc = (data or {}).get("oc", {}) if isinstance(data, dict) else {}
    spot = (data or {}).get("last_price")
    rows = []
    for stk, legs in oc.items():
        row = {"stk": float(stk), "spot": spot}
        for side in ("ce", "pe"):
            leg = dict((legs or {}).get(side) or {})
            greeks = leg.pop("greeks", {}) or {}
            for k, v in {**leg, **greeks}.items():
                row[f"{side}_{k}"] = v
        rows.append(row)
    df = pd.DataFrame(rows)
    return df.sort_values("stk").reset_index(drop=True) if not df.empty else df


def candles(data):
    """{'open': [...], 'high': [...], 'timestamp': [...]} -> DataFrame with dt."""
    df = pd.DataFrame(data or {})
    if df.empty:
        return df
    if "timestamp" in df.columns:
        df.insert(0, "dt", pd.to_datetime(df["timestamp"], unit="s", utc=True)
                  .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None))
        df = df.drop(columns=["timestamp"])
    return df


# --------------------------------------------------------------------------- main class
class SrvDhan:
    def __init__(self, profile="dhan-rax"):
        self.cfg = broker_cfg.get_profile(profile, BROKER)
        self.profile = self.cfg["profile"]
        self.allow_trading = bool(self.cfg.get("allow_trading", False))

    def __repr__(self):
        return f"SrvDhan('{self.profile}', trading={'on' if self.allow_trading else 'off'})"

    @property
    def dhan(self):
        """The raw dhanhq object."""
        return get_session(self.profile)

    def call(self, name, raw=False, **params):
        if name not in FUNCTIONS:
            raise DhanError(f"Unknown function '{name}'. See functions().")
        sdk, kind, _ = FUNCTIONS[name]
        if kind == "trade" and not self.allow_trading:
            raise DhanTradingDisabled(
                f"'{name}' blocked: allow_trading is false for '{self.profile}' in broker.config")
        params = {k: _coerce(k, v) for k, v in params.items()}
        res = getattr(self.dhan, sdk)(**params)
        if raw or not isinstance(res, dict):
            return res
        if res.get("status") == "failure":
            remarks = res.get("remarks")
            msg = remarks.get("error_message") if isinstance(remarks, dict) else remarks
            if isinstance(remarks, dict) and str(remarks.get("error_code", "")).startswith(("DH-901", "DH-902")):
                raise DhanSessionError(f"{name}: {msg} - run  login.bat {self.profile}")
            low = str(msg).lower()
            code = str(remarks.get("error_code", "")) if isinstance(remarks, dict) else ""
            if code == "DH-1111" or any(t in low for t in ("no data", "not found", "no holdings", "no records")):
                return pd.DataFrame()
            raise DhanError(f"{name}: {msg or remarks or res}")
        data = res.get("data")
        if name == "option_chain":
            return flatten_chain(data.get("data", data) if isinstance(data, dict) and "oc" not in data else data)
        if name in ("ltp", "ohlc", "quote"):
            return flatten_feed(data)
        if name in ("historical_daily", "intraday", "expired_options"):
            return candles(data)
        if isinstance(data, list) or name in TABLE_FUNCS:
            return to_frame(data if isinstance(data, list) else [])
        if isinstance(data, dict):
            return {COLMAP.get(k, k): v for k, v in data.items()}
        return data

    def functions(self):
        return functions()

    # ---------------- rcstock helpers ----------------
    def security_id(self, item, exchange="NSE"):
        """'RELIANCE' (equity) | 'NIFTY' (index) | 'NIFTY|2026-11-25|24000|Put' | '...|Fut'
        -> (exchange_segment, security_id, lot)."""
        m = scrip_master()
        m = m[m["SEM_EXM_EXCH_ID"] == exchange]
        if "|" in str(item):
            sym, exp, stk, right = (item.split("|") + ["", "", "", ""])[:4]
            exp = ymd(exp)
            r = right.lower()
            if r in ("fut", "futures", "others", ""):
                rows = m[(m["under"] == sym.upper()) & (m["exp"] == exp)
                         & m["SEM_INSTRUMENT_NAME"].isin(["FUTIDX", "FUTSTK"])]
            else:
                ot = "CE" if r in ("call", "ce") else "PE"
                rows = m[(m["under"] == sym.upper()) & (m["exp"] == exp) & (m["stk"] == round(float(stk), 2))
                         & (m["SEM_OPTION_TYPE"].str.upper() == ot)
                         & m["SEM_INSTRUMENT_NAME"].isin(["OPTIDX", "OPTSTK"])]
            seg = f"{exchange}_FNO"
        else:
            sym = str(item).upper()
            rows = m[(m["SEM_TRADING_SYMBOL"].str.upper() == sym) & (m["SEM_INSTRUMENT_NAME"] == "INDEX")]
            seg = "IDX_I"
            if rows.empty:
                rows = m[(m["SEM_TRADING_SYMBOL"].str.upper() == sym) & (m["SEM_INSTRUMENT_NAME"] == "EQUITY")]
                seg = f"{exchange}_EQ"
        if rows.empty:
            if seg == "IDX_I" and sym in INDEX_IDS:
                return "IDX_I", INDEX_IDS[sym], 1
            raise DhanError(f"'{item}' not found in Dhan scrip master")
        r0 = rows.iloc[0]
        lot = pd.to_numeric(r0.get("SEM_LOT_UNITS"), errors="coerce")
        return seg, str(r0["SEM_SMST_SECURITY_ID"]), int(lot) if pd.notna(lot) else 1

    def expiries(self, symbol="NIFTY"):
        seg, sid, _ = self.security_id(symbol)
        res = self.call("expiry_list", under_security_id=sid, under_exchange_segment=seg)
        return res.get("data", res) if isinstance(res, dict) else res

    def chain(self, symbol="NIFTY", expiry=None, raw=False):
        """Option chain by name; expiry defaults to the nearest one."""
        seg, sid, _ = self.security_id(symbol)
        expiry = ymd(expiry) if expiry else self.expiries(symbol)[0]
        return self.call("option_chain", raw=raw, under_security_id=sid, under_exchange_segment=seg,
                         expiry=expiry)

    def contract_quote(self, cont, raw=False):
        seg, sid, _ = self.security_id(cont)
        return self.call("quote", raw=raw, securities={seg: [int(sid)]})

    def equity_quote(self, sym, raw=False):
        return self.contract_quote(sym, raw=raw)

    def history(self, symbol, from_date, to_date, interval="day", raw=False):
        """Candles by name: 'RELIANCE', 'NIFTY' or a contract string. interval: day | 1 | 5 | 15 | 25 | 60."""
        seg, sid, _ = self.security_id(symbol)
        if seg == "IDX_I":
            inst = "INDEX"
        elif seg.endswith("_EQ"):
            inst = "EQUITY"
        else:
            right = symbol.split("|")[3].lower() if symbol.count("|") >= 3 else "fut"
            idx = symbol.split("|")[0].upper() in INDEX_IDS
            inst = ("FUT" if right.startswith("fut") else "OPT") + ("IDX" if idx else "STK")
        if str(interval) in ("day", "1day", "D"):
            return self.call("historical_daily", raw=raw, security_id=sid, exchange_segment=seg,
                             instrument_type=inst, from_date=from_date, to_date=to_date)
        return self.call("intraday", raw=raw, security_id=sid, exchange_segment=seg, instrument_type=inst,
                         from_date=from_date, to_date=to_date, interval=interval)

    def all_trades(self, from_date, to_date, max_pages=200):
        """trade_history across all pages."""
        frames = []
        for page in range(max_pages):
            df = self.call("trade_history", from_date=from_date, to_date=to_date, page_number=page)
            if df is None or len(df) == 0:
                break
            frames.append(df)
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def place_contract_order(self, cont, action, quantity, price=None, product=None, order_type="LIMIT",
                             tag="auto"):
        """Limit order on 'NIFTY|2026-11-25|24000|Put' or 'RELIANCE'. price defaults to best offer/bid.
        product: MARGIN (F&O carry), INTRADAY, CNC (equity delivery)."""
        seg, sid, _ = self.security_id(cont)
        side = action.upper()
        if price is None and order_type.upper() == "LIMIT":
            q = self.contract_quote(cont)
            row = q.iloc[0]
            price = row.get("bop") if side == "BUY" else row.get("bbp")
            if not price:
                price = row.get("ltp")
        product = product or ("CNC" if seg.endswith("_EQ") else "MARGIN")
        return self.call("place_order", security_id=sid, exchange_segment=seg, transaction_type=side,
                         quantity=int(quantity), order_type=order_type.upper(), product_type=product,
                         price=float(price or 0), tag=tag)


def _make_method(fname):
    def method(self, raw=False, **params):
        return self.call(fname, raw=raw, **params)
    method.__name__ = fname
    method.__doc__ = f"{FUNCTIONS[fname][2]}  [dhanhq: {FUNCTIONS[fname][0]}, {FUNCTIONS[fname][1]}]"
    return method


for _fname in FUNCTIONS:
    if not hasattr(SrvDhan, _fname):
        setattr(SrvDhan, _fname, _make_method(_fname))


# --------------------------------------------------------------------------- remote client + API hooks
class DhanClient(BrokerClient):
    """Same method names as SrvDhan over api_dhan.py.   DhanClient("http://127.0.0.1:5056", "dhan-rax")"""

    def __init__(self, base_url, profile, token=None, timeout=90):
        super().__init__(base_url, BROKER, profile, token, timeout)


SERVICE = SrvDhan
HELPERS = {"security_id": "read", "expiries": "read", "chain": "read", "contract_quote": "read",
           "equity_quote": "read", "history": "read", "all_trades": "read", "place_contract_order": "trade"}
Error, SessionError, TradingDisabled = DhanError, DhanSessionError, DhanTradingDisabled


if __name__ == "__main__":
    import sys
    d = SrvDhan(sys.argv[1] if len(sys.argv) > 1 else "dhan-rax")
    print(d)
    t0 = time.time()
    print(d.fund_limits())
    print(d.positions())
    print(d.holdings())
    print(f"done in {time.time() - t0:.1f}s")
