"""
EOD F&O data for the calendar backtester.

Source: NSE F&O bhavcopy in stockdata.tblfo (FO_DB_NAME in trade\\.env), loaded by
Agent\\ingest\\eod_nse.py. tblfo columns used:

    dt      trade date              (TradDt)
    sym     symbol                  (TckrSymb)
    opt     CE / PE, 'XX' = future  (OptnTp)
    expdt   expiry                  (XpryDt)
    stk     strike, 0 for futures   (StrkPric)
    cls     close                   (ClsPric)
    stlcls  settlement price        (SttlmPric)
    oi      open interest           (OpnIntrst)
    tvol    traded volume           (TtlTradgVol)
    cash    underlying price        (UndrlygPric)
    lot     lot size                (NewBrdLotQty)

load_fo() returns one row per contract per day with the columns
    date, symbol, instrument (FUT/OPT), expiry, strike, opt_type, close, settle, oi, volume,
    underlying, lot
Only monthly expiries (the ones that have a futures contract) are loaded.
"""
from __future__ import annotations

import bisect
import datetime as dt
import math
import pickle
import random
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TRADE = HERE.parents[1] / "trade"     # rcstock\trade: .env, tdef\db.py
CACHE_DIR = HERE / "cache"

COLS = ["date", "symbol", "instrument", "expiry", "strike", "opt_type", "close", "settle",
        "oi", "volume", "underlying", "lot"]


# ------------------------------------------------------------------ database
def _connect():
    """mysql-connector connection to the F&O database, using trade\\.env (same rules as tdef/db.py)."""
    import sys
    if str(TRADE) not in sys.path:
        sys.path.append(str(TRADE))       # appended: keeps the stdlib ahead of trade\
    from tdef.db import db_config, setting
    import mysql.connector

    cfg = db_config()
    cfg["database"] = setting("FO_DB_NAME", "stockdata")
    try:
        return mysql.connector.connect(**cfg, connection_timeout=15)
    except mysql.connector.Error as e:
        if getattr(e, "errno", None) in (1273, 1115) or "collation" in str(e).lower():   # MariaDB 10.4
            return mysql.connector.connect(**cfg, connection_timeout=15, collation="utf8mb4_general_ci")
        raise


def _query(cn, sql, params):
    cur = cn.cursor()
    cur.execute(sql, params)
    cols = [c[0] for c in cur.description]
    rows = cur.fetchall()
    cur.close()
    return pd.DataFrame(rows, columns=cols)


def load_fo(symbol: str = "NIFTY", start: str = "2026-01-01", end: str = "", *,
            use_cache: bool = True, refresh: bool = False, log=print) -> pd.DataFrame:
    """Monthly futures + options of one symbol from tblfo, one row per contract per day."""
    end = end or dt.date.today().isoformat()
    CACHE_DIR.mkdir(exist_ok=True)
    cfile = CACHE_DIR / f"{symbol}_{start}_{end}.pkl"
    if use_cache and not refresh and cfile.exists():
        log(f"data: cache {cfile.name}")
        return pd.read_pickle(cfile)

    cn = _connect()
    try:
        fx = _query(cn, """SELECT DISTINCT expdt FROM tblfo
                           WHERE sym = %s AND opt = 'XX' AND dt BETWEEN %s AND %s""", (symbol, start, end))
        exps = sorted(pd.to_datetime(fx["expdt"]).dt.date.unique())
        if not exps:
            raise SystemExit(f"No {symbol} futures in tblfo between {start} and {end}")
        log(f"data: {symbol} monthly expiries {exps[0]} .. {exps[-1]} ({len(exps)})")
        ph = ",".join(["%s"] * len(exps))
        raw = _query(cn, f"""SELECT dt, sym, opt, expdt, stk, cls, stlcls, oi, tvol, cash, lot
                             FROM tblfo
                             WHERE sym = %s AND dt BETWEEN %s AND %s AND expdt IN ({ph})""",
                     (symbol, start, end, *[e.isoformat() for e in exps]))
    finally:
        cn.close()
    df = normalise(raw)
    log(f"data: {len(df):,} rows, {df['date'].nunique()} trading days")
    if use_cache:
        df.to_pickle(cfile)
    return df


def normalise(raw: pd.DataFrame) -> pd.DataFrame:
    """tblfo column names -> loader column names, types cleaned."""
    df = pd.DataFrame({
        "date": pd.to_datetime(raw["dt"]).dt.date,
        "symbol": raw["sym"].astype(str),
        "instrument": np.where(raw["opt"].isin(["CE", "PE"]), "OPT", "FUT"),
        "expiry": pd.to_datetime(raw["expdt"]).dt.date,
        "strike": pd.to_numeric(raw["stk"], errors="coerce").fillna(0.0).astype(float),
        "opt_type": raw["opt"].where(raw["opt"].isin(["CE", "PE"]), None),
        "close": pd.to_numeric(raw["cls"], errors="coerce").astype(float),
        "settle": pd.to_numeric(raw["stlcls"], errors="coerce").astype(float),
        "oi": pd.to_numeric(raw["oi"], errors="coerce").fillna(0).astype(float),
        "volume": pd.to_numeric(raw["tvol"], errors="coerce").fillna(0).astype(float),
        "underlying": pd.to_numeric(raw["cash"], errors="coerce").astype(float),
        "lot": pd.to_numeric(raw["lot"], errors="coerce").astype(float),
    })
    return df[COLS].sort_values(["date", "instrument", "expiry", "opt_type", "strike"], na_position="first") \
        .reset_index(drop=True)


