"""srvYahoo - Yahoo Finance (yfinance) in the same shape as the broker libraries. No login, read-only.

    from srvYahoo import SrvYahoo
    y = SrvYahoo()                                   # profile "yahoo" in broker.config
    y.history(symbol="RELIANCE", period="1y")        # NSE by default -> RELIANCE.NS
    y.fundamentals("RELIANCE")                       # key ratios in one dict (PE, PB, ROE, margins, growth...)
    y.financials("TCS", statement="income", freq="quarterly")
    y.compare(["TCS", "INFY", "HCLTECH"])            # fundamentals side by side
    y.income_stmt(symbol="INFY", freq="yearly")      # any yfinance call by name
    y.option_chain(symbol="AAPL", exchange="US")     # nearest expiry, calls + puts in one table
    y.search(query="tata motors")
    y.functions()

Symbols: 'RELIANCE' -> RELIANCE.NS (exchange="NSE", default), RELIANCE.BO (exchange="BSE"),
'AAPL' with exchange="US", Yahoo symbols as-is ('^NSEI', 'TCS.NS', 'USDINR=X', 'BTC-USD'),
index names NIFTY, BANKNIFTY, SENSEX, FINNIFTY, NIFTYIT, INDIAVIX.

Results: DataFrames with snake_case columns (statements: one row per period), dicts for info-type
calls. Dates accept any common format; 'end' is inclusive.
"""
import inspect
import re
import time
from datetime import timedelta

import numpy as np
import pandas as pd

import broker_cfg
from broker_api import BrokerClient, parse_date

BROKER = "yahoo"
NEEDS_LOGIN = False
INDEX_ALIASES = {"NIFTY": "^NSEI", "NIFTY50": "^NSEI", "NIFTY 50": "^NSEI", "BANKNIFTY": "^NSEBANK",
                 "NIFTYBANK": "^NSEBANK", "SENSEX": "^BSESN", "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
                 "NIFTYIT": "^CNXIT", "INDIAVIX": "^INDIAVIX", "MIDCPNIFTY": "NIFTY_MID_SELECT.NS",
                 "NIFTYNEXT50": "^NSMIDCP", "NIFTY500": "^CRSLDX"}
SUFFIX = {"NSE": ".NS", "BSE": ".BO", "US": "", "": ""}


class YahooError(Exception):
    pass


class YahooSessionError(YahooError):      # not used (no login) - kept for the API layer
    pass


class YahooTradingDisabled(YahooError):   # Yahoo is read-only
    pass


