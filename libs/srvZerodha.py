"""srvZerodha - one library for every Zerodha Kite Connect API function (kiteconnect SDK).

    from srvZerodha import SrvZerodha
    z = SrvZerodha("zerodha-rax")                  # profile key from broker.config
    z.user_profile()                               # dict  (Kite 'profile'; renamed - z.profile is the profile key)
    z.positions()                                  # DataFrame (book="net" | "day"), short names + cont
    z.ltp(instruments="NSE:RELIANCE,NSE:NIFTY 50") # DataFrame, one row per instrument
    z.history("RELIANCE", "2026-10-01", "2026-10-30")             # by name (token looked up)
    z.contract_quote("NIFTY|2026-11-25|24000|Put")                # rcstock contract string
    z.functions()

Session: Kite access token, valid until ~06:00 the next morning.
    login.bat zerodha-rax          opens Kite login, paste the redirect URL (request_token=...)
If the profile has "share_token_file" (market/.kite_token.json) the token is shared both ways with
`market login`, so either login works for both.
"""
import inspect
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

import broker_cfg
from broker_api import BrokerClient, parse_date, ymd

BROKER = "zerodha"
LIBS_DIR = Path(__file__).resolve().parent
CACHE_DIR = LIBS_DIR / ".cache"


class ZerodhaError(Exception):
    pass


class ZerodhaSessionError(ZerodhaError):
    pass


class ZerodhaTradingDisabled(ZerodhaError):
    pass


# --------------------------------------------------------------------------- column map
COLMAP = {
    "tradingsymbol": "sym", "exchange": "exg", "instrument_token": "itoken", "exchange_token": "etoken",
    "transaction_type": "side", "quantity": "qty", "average_price": "avg", "last_price": "ltp",
    "pnl": "pl", "product": "prd", "order_type": "otyp", "order_id": "oid", "exchange_order_id": "exg_oid",
    "parent_order_id": "parent_oid", "trigger_price": "trigger", "filled_quantity": "fill_qty",
    "pending_quantity": "pend_qty", "cancelled_quantity": "cxl_qty", "disclosed_quantity": "disc_qty",
    "order_timestamp": "created_at", "exchange_timestamp": "exch_time", "exchange_update_timestamp": "exch_upd",
    "status_message": "msg", "buy_quantity": "buy_qty", "sell_quantity": "sell_qty", "buy_price": "buy_avg",
    "sell_price": "sell_avg", "close_price": "pcls", "t1_quantity": "t1_qty", "realised_quantity": "real_qty",
    "collateral_quantity": "coll_qty", "used_quantity": "used_qty", "opening_quantity": "open_qty",
    "overnight_quantity": "ovn_qty", "day_change": "chg", "day_change_percentage": "chg_pct",
    "unrealised": "unrelpl", "realised": "realpl", "m2m": "m2m", "multiplier": "mult",
    "instrument_type": "itype", "strike": "stk", "expiry": "expdt", "lot_size": "lot", "tick_size": "tick",
    "net_change": "chg", "lower_circuit_limit": "lc", "upper_circuit_limit": "uc",
    "buy_quantity_total": "totbq", "sell_quantity_total": "totsq", "trade_id": "tid", "fill_timestamp": "fill_time",
}
NUMERIC_COLS = ["qty", "avg", "ltp", "pl", "price", "trigger", "fill_qty", "pend_qty", "buy_qty", "sell_qty",
                "buy_avg", "sell_avg", "pcls", "stk", "open", "high", "low", "close", "volume", "oi"]


def short_cols(columns):
    return [COLMAP.get(c, c) for c in columns]


