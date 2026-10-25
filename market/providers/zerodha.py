"""Zerodha Kite Connect provider.

Needs the paid Kite Connect plan (historical data). The access token expires
every morning: run  `market login`  once a day before the jobs.
"""
import json
import time
import webbrowser
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import pandas as pd

import settings
from providers.base import AuthError, MarketDataProvider, INSTRUMENT_COLS

HIST_MIN_INTERVAL = 0.35     # Kite historical API: 3 requests / second


class ZerodhaProvider(MarketDataProvider):
    code = "zerodha"
    name = "Zerodha Kite Connect"
    adjusts_corp_actions = True       # Kite adjusts history for splits, bonus, rights, spin-offs
    max_days_per_request = 2000       # Kite limit for 'day' candles

    def __init__(self):
        self.kite = None
        self._last_call = 0.0

    # ---------------- session ----------------
    def _new_kite(self):
        try:
            from kiteconnect import KiteConnect
        except ImportError as e:
            raise RuntimeError("kiteconnect not installed: python -m pip install kiteconnect") from e
        if not settings.KITE_API_KEY:
            raise AuthError("KITE_API_KEY missing in market/.env")
        return KiteConnect(api_key=settings.KITE_API_KEY)

    def login(self):
        kite = self._new_kite()
        if not settings.KITE_API_SECRET:
            raise AuthError("KITE_API_SECRET missing in market/.env")
        url = kite.login_url()
        print("\n1) Log in to Zerodha in the browser window that opens (or open this URL):\n   " + url)
        print("2) After login you are redirected to your app's redirect URL.")
        print("   Copy that FULL address from the browser bar (it contains request_token=...).\n")
        try:
            webbrowser.open(url)
        except Exception:
            pass
        raw = input("Paste redirect URL or request_token: ").strip()
        token = parse_qs(urlparse(raw).query).get("request_token", [raw])[0].strip()
        data = kite.generate_session(token, api_secret=settings.KITE_API_SECRET)
        settings.KITE_TOKEN_FILE.write_text(json.dumps({
            "access_token": data["access_token"],
            "user_id": data.get("user_id"),
            "login_time": datetime.now().isoformat(timespec="seconds"),
        }), encoding="utf-8")
        print(f"Logged in as {data.get('user_id')}. Session saved; valid until ~6 AM tomorrow.")

    def connect(self):
        if self.kite:
            return
        if not settings.KITE_TOKEN_FILE.exists():
            raise AuthError("No Kite session - run:  market login")
        tok = json.loads(settings.KITE_TOKEN_FILE.read_text(encoding="utf-8"))
        kite = self._new_kite()
        kite.set_access_token(tok["access_token"])
        try:
            kite.profile()
        except Exception as e:
            if "Token" in type(e).__name__ or "token" in str(e).lower():
                raise AuthError("Kite session expired - run:  market login") from e
            raise
        self.kite = kite

    # ---------------- data ----------------
    def _instruments(self, exchange):
        self.connect()
        return pd.DataFrame(self.kite.instruments(exchange))

    def list_instruments(self, exchanges=("NSE",)):
        parts = []
        for ex in exchanges:
            df = self._instruments(ex)
            eq = df[(df["segment"] == ex) & (df["instrument_type"] == "EQ")].copy()
            eq["sec_type"] = "EQ"
            parts.append(eq)
            if ex == "NSE":
                idx = df[df["segment"] == "INDICES"].copy()
                idx["sec_type"] = "INDEX"
                parts.append(idx)
        out = pd.concat(parts, ignore_index=True)
        out = out.rename(columns={"instrument_token": "provider_token", "tradingsymbol": "provider_symbol",
                                  "exchange": "provider_exchange"})
        out["symbol"] = out["provider_symbol"]
        out["provider_token"] = out["provider_token"].astype(str)
        out["name"] = out["name"].fillna(out["provider_symbol"])
        return out[INSTRUMENT_COLS]

    def list_exchange_equities(self, exchange):
        df = self._instruments(exchange)
        eq = df[(df["segment"] == exchange) & (df["instrument_type"] == "EQ")]
        return pd.DataFrame({"symbol": eq["tradingsymbol"], "name": eq["name"].fillna(eq["tradingsymbol"]),
                             "scrip_code": eq["exchange_token"].astype(str)})

    def list_fno(self):
        df = self._instruments("NFO")
        fut = df[(df["segment"] == "NFO-FUT") & (df["instrument_type"] == "FUT")].sort_values("expiry")
        near = fut.groupby("name", as_index=False).first()          # nearest expiry per underlying
        return pd.DataFrame({"symbol": near["name"].astype(str).str.strip(), "lot_size": near["lot_size"]})

    def _throttle(self):
        wait = HIST_MIN_INTERVAL - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.time()

    def _get_daily_chunk(self, token, from_date, to_date):
        self.connect()
        for attempt in range(4):
            self._throttle()
            try:
                rows = self.kite.historical_data(int(token), from_date, to_date, "day")
                break
            except Exception as e:
                name, msg = type(e).__name__, str(e)
                if "Token" in name:
                    raise AuthError("Kite session expired - run:  market login") from e
                if attempt < 3 and ("Network" in name or "many requests" in msg.lower() or "timed out" in msg.lower()):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
        df = pd.DataFrame(rows)
        if df.empty:
            return df
        df = df.rename(columns={"date": "trade_date"})
        return df[["trade_date", "open", "high", "low", "close", "volume"]]