# --------------------------------------------------------------------------- function registry
# name -> (yfinance member, kind, description).  Members starting with "yf." are module level.
FUNCTIONS = {
    # prices
    "history":            ("history", "read", "OHLCV; period=1y | start/end, interval=1d|1wk|1mo|1h|5m.., auto_adjust"),
    "download":           ("yf.download", "read", "OHLCV for many symbols (symbols='TCS,INFY'), long format"),
    "fast_info":          ("fast_info", "read", "Last price, prev close, day range, market cap, 52w (fast)"),
    "info":               ("info", "read", "Full Yahoo profile + key statistics (150+ fields)"),
    "history_metadata":   ("history_metadata", "read", "Exchange, currency, timezone, trading periods"),
    "dividends":          ("dividends", "read", "Dividend history"),
    "splits":             ("splits", "read", "Split history"),
    "actions":            ("actions", "read", "Dividends + splits"),
    "capital_gains":      ("capital_gains", "read", "Capital gain distributions (funds)"),
    "shares_full":        ("get_shares_full", "read", "Shares outstanding history (start, end)"),
    # financial statements / fundamentals
    "income_stmt":        ("get_income_stmt", "read", "Income statement; freq=yearly|quarterly|trailing"),
    "balance_sheet":      ("get_balance_sheet", "read", "Balance sheet; freq=yearly|quarterly"),
    "cash_flow":          ("get_cash_flow", "read", "Cash flow; freq=yearly|quarterly|trailing"),
    "valuation":          ("get_valuation_measures", "read", "Valuation measures history (PE, PB, EV/EBITDA ...)"),
    "isin":               ("isin", "read", "ISIN"),
    "sec_filings":        ("sec_filings", "read", "SEC filings (US stocks)"),
    "sustainability":     ("sustainability", "read", "ESG scores"),
    # earnings + analysts
    "calendar":           ("calendar", "read", "Next earnings / dividend dates"),
    "earnings_dates":     ("get_earnings_dates", "read", "Past + upcoming earnings dates with EPS surprise (limit)"),
    "earnings_history":   ("earnings_history", "read", "EPS estimate vs actual, last quarters"),
    "earnings_estimate":  ("earnings_estimate", "read", "Analyst EPS estimates"),
    "revenue_estimate":   ("revenue_estimate", "read", "Analyst revenue estimates"),
    "eps_trend":          ("eps_trend", "read", "EPS estimate trend"),
    "eps_revisions":      ("eps_revisions", "read", "EPS revisions up/down"),
    "growth_estimates":   ("growth_estimates", "read", "Growth estimates vs index"),
    "analyst_price_targets": ("analyst_price_targets", "read", "Target price low / mean / high"),
    "recommendations":    ("recommendations", "read", "Buy/hold/sell counts by month"),
    "recommendations_summary": ("recommendations_summary", "read", "Recommendation summary"),
    "upgrades_downgrades": ("upgrades_downgrades", "read", "Broker upgrades / downgrades"),
    # ownership
    "major_holders":      ("major_holders", "read", "Insider / institution % held"),
    "institutional_holders": ("institutional_holders", "read", "Top institutional holders"),
    "mutualfund_holders": ("mutualfund_holders", "read", "Top mutual fund holders"),
    "insider_transactions": ("insider_transactions", "read", "Insider transactions"),
    "insider_purchases":  ("insider_purchases", "read", "Insider purchases summary"),
    "insider_roster_holders": ("insider_roster_holders", "read", "Insider roster"),
    # options / funds / news
    "options":            ("options", "read", "Option expiry dates"),
    "option_chain":       ("option_chain", "read", "Option chain for date (default nearest); calls + puts"),
    "funds_data":         ("funds_data", "read", "ETF / mutual fund data: overview, holdings, sectors"),
    "news":               ("get_news", "read", "Latest news (count)"),
    # market level (no symbol)
    "search":             ("yf.Search", "read", "Search symbols / news by text (query)"),
    "sector":             ("yf.Sector", "read", "Sector overview + top companies (key='technology')"),
    "industry":           ("yf.Industry", "read", "Industry overview + top companies (key='software-infrastructure')"),
    "market":             ("yf.Market", "read", "Market status + summary (market='in'|'us'|...)"),
    "screen":             ("yf.screen", "read", "Predefined screener (query='day_gainers'|'most_actives'|...)"),
}
NO_SYMBOL = {"download", "search", "sector", "industry", "market", "screen"}
FREQ_FUNCS = {"income_stmt", "balance_sheet", "cash_flow"}

# info field -> short name, used by fundamentals() / compare()
FUNDAMENTALS = {
    "longName": "name", "sector": "sector", "industry": "industry", "currency": "currency",
    "currentPrice": "price", "marketCap": "market_cap", "enterpriseValue": "ev",
    "trailingPE": "pe", "forwardPE": "fwd_pe", "priceToBook": "pb", "priceToSalesTrailing12Months": "ps",
    "trailingPegRatio": "peg", "enterpriseToEbitda": "ev_ebitda", "enterpriseToRevenue": "ev_rev",
    "returnOnEquity": "roe", "returnOnAssets": "roa", "grossMargins": "gross_margin",
    "operatingMargins": "op_margin", "ebitdaMargins": "ebitda_margin", "profitMargins": "net_margin",
    "totalRevenue": "revenue", "ebitda": "ebitda", "netIncomeToCommon": "net_income",
    "revenueGrowth": "rev_growth", "earningsGrowth": "eps_growth", "earningsQuarterlyGrowth": "eps_growth_q",
    "trailingEps": "eps", "forwardEps": "fwd_eps", "bookValue": "book_value",
    "dividendYield": "div_yield", "payoutRatio": "payout", "debtToEquity": "de_ratio",
    "totalDebt": "debt", "totalCash": "cash", "freeCashflow": "fcf", "operatingCashflow": "ocf",
    "currentRatio": "current_ratio", "quickRatio": "quick_ratio", "beta": "beta",
    "fiftyTwoWeekHigh": "high_52w", "fiftyTwoWeekLow": "low_52w", "fiftyDayAverage": "dma50",
    "twoHundredDayAverage": "dma200", "sharesOutstanding": "shares", "floatShares": "float_shares",
    "heldPercentInsiders": "insiders_pct", "heldPercentInstitutions": "institutions_pct",
    "targetMeanPrice": "target_mean", "targetHighPrice": "target_high", "targetLowPrice": "target_low",
    "numberOfAnalystOpinions": "analysts", "recommendationKey": "recommendation",
}


