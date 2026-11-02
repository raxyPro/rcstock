"""srvBreeze - one library for every ICICI Direct Breeze API function.

    from srvBreeze import SrvBreeze
    b = SrvBreeze("ic-rax")                       # profile key from broker.config
    df = b.portfolio_positions()                  # DataFrame, short column names
    df = b.option_chain(stock_code="NIFTY", expiry_date="2026-11-25", right="call")
    raw = b.funds(raw=True)                       # untouched Breeze response
    b.functions()                                 # list of all calls + parameters

Login first each day with   login.bat ic-rax   (see login.py).

Every call goes through SrvBreeze.call(name, **params) which
  * blocks trade calls when allow_trading is false for the profile
  * converts plain dates ("2026-10-30", "30-Oct-2026") to Breeze ISO format
  * maps long Breeze column names to the short rcstock names (COLMAP)
  * returns a DataFrame for list results, a dict for single-record results
  * raises BreezeError when Breeze returns an error (raw=True never raises)

Same interface remotely:  BreezeClient("http://127.0.0.1:5055", "ic-rax", token)  (see api_breeze.py)
"""
import inspect
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import numpy as np
import pandas as pd

import broker_cfg

BROKER = "breeze"
LOGIN_URL = "https://api.icicidirect.com/apiuser/login?api_key={api_key}"


class BreezeError(Exception):
    pass


class BreezeSessionError(BreezeError):
    pass


class BreezeTradingDisabled(BreezeError):
    pass


# --------------------------------------------------------------------------- column map
# long Breeze column name -> short rcstock name (merged from ic/positions, ic/orders, ic/futopt, ic/bhav)
COLMAP = {
    # contract
    "stock_code": "ic_sym", "exchange_code": "exg", "product_type": "prd", "segment": "seg",
    "expiry_date": "expdt", "strike_price": "stk", "right": "right", "datetime": "dt",
    # order / trade
    "order_id": "oid", "exchange_order_id": "exg_oid", "action": "act", "quantity": "qty",
    "order_type": "otyp", "average_price": "avg", "average_cost": "avg", "price": "prc",
    "brokerage_amount": "brk", "book_type": "bktype", "settlement_code": "stlcode",
    "settlement_id": "stlcode", "eatm_withheld_amount": "ew_amt", "cash_withheld_amount": "cw_amt",
    # positions
    "margin_amount": "margin", "stock_index_indicator": "si_ind", "cover_quantity": "cov_qty",
    "stoploss_trigger": "sl_trig", "stoploss": "sl", "take_profit": "tp",
    "available_margin": "av_margin", "squareoff_mode": "sqf_mode", "mtf_sell_quantity": "mtf_sqty",
    "mtf_net_amount_payable": "mtf_nap", "mtf_expiry_date": "mtf_edt", "pnl": "pl",
    # quotes / option chain
    "open_interest": "oi", "best_bid_price": "bbp", "best_offer_price": "bop",
    "best_bid_quantity": "bbq", "best_offer_quantity": "boq", "ltp_percent_change": "lptc",
    "upper_circuit": "uc", "lower_circuit": "lc", "total_quantity_traded": "tqt",
    "total_buy_qty": "totbq", "total_sell_qty": "totsq", "previous_close": "pcls",
}

NUMERIC_COLS = ["stk", "qty", "avg", "ltp", "prc", "open", "high", "low", "close", "volume", "oi",
                "bbp", "bop", "bbq", "boq", "pcls", "spot_price", "uc", "lc", "tqt", "pl", "brk",
                "margin", "chnge_oi", "ltt"]


def short_cols(columns):
    return [COLMAP.get(c, c) for c in columns]


