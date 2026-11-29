"""Broker-independent data provider interface.

Every provider returns data in these standard shapes, so nothing outside
providers/ ever sees broker field names.

list_instruments(exchanges) -> DataFrame columns:
    provider_token, provider_symbol, provider_exchange, symbol, sec_type ('EQ'|'INDEX'), name
get_daily(token, from_date, to_date) -> DataFrame columns:
    trade_date (date), open, high, low, close, volume
"""
from abc import ABC, abstractmethod
from datetime import timedelta

import pandas as pd

INSTRUMENT_COLS = ["provider_token", "provider_symbol", "provider_exchange", "symbol", "sec_type", "name"]
DAILY_COLS = ["trade_date", "open", "high", "low", "close", "volume"]


class AuthError(RuntimeError):
    """Provider session missing/expired - user must log in again."""


class MarketDataProvider(ABC):
    code = "base"
    name = "Base provider"
    adjusts_corp_actions = True     # history comes back split/bonus adjusted
    max_days_per_request = 2000

    def connect(self):
        """Open / validate the session. Raise AuthError if login is needed."""

    def login(self):
        """Interactive login (only for providers that need it)."""
        print(f"{self.code}: no login needed")

    @abstractmethod
    def list_instruments(self, exchanges=("NSE",)) -> pd.DataFrame:
        """Equities of these exchanges (NSE / BSE) + NSE indices, in INSTRUMENT_COLS."""

    def list_exchange_equities(self, exchange):
        """All equities of one exchange as columns symbol, name, scrip_code (used when the exchange's own
        list can't be downloaded). None = not supported."""
        return None

    def list_fno(self):
        """Stocks with futures & options: DataFrame symbol (NSE symbol of the underlying), lot_size.
        None = not supported (NSE's lot-size file is used instead)."""
        return None
    def list_indices(self, exchanges=("NSE", "BSE")) -> pd.DataFrame:
        """Every index the provider has on these exchanges (INSTRUMENT_COLS, sec_type INDEX)."""
        df = self.list_instruments(list(exchanges))
        return df[df["sec_type"] == "INDEX"].reset_index(drop=True)


    @abstractmethod
    def _get_daily_chunk(self, token, from_date, to_date) -> pd.DataFrame: ...

    def get_daily(self, token, from_date, to_date) -> pd.DataFrame:
        """Fetch any date range, split into provider-sized chunks."""
        parts, start = [], from_date
        while start <= to_date:
            end = min(start + timedelta(days=self.max_days_per_request - 1), to_date)
            df = self._get_daily_chunk(token, start, end)
            if df is not None and len(df):
                parts.append(df)
            start = end + timedelta(days=1)
        if not parts:
            return pd.DataFrame(columns=DAILY_COLS)
        out = pd.concat(parts, ignore_index=True)[DAILY_COLS]
        out["trade_date"] = pd.to_datetime(out["trade_date"]).dt.date
        return out.drop_duplicates("trade_date", keep="last").sort_values("trade_date").reset_index(drop=True)


def get_provider(code):
    code = (code or "").lower()
    if code == "zerodha":
        from providers.zerodha import ZerodhaProvider
        return ZerodhaProvider()
    if code == "fake":
        from providers.fake import FakeProvider
        return FakeProvider()
    raise ValueError(f"Unknown provider '{code}'. Available: zerodha, fake")