# --------------------------------------------------------------------------- helpers
def ysym(symbol, exchange="NSE"):
    """'RELIANCE' -> 'RELIANCE.NS'; Yahoo symbols are kept; index names mapped."""
    s = str(symbol).strip()
    up = s.upper()
    if up in INDEX_ALIASES:
        return INDEX_ALIASES[up]
    if any(ch in s for ch in ".^=") or (exchange or "").upper() == "US" \
            or re.search(r"-(USD|USDT|INR|EUR|GBP|BTC)$", up):
        return s
    return up + SUFFIX.get((exchange or "NSE").upper(), ".NS")


def snake(name):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(name))
    return re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()


def to_frame(obj, transpose=False, value_name="value"):
    """Series / DataFrame -> DataFrame with snake_case columns and the index as a column."""
    if obj is None:
        return pd.DataFrame()
    if isinstance(obj, pd.Series):
        df = obj.rename(value_name).to_frame()
    elif isinstance(obj, pd.DataFrame):
        df = obj.copy()
    else:
        return obj
    if df.empty:
        return pd.DataFrame()
    if transpose:                     # statements: line items x dates -> one row per period
        df = df.T
        df.index.name = "period"
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = ["_".join(str(x) for x in c if str(x)) for c in df.columns]
    if not (isinstance(df.index, pd.RangeIndex) and df.index.name is None):
        df = df.reset_index()
    df.columns = [snake(c) or "index" for c in df.columns]
    df = df.loc[:, ~pd.Index(df.columns).duplicated()]
    for c in ("date", "datetime"):
        if c in df.columns:
            df = df.rename(columns={c: "dt"})
    if "dt" in df.columns and pd.api.types.is_datetime64_any_dtype(df["dt"]):
        try:
            df["dt"] = df["dt"].dt.tz_localize(None)
        except (TypeError, AttributeError):
            pass
    if transpose and "period" in df.columns:
        df["period"] = pd.to_datetime(df["period"], errors="coerce").dt.strftime("%Y-%m-%d").fillna(df["period"].astype(str))
    df = df.rename(columns={"stock_splits": "splits", "adj_close": "adj_close"})
    return df