# --------------------------------------------------------------------------- function registry
# name -> (Breeze SDK method, kind, description)
#   kind: read  = safe query
#         trade = changes orders/funds/margin; needs allow_trading=true on the profile
FUNCTIONS = {
    # account
    "customer_details":   ("get_customer_details", "read", "Client code, name, segments, exchanges"),
    "funds":              ("get_funds", "read", "Bank balance, allocated / blocked funds per segment"),
    "set_funds":          ("set_funds", "trade", "Allocate/release funds to a segment (transaction_type=debit|credit)"),
    "demat_holdings":     ("get_demat_holdings", "read", "Demat holdings"),
    "portfolio_holdings": ("get_portfolio_holdings", "read", "Portfolio holdings (exchange_code, from_date, to_date)"),
    "portfolio_positions": ("get_portfolio_positions", "read", "Open F&O / intraday positions with pl_calc"),
    "margin":             ("get_margin", "read", "Margin details for an exchange_code"),
    "add_margin":         ("add_margin", "trade", "Add margin to a position"),
    # market data
    "quotes":             ("get_quotes", "read", "Quote for one contract (cash / futures / options)"),
    "option_chain":       ("get_option_chain_quotes", "read", "Option chain for stock_code + expiry_date + right"),
    "historical":         ("get_historical_data", "read", "OHLC history (interval 1minute|5minute|30minute|1day)"),
    "historical_v2":      ("get_historical_data_v2", "read", "OHLC history v2 (interval 1second|1minute|5minute|30minute|1day)"),
    "names":              ("get_names", "read", "Map an exchange symbol to ICICI stock_code"),
    # orders
    "order_list":         ("get_order_list", "read", "Order book for exchange_code between from_date and to_date"),
    "order_detail":       ("get_order_detail", "read", "One order by order_id"),
    "preview_order":      ("preview_order", "read", "Brokerage / charges preview for an order"),
    "margin_calculator":  ("margin_calculator", "read", "Margin required for a list of legs"),
    "limit_calculator":   ("limit_calculator", "read", "Limit price calculator"),
    "place_order":        ("place_order", "trade", "Place an order"),
    "modify_order":       ("modify_order", "trade", "Modify an open order"),
    "cancel_order":       ("cancel_order", "trade", "Cancel an open order"),
    "square_off":         ("square_off", "trade", "Square off a position"),
    # trades
    "trade_list":         ("get_trade_list", "read", "Executed trades between from_date and to_date"),
    "trade_detail":       ("get_trade_detail", "read", "Trade details for an order_id"),
    # GTT
    "gtt_order_book":     ("gtt_order_book", "read", "GTT order book"),
    "gtt_single_leg_place": ("gtt_single_leg_place_order", "trade", "Place single-leg GTT"),
    "gtt_single_leg_modify": ("gtt_single_leg_modify_order", "trade", "Modify single-leg GTT"),
    "gtt_single_leg_cancel": ("gtt_single_leg_cancel_order", "trade", "Cancel single-leg GTT"),
    "gtt_three_leg_place": ("gtt_three_leg_place_order", "trade", "Place three-leg (OCO) GTT"),
    "gtt_three_leg_modify": ("gtt_three_leg_modify_order", "trade", "Modify three-leg GTT"),
    "gtt_three_leg_cancel": ("gtt_three_leg_cancel_order", "trade", "Cancel three-leg GTT"),
}

# --------------------------------------------------------------------------- date handling
DATE_PARAMS = {"from_date", "to_date", "expiry_date", "validity_date", "trade_date"}
DEFAULT_TIME = "T06:00:00.000Z"
TIME_OVERRIDES = {  # (function, param) -> time suffix; matches what already works in ic/*
    ("order_list", "from_date"): "T00:00:00.000Z",
    ("order_list", "to_date"): "T23:59:59.000Z",
    ("historical", "from_date"): "T09:15:00.000Z",
    ("historical", "to_date"): "T15:30:00.000Z",
    ("historical_v2", "from_date"): "T09:15:00.000Z",
    ("historical_v2", "to_date"): "T15:30:00.000Z",
}
_DATE_FORMATS = ["%Y-%m-%d", "%d-%b-%Y", "%d-%B-%Y", "%d%b%Y", "%d%b%y", "%d-%m-%Y", "%d/%m/%Y"]


def to_breeze_date(value, suffix=DEFAULT_TIME):
    """'2026-10-30' / '30-Oct-2026' / date / datetime -> '2026-10-30T06:00:00.000Z'.
    Values that already contain a time ('T') or are empty are returned unchanged."""
    if value in (None, ""):
        return value
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.strftime("%Y-%m-%d") + suffix
    if hasattr(value, "strftime"):  # date
        return value.strftime("%Y-%m-%d") + suffix
    s = str(value).strip()
    if "T" in s:
        return s
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d") + suffix
        except ValueError:
            continue
    return s  # unknown format - let Breeze validate it


