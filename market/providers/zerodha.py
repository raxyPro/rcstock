"""Zerodha Kite Connect provider - a thin adapter over the shared broker library rcstock/libs/srvZerodha.py.

Keys, login and the daily session all live in libs (broker.config profile, libs/.env, broker_session.json).
Market never logs in itself: log in once a day from the libs folder and every rcstock tool uses that session:
    cd rcstock\\libs
    login.bat zerodha-rax
Needs the paid Kite Connect plan (historical data). The session expires at about 6 AM every day.
Settings: ZERODHA_PROFILE (default zerodha-rax), RCSTOCK_LIBS (default ..\\libs).
"""
import sys
import time

import pandas as pd

import settings
from providers.base import AuthError, MarketDataProvider, INSTRUMENT_COLS

HIST_MIN_INTERVAL = 0.35     # Kite historical API: 3 requests / second


def login_hint():
    return f"log in from the libs folder:  login.bat {settings.ZERODHA_PROFILE}   (in {settings.LIBS_DIR})"


def libs():
    """The libs srvZerodha module (adds rcstock/libs to the import path once)."""
    d = str(settings.LIBS_DIR)
    if not (settings.LIBS_DIR / "srvZerodha.py").exists():
        raise AuthError(f"Broker library not found: {settings.LIBS_DIR}\\srvZerodha.py "
                           "(set RCSTOCK_LIBS in market/.env to the rcstock\\libs folder)")
    if d not in sys.path:
        sys.path.append(d)                # appended: market's own modules (settings, db, ...) keep priority
    try:
        import srvZerodha
    except ImportError as e:
        raise AuthError(f"Could not load libs\\srvZerodha.py: {e} (python -m pip install kiteconnect)") from e
    return srvZerodha


def client(profile=None):
    """SrvZerodha for the market profile, with a live session. Raises AuthError when a login is needed."""
    z = libs()
    profile = profile or settings.ZERODHA_PROFILE
    try:
        srv = z.SrvZerodha(profile)
        srv.kite                              # raises SessionError if there is no valid session
    except z.SessionError as e:
        raise AuthError(f"No Kite session for '{profile}' (expires 6 AM daily) - {login_hint()}") from e
    except Exception as e:                    # bad profile name, missing keys ...
        if type(e).__name__ == "BrokerConfigError" or isinstance(e, z.Error):
            raise AuthError(f"Zerodha profile '{profile}': {e}") from e
        raise
    return srv


class ZerodhaProvider(MarketDataProvider):
    code = "zerodha"
    name = "Zerodha Kite Connect"
    adjusts_corp_actions = True       # Kite adjusts history for splits, bonus, rights, spin-offs
    max_days_per_request = 2000       # Kite limit for 'day' candles

    def __init__(self):
        self.srv = None
        self._last_call = 0.0

    # ---------------- session ----------------
    def connect(self):
        if self.srv:
            return
        srv = client()
        try:
            srv.user_profile()
        except Exception as e:
            if "Session" in type(e).__name__ or "token" in str(e).lower():
                raise AuthError(f"Kite session expired - {login_hint()}") from e
            raise
        self.srv = srv

    # ---------------- data ----------------
    def _instruments(self, exchange):
        self.connect()
        return self.srv.instrument_master(exchange)      # cached once a day in libs/.cache

    def list_instruments(self, exchanges=("NSE",)):
        parts = []
        for ex in exchanges:
            df = self._instruments(ex)
            eq = df[(df["segment"] == ex) & (df["instrument_type"] == "EQ")].copy()
            eq["sec_type"] = "EQ"
            parts.append(eq)
            if True:                                         # NSE and BSE index lists
                idx = df[df["segment"] == "INDICES"].copy()
                idx["sec_type"] = "INDEX"
                parts.append(idx)
        out = pd.concat(parts, ignore_index=True)
        out = out.rename(columns={"instrument_token": "provider_token", "tradingsymbol": "provider_symbol",
                                  "exchange": "provider_exchange"})
        out["symbol"] = out["provider_symbol"].astype(str)
        out["provider_token"] = out["provider_token"].astype("int64").astype(str)
        out["name"] = out["name"].fillna(out["provider_symbol"])
        return out[INSTRUMENT_COLS]

    def list_exchange_equities(self, exchange):
        df = self._instruments(exchange)
        eq = df[(df["segment"] == exchange) & (df["instrument_type"] == "EQ")]
        return pd.DataFrame({"symbol": eq["tradingsymbol"].astype(str), "name": eq["name"].fillna(eq["tradingsymbol"]),
                             "scrip_code": eq["exchange_token"].astype("int64").astype(str)})

    def list_fno(self):
        df = self._instruments("NFO")
        fut = df[(df["segment"] == "NFO-FUT") & (df["instrument_type"] == "FUT")].copy()
        fut["expiry"] = fut["expiry"].astype(str).str[:10]
        near = fut.sort_values("expiry").groupby("name", as_index=False).first()   # nearest expiry per underlying
        return pd.DataFrame({"symbol": near["name"].astype(str).str.strip(), "lot_size": near["lot_size"].astype(int)})

    def _throttle(self):
        wait = HIST_MIN_INTERVAL - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.time()

    def _get_daily_chunk(self, token, from_date, to_date):
        self.connect()
        z = libs()
        for attempt in range(4):
            self._throttle()
            try:
                rows = self.srv.historical(raw=True, instrument_token=int(token), from_date=from_date,
                                           to_date=to_date, interval="day")
                break
            except z.SessionError as e:
                raise AuthError(f"Kite session expired - {login_hint()}") from e
            except Exception as e:
                msg = f"{type(e).__name__} {e}".lower()
                if attempt < 3 and ("network" in msg or "many requests" in msg or "timed out" in msg):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
        df = pd.DataFrame(rows)
        if df.empty:
            return df
        df = df.rename(columns={"date": "trade_date"})
        return df[["trade_date", "open", "high", "low", "close", "volume"]]