def plain(obj):
    """dict-like Yahoo objects (fast_info, calendar, funds parts) -> plain dict."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return {k: plain(v) if isinstance(v, dict) else v for k, v in obj.items()}
    try:
        return {k: obj[k] for k in obj.keys()}
    except Exception:
        return obj


def add_indicators(df):
    """rsi14, ma20/50/100/200, Bollinger(20,2) on 'close' (same set as the old srv_yahoo.calcInd)."""
    c = df["close"]
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    df["rsi14"] = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    for n in (20, 50, 100, 200):
        df[f"ma{n}"] = c.rolling(n).mean()
    sd = c.rolling(20).std(ddof=0)
    df["bb_mid"], df["bb_upper"], df["bb_lower"] = df["ma20"], df["ma20"] + 2 * sd, df["ma20"] - 2 * sd
    return df


def _yf():
    import yfinance as yf
    return yf


def sdk_params(name):
    member = FUNCTIONS[name][0]
    yf = _yf()
    try:
        if member.startswith("yf."):
            obj = getattr(yf, member[3:])
            fn = obj.__init__ if inspect.isclass(obj) else obj
        else:
            fn = getattr(yf.Ticker, member)
            if isinstance(fn, property):
                return ["symbol", "exchange"]
        params = [p for p in inspect.signature(fn).parameters if p not in ("self", "args", "kwargs", "session")]
        if name == "history":
            params = ["period", "interval", "start", "end", "auto_adjust", "actions", "prepost", "repair"]
        return ([] if name in NO_SYMBOL else ["symbol", "exchange"]) + params
    except Exception:
        return []


def functions(with_params=True):
    rows = []
    for name, (member, kind, desc) in FUNCTIONS.items():
        row = {"name": name, "sdk": member if member.startswith("yf.") else f"Ticker.{member}",
               "kind": kind, "desc": desc}
        if with_params:
            row["params"] = sdk_params(name)
        rows.append(row)
    return rows


def _end_inclusive(v):
    d = parse_date(v)
    return (d + timedelta(days=1)).strftime("%Y-%m-%d") if d else v


def _list(v):
    if isinstance(v, str):
        return [x.strip() for x in v.split(",") if x.strip()]
    return list(v or [])


# --------------------------------------------------------------------------- main class
class SrvYahoo:
    def __init__(self, profile="yahoo"):
        self.cfg = broker_cfg.get_profile(profile, BROKER)
        self.profile = self.cfg["profile"]
        self.exchange = self.cfg.get("default_exchange", "NSE")
        self.allow_trading = False
        self._tickers = {}

    def __repr__(self):
        return f"SrvYahoo('{self.profile}', exchange={self.exchange})"

    def ticker(self, symbol, exchange=None):
        """The raw yfinance.Ticker (cached per symbol)."""
        s = ysym(symbol, exchange or self.exchange)
        if s not in self._tickers:
            self._tickers[s] = _yf().Ticker(s)
        return self._tickers[s]

    def call(self, name, raw=False, **params):
        if name not in FUNCTIONS:
            raise YahooError(f"Unknown function '{name}'. See functions().")
        member = FUNCTIONS[name][0]
        exchange = params.pop("exchange", None) or self.exchange
        try:
            if name in NO_SYMBOL:
                res = self._market_call(name, exchange, params, raw)
                return res
            symbol = params.pop("symbol", None)
            if not symbol:
                raise YahooError(f"{name}: 'symbol' is required")
            t = self.ticker(symbol, exchange)
            for k in ("start", "end"):
                if k in params and params[k]:
                    params[k] = _end_inclusive(params[k]) if k == "end" else str(parse_date(params[k]) or params[k])
            for k in ("limit", "count"):
                if k in params:
                    params[k] = int(params[k])
            for k in ("auto_adjust", "actions", "prepost", "repair", "back_adjust", "keepna"):
                if isinstance(params.get(k), str):
                    params[k] = params[k].lower() in ("1", "true", "yes")
            if name == "option_chain":
                params.setdefault("date", (t.options or [None])[0])
                if params["date"]:
                    params["date"] = str(parse_date(params["date"]) or params["date"])
            attr = getattr(t, member)
            res = attr(**params) if callable(attr) else attr
        except YahooError:
            raise
        except Exception as e:
            ename = type(e).__name__
            if "RateLimit" in ename:
                raise YahooError(f"{name}: Yahoo rate limit - wait a minute and retry") from e
            raise YahooError(f"{name}: {ename}: {e}") from e
        if raw:
            return res
        return self._shape(name, res, t)

    # ---------------- result shaping ----------------
    def _shape(self, name, res, t):
        if name in FREQ_FUNCS or name == "valuation":
            return to_frame(res, transpose=name != "valuation")
        if name == "option_chain":
            calls = to_frame(res.calls).assign(right="call")
            puts = to_frame(res.puts).assign(right="put")
            df = pd.concat([calls, puts], ignore_index=True)
            under = getattr(res, "underlying", None) or {}
            if isinstance(under, dict):
                df.insert(0, "spot", under.get("regularMarketPrice"))
            return df
        if name in ("fast_info", "calendar", "analyst_price_targets", "history_metadata"):
            return plain(res)
        if name == "info":
            return dict(res or {})
        if name == "options":
            return list(res or [])
        if name == "funds_data":
            out = {}
            for part in ("description", "fund_overview", "fund_operations", "asset_classes", "top_holdings",
                         "equity_holdings", "bond_holdings", "bond_ratings", "sector_weightings"):
                try:
                    v = getattr(res, part)
                    out[part] = (json_records(to_frame(v)) if isinstance(v, (pd.DataFrame, pd.Series)) else plain(v))
                except Exception:
                    continue                      # part not available for this fund
            return out
        if name in ("news", "sec_filings") and isinstance(res, list):
            rows = [{**(r.get("content") or {}), "id": r.get("id")} if isinstance(r, dict) and "content" in r else r
                    for r in res]
            df = pd.json_normalize(rows)
            df.columns = [snake(c) for c in df.columns]
            keep = [c for c in df.columns if c in ("id", "title", "summary", "pub_date", "provider_display_name",
                                                   "canonical_url_url", "content_type", "date", "type", "edgar_url")]
            return df[keep] if keep else df
        if name == "isin":
            return res
        if isinstance(res, (pd.DataFrame, pd.Series)):
            return to_frame(res, value_name=name)
        if isinstance(res, dict):
            return plain(res)
        return res

    def _market_call(self, name, exchange, params, raw):
        yf = _yf()
        if name == "download":
            syms = [ysym(s, exchange) for s in _list(params.pop("symbols", params.pop("tickers", "")))]
            if not syms:
                raise YahooError("download: 'symbols' is required, e.g. symbols='TCS,INFY'")
            if params.get("end"):
                params["end"] = _end_inclusive(params["end"])
            if params.get("start"):
                params["start"] = str(parse_date(params["start"]))
            params.setdefault("auto_adjust", False)
            df = yf.download(syms, progress=False, group_by="ticker", **params)
            if raw:
                return df
            if df is None or df.empty:
                return pd.DataFrame()
            if isinstance(df.columns, pd.MultiIndex):
                long = df.stack(level=0, future_stack=True).rename_axis(["dt", "symbol"]).reset_index()
            else:
                long = df.reset_index().assign(symbol=syms[0])
            long = to_frame(long)
            return long.dropna(subset=[c for c in ("close",) if c in long.columns])
        if name == "search":
            s = yf.Search(params.pop("query"), **{k: int(v) for k, v in params.items() if k.endswith(("count", "results"))})
            if raw:
                return {"quotes": s.quotes, "news": s.news}
            return to_frame(pd.DataFrame(s.quotes))
        if name in ("sector", "industry"):
            obj = (yf.Sector if name == "sector" else yf.Industry)(params.pop("key"))
            if raw:
                return obj
            out = {"name": obj.name, "symbol": obj.symbol, "overview": plain(obj.overview)}
            for part in ("top_companies", "top_etfs", "top_mutual_funds", "industries", "top_performing_companies",
                         "top_growth_companies"):
                try:
                    v = getattr(obj, part)
                    out[part] = json_records(to_frame(v)) if isinstance(v, (pd.DataFrame, pd.Series)) else plain(v)
                except Exception:
                    pass
            return out
        if name == "market":
            m = yf.Market(params.pop("market", "in"))
            return {"status": plain(m.status), "summary": plain(m.summary)}
        if name == "screen":
            q = params.pop("query", "day_gainers")
            res = yf.screen(q, **{k: int(v) for k, v in params.items() if k in ("count", "size", "offset")})
            if raw:
                return res
            return to_frame(pd.DataFrame((res or {}).get("quotes", [])))
        raise YahooError(name)

    def functions(self):
        return functions()

    # ---------------- rcstock helpers ----------------
    def prices(self, symbol, period="1y", interval="1d", start=None, end=None, indicators=False, exchange=None):
        """Clean OHLCV (dt, open, high, low, close, adj_close, volume) + optional indicators."""
        p = dict(symbol=symbol, interval=interval, auto_adjust=False, exchange=exchange)
        if start:
            p.update(start=start, end=end or pd.Timestamp.today().strftime("%Y-%m-%d"))
        else:
            p["period"] = period
        df = self.call("history", **p)
        if isinstance(indicators, str):
            indicators = indicators.lower() in ("1", "true", "yes")
        if indicators and len(df):
            df = add_indicators(df)
        return df

    def fundamentals(self, symbol, exchange=None):
        """Key ratios / valuation / growth / ownership from Yahoo info, as one flat dict."""
        info = self.call("info", symbol=symbol, exchange=exchange)
        out = {"symbol": ysym(symbol, exchange or self.exchange)}
        out.update({short: info.get(k) for k, short in FUNDAMENTALS.items()})
        if out.get("price") is None:
            out["price"] = info.get("regularMarketPrice")
        return out

    def compare(self, symbols, exchange=None):
        """fundamentals() for many symbols ('TCS,INFY' or list) -> one row per symbol."""
        rows = []
        for s in _list(symbols):
            try:
                rows.append(self.fundamentals(s, exchange))
            except YahooError as e:
                rows.append({"symbol": ysym(s, exchange or self.exchange), "error": str(e)})
            time.sleep(0.2)
        return pd.DataFrame(rows)

    def financials(self, symbol, statement="all", freq="yearly", exchange=None):
        """statement: income | balance | cashflow | all (merged); freq: yearly | quarterly | trailing.
        One row per period, snake_case line items."""
        names = {"income": "income_stmt", "balance": "balance_sheet", "cashflow": "cash_flow"}
        parts = names if statement == "all" else {statement: names[statement]}
        merged = None
        for key, fn in parts.items():
            f = freq if not (fn == "balance_sheet" and freq == "trailing") else "quarterly"
            df = self.call(fn, symbol=symbol, freq=f, exchange=exchange)
            if df.empty:
                continue
            merged = df if merged is None else merged.merge(df, on="period", how="outer", suffixes=("", f"_{key}"))
        if merged is None:
            return pd.DataFrame()
        merged.insert(0, "symbol", ysym(symbol, exchange or self.exchange))
        return merged.sort_values("period", ascending=False).reset_index(drop=True)

    def quotes(self, symbols, exchange=None):
        """Fast snapshot for many symbols: last, prev close, change %, day/52w range, market cap."""
        rows = []
        for s in _list(symbols):
            try:
                fi = self.call("fast_info", symbol=s, exchange=exchange)
                last, prev = fi.get("lastPrice"), fi.get("previousClose")
                rows.append({"symbol": ysym(s, exchange or self.exchange), "ltp": last, "pcls": prev,
                             "chg_pct": round((last / prev - 1) * 100, 2) if last and prev else None,
                             "open": fi.get("open"), "high": fi.get("dayHigh"), "low": fi.get("dayLow"),
                             "volume": fi.get("lastVolume"), "high_52w": fi.get("yearHigh"),
                             "low_52w": fi.get("yearLow"), "market_cap": fi.get("marketCap"),
                             "currency": fi.get("currency")})
            except YahooError as e:
                rows.append({"symbol": ysym(s, exchange or self.exchange), "error": str(e)})
        return pd.DataFrame(rows)

    def symbol(self, symbol, exchange=None):
        """Yahoo symbol for a name: 'RELIANCE' -> 'RELIANCE.NS'."""
        return ysym(symbol, exchange or self.exchange)


def json_records(df):
    import json
    return json.loads(df.to_json(orient="records", date_format="iso")) if isinstance(df, pd.DataFrame) else df


def _make_method(fname):
    def method(self, raw=False, **params):
        return self.call(fname, raw=raw, **params)
    method.__name__ = fname
    method.__doc__ = f"{FUNCTIONS[fname][2]}  [yfinance: {FUNCTIONS[fname][0]}]"
    return method


for _fname in FUNCTIONS:
    if not hasattr(SrvYahoo, _fname):
        setattr(SrvYahoo, _fname, _make_method(_fname))


# --------------------------------------------------------------------------- remote client + API hooks
class YahooClient(BrokerClient):
    """Same method names as SrvYahoo over api_yahoo.py.   YahooClient("http://127.0.0.1:5058")"""

    def __init__(self, base_url, profile="yahoo", token=None, timeout=120):
        super().__init__(base_url, BROKER, profile, token, timeout)


SERVICE = SrvYahoo
HELPERS = {"prices": "read", "fundamentals": "read", "compare": "read", "financials": "read",
           "quotes": "read", "symbol": "read"}
Error, SessionError, TradingDisabled = YahooError, YahooSessionError, YahooTradingDisabled


if __name__ == "__main__":
    import sys
    y = SrvYahoo()
    sym = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE"
    t0 = time.time()
    print(y.quotes([sym, "NIFTY"]))
    print(pd.Series(y.fundamentals(sym)).to_string())
    print(y.prices(sym, period="3mo", indicators=True).tail())
    print(y.financials(sym, "income").iloc[:, :8])
    print(f"done in {time.time() - t0:.1f}s")