# --------------------------------------------------------------------------- function registry
FUNCTIONS = {
    # user
    "user_profile":     ("profile", "read", "User profile (user_id, name, exchanges, products)"),
    "margins":          ("margins", "read", "Funds and margins (segment=equity|commodity)"),
    # portfolio
    "holdings":         ("holdings", "read", "Demat holdings"),
    "positions":        ("positions", "read", "Positions; book=net (default) | day"),
    "mf_holdings":      ("mf_holdings", "read", "Mutual fund holdings"),
    # orders
    "orders":           ("orders", "read", "Today's order book"),
    "order_history":    ("order_history", "read", "All states of one order_id"),
    "order_trades":     ("order_trades", "read", "Trades for one order_id"),
    "trades":           ("trades", "read", "Today's trades"),
    "order_margins":    ("order_margins", "read", "Margin for a list of orders (params=[{...}])"),
    "basket_order_margins": ("basket_order_margins", "read", "Basket margin (params=[{...}])"),
    "virtual_contract_note": ("get_virtual_contract_note", "read", "Charges for executed orders"),
    "gtts":             ("get_gtts", "read", "GTT list"),
    "gtt":              ("get_gtt", "read", "One GTT by trigger_id"),
    "mf_orders":        ("mf_orders", "read", "MF orders"),
    "mf_sips":          ("mf_sips", "read", "MF SIPs"),
    # market data
    "ltp":              ("ltp", "read", "LTP; instruments='NSE:RELIANCE,NSE:NIFTY 50'"),
    "ohlc":             ("ohlc", "read", "OHLC + LTP; instruments='NSE:INFY,NFO:NIFTY25NOVFUT'"),
    "quote":            ("quote", "read", "Full quote + best bid/ask; instruments=..."),
    "historical":       ("historical_data", "read", "Candles; instrument_token, from_date, to_date, interval"),
    "instruments":      ("instruments", "read", "Instrument master (exchange=NSE|NFO|BSE...) - large"),
    "trigger_range":    ("trigger_range", "read", "Trigger range for CO orders"),
    # trading
    "place_order":      ("place_order", "trade", "Place an order (variety=regular|amo|co|iceberg)"),
    "modify_order":     ("modify_order", "trade", "Modify an open order"),
    "cancel_order":     ("cancel_order", "trade", "Cancel an open order"),
    "exit_order":       ("exit_order", "trade", "Exit a CO order"),
    "convert_position": ("convert_position", "trade", "Convert position product"),
    "place_gtt":        ("place_gtt", "trade", "Place GTT"),
    "modify_gtt":       ("modify_gtt", "trade", "Modify GTT"),
    "delete_gtt":       ("delete_gtt", "trade", "Delete GTT"),
}
TABLE_FUNCS = {"holdings", "positions", "mf_holdings", "orders", "order_history", "order_trades", "trades",
               "gtts", "mf_orders", "mf_sips", "historical", "instruments", "virtual_contract_note"}
MULTI_INSTRUMENT = {"ltp", "ohlc", "quote"}
INT_PARAMS = {"instrument_token", "quantity", "disclosed_quantity", "trigger_id", "validity_ttl",
              "iceberg_legs", "iceberg_quantity"}
FLOAT_PARAMS = {"price", "trigger_price", "last_price"}
BOOL_PARAMS = {"continuous", "oi", "consider_positions"}


def _coerce(fname, name, value):
    if value is None or value == "":
        return value
    if fname == "historical" and name in ("from_date", "to_date"):
        d = parse_date(value)
        if d is None or (isinstance(value, str) and len(value.strip()) > 10):
            return value                        # keep explicit times
        return d.strftime("%Y-%m-%d") + (" 00:00:00" if name == "from_date" else " 23:59:59")
    if name in INT_PARAMS:
        return int(float(value))
    if name in FLOAT_PARAMS:
        return float(value)
    if name in BOOL_PARAMS and isinstance(value, str):
        return value.lower() in ("1", "true", "yes")
    return value


# --------------------------------------------------------------------------- session
_SESSIONS = {}


def _kite_class():
    from kiteconnect import KiteConnect
    return KiteConnect


def next_6am(t=None):
    t = t or datetime.now()
    d = t.date() + (timedelta(days=1) if t.hour >= 6 else timedelta(0))
    return datetime(d.year, d.month, d.day, 6, 0, 0)


def _share_file(cfg):
    p = cfg.get("share_token_file")
    return (LIBS_DIR / p).resolve() if p else None