# ------------------------------------------------------------------ fast lookups
class Market:
    """Day-indexed lookups over the loaded frame."""

    def __init__(self, df: pd.DataFrame, price_field: str = "settle", lot_fallback: int = 65):
        self.df = df
        self.days: list[dt.date] = sorted(df["date"].unique())
        other = "close" if price_field == "settle" else "settle"
        px = df[price_field].where(df[price_field] > 0, df[other])
        df = df.assign(px=px)

        fut = df[df["instrument"] == "FUT"]
        self.fut = {(r.date, r.expiry): r.px for r in fut.itertuples() if r.px and r.px > 0}
        self.fut_exps: dict[dt.date, list[dt.date]] = {}
        for d, g in fut.groupby("date"):
            self.fut_exps[d] = sorted(e for e in g["expiry"].unique() if e > d)
        lots = fut.dropna(subset=["lot"]).groupby("date")["lot"].max()
        self.lot = {d: int(v) for d, v in lots.items() if v and v > 0}
        self.lot_fallback = lot_fallback

        und = df.dropna(subset=["underlying"]).groupby("date")["underlying"].median()
        self.underlying = {d: float(v) for d, v in und.items() if v > 0}

        opt = df[df["instrument"] == "OPT"]
        self.opt = {(r.date, r.expiry, float(r.strike), r.opt_type): (r.px, r.oi, r.volume)
                    for r in opt.itertuples()}
        self.strikes: dict[tuple, list[float]] = {}
        for (d, e), g in opt.groupby(["date", "expiry"]):
            self.strikes[(d, e)] = sorted(g["strike"].unique().astype(float))

    # ---------------------------------------------------------- helpers
    def lot_size(self, d) -> int:
        return self.lot.get(d, self.lot_fallback)

    def option(self, d, e, k, t):
        """(price, oi, volume) or None."""
        v = self.opt.get((d, e, float(k), t))
        if v is None or not (v[0] and v[0] > 0) or (isinstance(v[0], float) and math.isnan(v[0])):
            return None
        return v

    def strike_step(self, d, e, around: float) -> float:
        ks = self.strikes.get((d, e)) or []
        if len(ks) < 3:
            return 50.0
        i = bisect.bisect_left(ks, around)
        near = ks[max(0, i - 6): i + 6]
        diffs = np.diff(near)
        diffs = diffs[diffs > 0]
        return float(pd.Series(diffs).mode().min()) if len(diffs) else 50.0

    def trading_days_between(self, d, e) -> int:
        """Trading days x with d < x <= e (weekdays used past the end of the data)."""
        i = bisect.bisect_right(self.days, d)
        j = bisect.bisect_right(self.days, e)
        n = j - i
        last = self.days[-1]
        if e > last:
            n += int(np.busday_count(last + dt.timedelta(days=1), e + dt.timedelta(days=1)))
        return n

    def exit_date(self, near_exp, n_before: int) -> dt.date:
        """The trading day n_before trading days ahead of the near expiry."""
        j = bisect.bisect_right(self.days, near_exp) - 1
        if j >= 0 and self.days[j] == near_exp and j - n_before >= 0:
            return self.days[j - n_before]
        return np.busday_offset(np.datetime64(near_exp), -n_before, roll="backward").astype(dt.date)


# ------------------------------------------------------------------ synthetic data (offline self-test)
def synthetic(symbol="NIFTY", start="2026-01-01", end="2026-10-31", seed=7) -> pd.DataFrame:
    """A fake year of monthly futures + options priced with Black-76 - to test the code without the DB."""
    import black76 as b76
    rng = random.Random(seed)
    days = [d.date() for d in pd.bdate_range(start, end)]
    first = dt.date.fromisoformat(start)

    def last_tuesday(y, m):
        nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
        d = nxt - dt.timedelta(days=1)
        while d.weekday() != 1:
            d -= dt.timedelta(days=1)
        return d

    exps = []
    y, m = first.year, first.month
    for _ in range(16):
        exps.append(last_tuesday(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    S, vol, rows = 26000.0, 0.13, []
    for d in days:
        vol = min(0.30, max(0.08, vol + rng.gauss(0, 0.004) + 0.02 * (0.13 - vol)))
        S *= math.exp(rng.gauss(0, vol / math.sqrt(252)))
        live = [e for e in exps if e >= d][:3]
        for i, e in enumerate(live):
            T = max((e - d).days, 0.5) / 365
            F = S * math.exp(0.065 * T)
            rows.append((d, symbol, "XX", e, 0, F, F, 1e7, 1e6, S, 65))
            atm = round(F / 50) * 50
            for k in np.arange(atm - 1000, atm + 1001, 50):
                for t in ("CE", "PE"):
                    iv = vol * (1.04 - 0.02 * i) * (1 + 0.15 * abs(math.log(k / F)) * 10)
                    p = round(b76.price(F, k, T, 0.065, iv, t), 2)
                    if p < 0.05:
                        continue
                    oi = 2e5 * math.exp(-abs(k - F) / 600) / (1 + i)
                    rows.append((d, symbol, t, e, float(k), p, p, oi, oi / 3, S, 65))
    raw = pd.DataFrame(rows, columns=["dt", "sym", "opt", "expdt", "stk", "cls", "stlcls", "oi", "tvol",
                                      "cash", "lot"])
    return normalise(raw)
