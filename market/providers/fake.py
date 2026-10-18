"""Offline test provider: deterministic random-walk prices, no broker needed.

Use it to try the whole pipeline before your Kite subscription is active:
    set PROVIDER=fake in market/.env  (and OFFLINE=1 with constituent CSVs in data/index_csv)

Simulate a 1:1 bonus (history before the date halves) with
    FAKE_BONUS=SYMBOL:YYYY-MM-DD:2
"""
import hashlib
import os
from datetime import date

import numpy as np
import pandas as pd

from providers.base import MarketDataProvider, INSTRUMENT_COLS
import settings


class FakeProvider(MarketDataProvider):
    code = "fake"
    name = "Offline test generator"
    adjusts_corp_actions = True
    max_days_per_request = 2000

    def list_instruments(self):
        """Every symbol in the local constituent CSVs + every index in indices.csv."""
        syms = set()
        for f in settings.INDEX_CSV_DIR.glob("*.csv"):
            try:
                syms |= set(pd.read_csv(f)["Symbol"].astype(str).str.strip())
            except Exception:
                pass
        idx = pd.read_csv(settings.INDICES_FILE)
        rows = [dict(provider_token=f"F{s}", provider_symbol=s, provider_exchange="NSE", symbol=s,
                     sec_type="EQ", name=s) for s in sorted(syms)]
        for _, r in idx.iterrows():
            ks = str(r.get("zerodha_symbol") or r["name"]).upper()
            rows.append(dict(provider_token=f"I{r['code']}", provider_symbol=ks, provider_exchange="NSE",
                             symbol=ks, sec_type="INDEX", name=r["name"]))
        return pd.DataFrame(rows, columns=INSTRUMENT_COLS)

    def _series(self, token):
        seed = int(hashlib.md5(token.encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        days = pd.bdate_range("2015-01-01", date.today())
        rets = rng.normal(0.0005, 0.018, len(days))
        close = 100 * np.exp(np.cumsum(rets)) * (1 + seed % 50)
        df = pd.DataFrame({"trade_date": days.date, "close": close})
        df["open"] = df["close"].shift(1).fillna(df["close"]) * (1 + rng.normal(0, 0.004, len(df)))
        df["high"] = df[["open", "close"]].max(axis=1) * 1.01
        df["low"] = df[["open", "close"]].min(axis=1) * 0.99
        df["volume"] = rng.integers(10_000, 2_000_000, len(df))
        bonus = os.environ.get("FAKE_BONUS", "")
        for spec in filter(None, bonus.split(",")):
            sym, d, ratio = spec.split(":")
            if token == f"F{sym}":
                mask = df["trade_date"] < date.fromisoformat(d)
                for c in ("open", "high", "low", "close"):
                    df.loc[mask, c] = df.loc[mask, c] / float(ratio)
                df.loc[mask, "volume"] = df.loc[mask, "volume"] * float(ratio)
        return df

    def _get_daily_chunk(self, token, from_date, to_date):
        df = self._series(str(token))
        df = df[(df["trade_date"] >= from_date) & (df["trade_date"] <= to_date)]
        return df[["trade_date", "open", "high", "low", "close", "volume"]].round(2)