def write_share_file(cfg, token, user_id=""):
    p = _share_file(cfg)
    if not p:
        return False
    try:
        p.write_text(json.dumps({"access_token": token, "user_id": user_id,
                                 "login_time": datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
        return True
    except OSError as e:
        print(f"  (could not update {p}: {e})")
        return False


def current_token(profile):
    """(token, source): libs login first, then the shared market token file (if valid)."""
    s = broker_cfg.get_session(profile)
    if s:
        return s["token"], "login"
    cfg = broker_cfg.get_profile(profile, BROKER)
    p = _share_file(cfg)
    if p and p.exists():
        try:
            tok = json.loads(p.read_text(encoding="utf-8"))
            lt = datetime.fromisoformat(tok.get("login_time", "1900-01-01T00:00:00"))
            if datetime.now() < next_6am(lt) and tok.get("access_token"):
                return tok["access_token"], str(p.name)
        except (ValueError, OSError):
            pass
    return None, None


def save_token(profile, token, user_id="", user_name=""):
    cfg = broker_cfg.get_profile(profile, BROKER)
    shared = write_share_file(cfg, token, user_id)
    return broker_cfg.save_session(profile, token, expires=next_6am().isoformat(timespec="seconds"),
                                   client_code=user_id, client_name=user_name,
                                   shared_with=cfg.get("share_token_file") if shared else None)


def new_kite(profile):
    cfg = broker_cfg.get_profile(profile, BROKER)
    if not cfg.get("api_key"):
        raise ZerodhaSessionError(f"api_key empty for '{cfg['profile']}' (see broker.config / .env)")
    return _kite_class()(api_key=cfg["api_key"])


def get_session(profile, refresh=False):
    profile = broker_cfg.resolve_name(profile)
    tok, _ = current_token(profile)
    if not tok:
        raise ZerodhaSessionError(f"No Kite session for '{profile}' (expires 6 AM daily). Run:  login.bat {profile}")
    cached = _SESSIONS.get(profile)
    if refresh or not cached or cached[0] != tok:
        kite = new_kite(profile)
        kite.set_access_token(tok)
        _SESSIONS[profile] = (tok, kite)
    return _SESSIONS[profile][1]


def login_url(profile):
    return new_kite(profile).login_url()


def extract_request_token(text):
    text = (text or "").strip()
    return parse_qs(urlparse(text).query).get("request_token", [text])[0].strip()


def sdk_params(name):
    try:
        fn = getattr(_kite_class(), FUNCTIONS[name][0])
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
    if "side" in df.columns:
        df["side"] = df["side"].astype(str).str.lower()
    return df


def flatten_quotes(data):
    """{'NSE:INFY': {...}} -> one row per instrument (ohlc flattened, best bid/ask from depth)."""
    rows = []
    for inst, q in (data or {}).items():
        q = dict(q or {})
        ohlc = q.pop("ohlc", None)
        depth = q.pop("depth", None)
        row = {"instrument": inst, **q}
        if isinstance(ohlc, dict):
            row.update(ohlc)
        if isinstance(depth, dict):
            b, s = (depth.get("buy") or [{}])[0], (depth.get("sell") or [{}])[0]
            row.update(bbp=b.get("price"), bbq=b.get("quantity"), bop=s.get("price"), boq=s.get("quantity"))
        rows.append(row)
    return to_frame(rows)


# --------------------------------------------------------------------------- instruments cache
_INSTR = {}


def instruments_df(exchange="NSE"):
    """Kite instrument master for an exchange, cached once a day in libs/.cache."""
    from_cache = _INSTR.get(exchange)
    day = datetime.now().strftime("%Y%m%d")
    if from_cache is not None and from_cache[0] == day:
        return from_cache[1]
    CACHE_DIR.mkdir(exist_ok=True)
    path = CACHE_DIR / f"kite_instruments_{exchange}_{day}.csv"
    if path.exists():
        df = pd.read_csv(path, low_memory=False)
    else:
        raise LookupError(path)
    _INSTR[exchange] = (day, df)
    return df


# --------------------------------------------------------------------------- main class
class SrvZerodha:
    def __init__(self, profile="zerodha-rax"):
        self.cfg = broker_cfg.get_profile(profile, BROKER)
        self.profile = self.cfg["profile"]
        self.allow_trading = bool(self.cfg.get("allow_trading", False))

    def __repr__(self):
        return f"SrvZerodha('{self.profile}', trading={'on' if self.allow_trading else 'off'})"

    @property
    def kite(self):
        """The raw KiteConnect object."""
        return get_session(self.profile)

    def call(self, name, raw=False, **params):
        if name not in FUNCTIONS:
            raise ZerodhaError(f"Unknown function '{name}'. See functions().")
        sdk, kind, _ = FUNCTIONS[name]
        if kind == "trade" and not self.allow_trading:
            raise ZerodhaTradingDisabled(
                f"'{name}' blocked: allow_trading is false for '{self.profile}' in broker.config")
        book = params.pop("book", "net") if name == "positions" else None
        args = []
        if name in MULTI_INSTRUMENT or name == "trigger_range":
            inst = params.pop("instruments", params.pop("instrument", []))
            if isinstance(inst, str):
                inst = [i.strip() for i in inst.split(",") if i.strip()]
            args = list(inst)
        if name == "place_order":
            params.setdefault("variety", "regular")
        params = {k: _coerce(name, k, v) for k, v in params.items()}
        try:
            res = getattr(self.kite, sdk)(*args, **params)
        except Exception as e:
            ename = type(e).__name__
            if ename == "TokenException":
                raise ZerodhaSessionError(f"{name}: {e} - run  login.bat {self.profile}") from e
            if ename in ("InputException", "OrderException", "PermissionException", "GeneralException",
                         "DataException", "NetworkException"):
                raise ZerodhaError(f"{name}: {ename}: {e}") from e
            raise
        if raw:
            return res
        if name == "positions":
            return to_frame((res or {}).get(book, []))
        if name in MULTI_INSTRUMENT:
            return flatten_quotes(res)
        if name in TABLE_FUNCS or isinstance(res, list):
            df = to_frame(res if isinstance(res, list) else [])
            if name == "historical" and "date" in df.columns:
                df = df.rename(columns={"date": "dt"})
                df["dt"] = pd.to_datetime(df["dt"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
            return df
        if isinstance(res, dict):
            return {COLMAP.get(k, k): v for k, v in res.items()}
        return res

    def functions(self):
        return functions()

    # ---------------- rcstock helpers ----------------
    def instrument_master(self, exchange="NSE"):
        try:
            return instruments_df(exchange)
        except LookupError as e:
            df = pd.DataFrame(self.kite.instruments(exchange))
            df.to_csv(e.args[0], index=False)
            for old in CACHE_DIR.glob(f"kite_instruments_{exchange}_*.csv"):
                if old != e.args[0]:
                    try:
                        old.unlink()
                    except OSError:
                        pass
            _INSTR[exchange] = (datetime.now().strftime("%Y%m%d"), df)
            return df

    def instrument(self, item, exchange="NSE"):
        """'RELIANCE' | 'NIFTY 50' | 'NIFTY|2026-11-25|24000|Put' | 'NIFTY|2026-11-25|0|Fut'
        -> dict(exchange, tradingsymbol, instrument_token, lot_size, key='NFO:NIFTY25N2524000PE')."""
        if "|" in str(item):
            sym, exp, stk, right = (item.split("|") + ["", "", "", ""])[:4]
            exg = "BFO" if exchange == "BSE" else "NFO"
            m = self.instrument_master(exg)
            exp = ymd(exp)
            r = right.lower()
            itype = "FUT" if r in ("fut", "futures", "others", "") else ("CE" if r in ("call", "ce") else "PE")
            rows = m[(m["name"].astype(str).str.upper() == sym.upper()) & (m["expiry"].astype(str).str[:10] == exp)
                     & (m["instrument_type"] == itype)]
            if itype != "FUT":
                rows = rows[pd.to_numeric(rows["strike"], errors="coerce").round(2) == round(float(stk), 2)]
        else:
            exg = exchange
            m = self.instrument_master(exg)
            rows = m[m["tradingsymbol"].astype(str).str.upper() == str(item).upper()]
            if rows.empty and str(item).upper() in ("NIFTY", "BANKNIFTY", "FINNIFTY"):
                alias = {"NIFTY": "NIFTY 50", "BANKNIFTY": "NIFTY BANK", "FINNIFTY": "NIFTY FIN SERVICE"}
                rows = m[m["tradingsymbol"].astype(str).str.upper() == alias[str(item).upper()]]
        if rows.empty:
            raise ZerodhaError(f"'{item}' not found in Kite {exg} instruments")
        r0 = rows.iloc[0]
        return {"exchange": exg, "tradingsymbol": r0["tradingsymbol"], "instrument_token": int(r0["instrument_token"]),
                "lot_size": int(r0.get("lot_size") or 1), "key": f"{exg}:{r0['tradingsymbol']}"}

    def expiries(self, symbol="NIFTY", kind="FUT", exchange="NFO"):
        """Upcoming expiries (YYYY-MM-DD) of an F&O underlying from the Kite instrument master.
        kind: FUT (monthly) or OPT (all option expiries incl. weekly)."""
        m = self.instrument_master(exchange)
        types = ["FUT"] if kind.upper() == "FUT" else ["CE", "PE"]
        rows = m[(m["name"].astype(str).str.upper() == symbol.upper()) & m["instrument_type"].isin(types)]
        exp = sorted({str(e)[:10] for e in rows["expiry"].dropna()})
        today = datetime.now().strftime("%Y-%m-%d")
        return [e for e in exp if e >= today]

    def contract_quote(self, cont, raw=False):
        return self.call("quote", raw=raw, instruments=[self.instrument(cont)["key"]])

    def equity_quote(self, sym, exchange="NSE", raw=False):
        return self.call("quote", raw=raw, instruments=[f"{exchange}:{sym}"])

    def history(self, symbol, from_date, to_date, interval="day", exchange="NSE", oi=False, raw=False):
        """Candles by name or contract string; interval: minute | 3minute | 5minute | 15minute | 60minute | day."""
        tok = self.instrument(symbol, exchange)["instrument_token"]
        return self.call("historical", raw=raw, instrument_token=tok, from_date=from_date, to_date=to_date,
                         interval=interval, oi=oi)

    def place_contract_order(self, cont, action, quantity, price=None, product=None, order_type="LIMIT",
                             variety="regular", tag="auto"):
        """Limit order on 'NIFTY|2026-11-25|24000|Put' or 'RELIANCE'; price defaults to best offer/bid.
        product: NRML (F&O carry), MIS (intraday), CNC (equity delivery)."""
        ins = self.instrument(cont)
        side = action.upper()
        if price is None and order_type.upper() == "LIMIT":
            row = self.call("quote", instruments=[ins["key"]]).iloc[0]
            price = (row.get("bop") if side == "BUY" else row.get("bbp")) or row.get("ltp")
        product = product or ("CNC" if ins["exchange"] in ("NSE", "BSE") else "NRML")
        return self.call("place_order", variety=variety, exchange=ins["exchange"],
                         tradingsymbol=ins["tradingsymbol"], transaction_type=side, quantity=int(quantity),
                         product=product, order_type=order_type.upper(),
                         price=float(price) if price is not None else None, tag=tag)


def _make_method(fname):
    def method(self, raw=False, **params):
        return self.call(fname, raw=raw, **params)
    method.__name__ = fname
    method.__doc__ = f"{FUNCTIONS[fname][2]}  [kiteconnect: {FUNCTIONS[fname][0]}, {FUNCTIONS[fname][1]}]"
    return method


for _fname in FUNCTIONS:
    if not hasattr(SrvZerodha, _fname):
        setattr(SrvZerodha, _fname, _make_method(_fname))


# --------------------------------------------------------------------------- remote client + API hooks
class ZerodhaClient(BrokerClient):
    """Same method names as SrvZerodha over api_zerodha.py.   ZerodhaClient("http://127.0.0.1:5057", "zerodha-rax")"""

    def __init__(self, base_url, profile, token=None, timeout=90):
        super().__init__(base_url, BROKER, profile, token, timeout)


SERVICE = SrvZerodha
HELPERS = {"instrument": "read", "expiries": "read", "contract_quote": "read", "equity_quote": "read", "history": "read",
           "place_contract_order": "trade"}
Error, SessionError, TradingDisabled = ZerodhaError, ZerodhaSessionError, ZerodhaTradingDisabled


if __name__ == "__main__":
    import sys
    z = SrvZerodha(sys.argv[1] if len(sys.argv) > 1 else "zerodha-rax")
    print(z)
    t0 = time.time()
    print(z.user_profile())
    print(z.positions())
    print(z.ltp(instruments="NSE:RELIANCE,NSE:NIFTY 50"))
    print(f"done in {time.time() - t0:.1f}s")