# --------------------------------------------------------------------------- result handling
def to_frame(success):
    if success is None:
        return pd.DataFrame()
    if isinstance(success, list):
        df = pd.DataFrame(success)
    elif isinstance(success, dict):
        df = pd.DataFrame([success])
    else:
        return success
    if df.empty:
        return df
    df.columns = short_cols(df.columns)
    df = df.loc[:, ~df.columns.duplicated()]
    for c in NUMERIC_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "act" in df.columns:
        df["act"] = df["act"].astype(str).str.strip().str.lower()
    if {"ic_sym", "expdt", "stk", "right"}.issubset(df.columns):
        exp = pd.to_datetime(df["expdt"], errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d")
        df["cont"] = (df["ic_sym"].astype(str) + "|" + exp.fillna(df["expdt"].astype(str)) + "|"
                      + df["stk"].astype(str).str.replace(r"\.0$", "", regex=True) + "|"
                      + df["right"].astype(str))
    return df


# --------------------------------------------------------------------------- session
_SESSIONS = {}  # profile -> BreezeConnect (per process)


def _breeze_class():
    from breeze_connect import BreezeConnect  # heavy import (downloads security master)
    return BreezeConnect


def connect(profile, token):
    """Creates a BreezeConnect session from a session token (used by login.py and SrvBreeze)."""
    cfg = broker_cfg.get_profile(profile, BROKER)
    if not cfg.get("api_key") or not cfg.get("api_secret"):
        raise BreezeSessionError(
            f"api_key / api_secret empty for '{cfg['profile']}'. Set them in .env "
            f"(see broker.config for the variable names).")
    isec = _breeze_class()(api_key=cfg["api_key"])
    isec.generate_session(api_secret=cfg["api_secret"], session_token=str(token))
    return isec


def get_session(profile, refresh=False):
    profile = broker_cfg.resolve_name(profile)
    if not refresh and profile in _SESSIONS:
        return _SESSIONS[profile]
    s = broker_cfg.get_session(profile)
    if not s:
        raise BreezeSessionError(f"No session for '{profile}' today. Run:  login.bat {profile}")
    _SESSIONS[profile] = connect(profile, s["token"])
    return _SESSIONS[profile]


def login_url(profile):
    cfg = broker_cfg.get_profile(profile, BROKER)
    return LOGIN_URL.format(api_key=urllib.parse.quote_plus(cfg.get("api_key", "")))


def sdk_params(name):
    """Parameter names of the underlying Breeze SDK method (read from the installed SDK)."""
    sdk_name = FUNCTIONS[name][0]
    try:
        fn = getattr(_breeze_class(), sdk_name)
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


# --------------------------------------------------------------------------- main class
class SrvBreeze:
    def __init__(self, profile="ic-rax", connect_now=False):
        self.cfg = broker_cfg.get_profile(profile, BROKER)
        self.profile = self.cfg["profile"]
        self.allow_trading = bool(self.cfg.get("allow_trading", False))
        if connect_now:
            self.isec

    def __repr__(self):
        return f"SrvBreeze('{self.profile}', trading={'on' if self.allow_trading else 'off'})"

    @property
    def isec(self):
        """The raw BreezeConnect object - use for anything not wrapped here."""
        return get_session(self.profile)

    # ---- generic dispatcher ------------------------------------------------
    def call(self, name, raw=False, **params):
        if name not in FUNCTIONS:
            raise BreezeError(f"Unknown function '{name}'. See functions().")
        sdk, kind, _ = FUNCTIONS[name]
        if kind == "trade" and not self.allow_trading:
            raise BreezeTradingDisabled(
                f"'{name}' blocked: allow_trading is false for '{self.profile}' in broker.config")
        for p in list(params):
            if p in DATE_PARAMS:
                params[p] = to_breeze_date(params[p], TIME_OVERRIDES.get((name, p), DEFAULT_TIME))
        if name == "customer_details" and not params.get("api_session"):
            params["api_session"] = broker_cfg.get_session(self.profile)["token"]

        res = getattr(self.isec, sdk)(**params)
        if raw:
            return res
        if not isinstance(res, dict):
            return res
        if res.get("Status") not in (200, None) or (res.get("Error") and not res.get("Success")):
            if "no data" in str(res.get("Error", "")).lower():
                return pd.DataFrame()
            raise BreezeError(f"{name}: {res.get('Error') or res}")
        success = res.get("Success")
        if isinstance(success, list) or name in ("portfolio_positions", "order_list", "trade_list",
                                                  "portfolio_holdings", "demat_holdings"):
            df = to_frame(success)
            if name == "portfolio_positions" and not df.empty and {"act", "ltp", "avg", "qty"} <= set(df.columns):
                q = df["qty"].abs()
                df["pl_calc"] = np.where(df["act"].eq("buy"), (df["ltp"] - df["avg"]) * q,
                                         (df["avg"] - df["ltp"]) * q)
            return df
        if isinstance(success, dict):
            return {COLMAP.get(k, k): v for k, v in success.items()}
        return success

    def functions(self):
        return functions()

    # ---- rcstock helpers (contract string = SYM|YYYY-MM-DD|STRIKE|Call/Put/Fut) ----
    @staticmethod
    def parse_cont(cont):
        sym, exp, stk, right = (cont.split("|") + ["", "", "", ""])[:4]
        if right.lower() in ("fut", "futures", "others"):
            return dict(stock_code=sym.upper(), expiry_date=exp, strike_price="0",
                        right="others", product_type="futures")
        return dict(stock_code=sym.upper(), expiry_date=exp, strike_price=stk,
                    right=right.lower(), product_type="options")

    def contract_quote(self, cont, exchange_code="NFO", raw=False):
        """Quote for 'NIFTY|2026-11-25|24000|Put'."""
        return self.call("quotes", raw=raw, exchange_code=exchange_code, **self.parse_cont(cont))

    def cash_quote(self, sym, exchange_code="NSE", raw=False):
        return self.call("quotes", raw=raw, stock_code=sym, exchange_code=exchange_code,
                         product_type="cash", expiry_date="", right="", strike_price="")

    def place_contract_order(self, cont, action, quantity, price=None, product=None,
                             exchange_code="NFO", user_remark="auto"):
        """Limit order on a contract string; price defaults to best offer (buy) / best bid (sell).
        Same logic as ic/ic_trade.placeAutoTradeOrder."""
        c = self.parse_cont(cont)
        action = action.lower()
        if price is None:
            q = self.contract_quote(cont, exchange_code)
            row = q.iloc[0] if isinstance(q, pd.DataFrame) else q
            price = row["bop"] if action == "buy" else row["bbp"]
        return self.call("place_order", stock_code=c["stock_code"], exchange_code=exchange_code,
                         product=product or c["product_type"], action=action, order_type="limit",
                         stoploss="0", quantity=str(quantity), price=str(price), validity="day",
                         validity_date=datetime.now().strftime("%Y-%m-%d"), disclosed_quantity="0",
                         expiry_date=c["expiry_date"], right=c["right"], strike_price=c["strike_price"],
                         user_remark=user_remark)

    def place_auto_trade(self, trade):
        """trade = {'action': 'Buy', 'product_type': 'options', 'contract': 'NIFTY|...', 'quantity': 75}"""
        return self.place_contract_order(trade["contract"], trade["action"], trade["quantity"],
                                         product=trade.get("product_type"))


# create one shortcut method per registered function: b.funds(), b.order_list(exchange_code=..), ...
def _make_method(fname):
    def method(self, raw=False, **params):
        return self.call(fname, raw=raw, **params)
    method.__name__ = fname
    method.__doc__ = f"{FUNCTIONS[fname][2]}  [Breeze: {FUNCTIONS[fname][0]}, {FUNCTIONS[fname][1]}]"
    return method


for _fname in FUNCTIONS:
    setattr(SrvBreeze, _fname, _make_method(_fname))


# --------------------------------------------------------------------------- remote client + API hooks
from broker_api import BrokerClient  # noqa: E402


class BreezeClient(BrokerClient):
    """Same method names as SrvBreeze, but calls api_breeze.py over HTTP.
        b = BreezeClient("http://127.0.0.1:5055", "ic-rax")     # token from BREEZE_API_TOKEN in .env
        df = b.portfolio_positions()
    """

    def __init__(self, base_url, profile, token=None, timeout=90):
        super().__init__(base_url, BROKER, profile, token, timeout)


# used by broker_api.create_app (api_breeze.py)
SERVICE = SrvBreeze
HELPERS = {"contract_quote": "read", "cash_quote": "read", "place_contract_order": "trade"}
Error, SessionError, TradingDisabled = BreezeError, BreezeSessionError, BreezeTradingDisabled


if __name__ == "__main__":
    import sys
    prof = sys.argv[1] if len(sys.argv) > 1 else "ic-rax"
    b = SrvBreeze(prof)
    print(b)
    t0 = time.time()
    print(b.customer_details())
    print(b.portfolio_positions())
    print(f"done in {time.time() - t0:.1f}s")
    df=b.historical(interval="1day", from_date="1900-01-01", to_date="2026-10-30",
             stock_code="RELIND", exchange_code="NSE", product_type="cash")
    print(df.head())

