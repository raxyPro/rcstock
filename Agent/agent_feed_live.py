#this is to get live data from ic_breesze
import ast
import os
import mysql.connector
from datetime import datetime, timezone
import srv_trade as st
import pandas as pd
import agent_config as ac
import agent_sql as asql
conn = asql.conn

agent_mode="Live" #Live or EOD , Live means during market hours where each to fetch data and eod data to fetch for the day and kept in offline files
SET_KEY = False
if  SET_KEY:
    st.setBreezeKey('54660466')  # 09-Feb-25

def get_live_cash_data(live_data: bool = False, perd: str="1d",intv: str = "1m"):
    import os
    import pandas as pd
    save_to_csv  = False
    ticker = "^NSEI"
    csv_path = ac.temp_dir + f"nifty_{intv}.csv"
    #print(csv_path)

    if live_data:
        import yfinance as yf

        data = yf.download(
            tickers=ticker,
            period=f"{perd}",
            interval=intv,
            group_by="column",
            auto_adjust=False,
            progress=False,
            threads=True,
        )

        # yfinance sometimes returns MultiIndex columns (e.g., ('Close','^NSEI'))
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
            data.columns.name = None

        data = data.reset_index()

        # Normalize datetime column name
        if "Datetime" not in data.columns:
            if "Date" in data.columns:
                data = data.rename(columns={"Date": "Datetime"})
            elif "index" in data.columns:
                data = data.rename(columns={"index": "Datetime"})

        # Save a clean CSV for offline use
        if save_to_csv:
            print(csv_path)
            data.to_csv(csv_path, index=False)

    else:
        if not os.path.exists(csv_path):
            raise FileNotFoundError(
                f"CSV not found at '{csv_path}'. Run with live_data=True once to create it."
            )
        data = pd.read_csv(csv_path)

    # ---- Post-load cleanup (works for both paths) ----

    # Remove junk header rows if a MultiIndex CSV got saved badly
    first_col = data.columns[0]
    if first_col in ("Price", "Close", "High", "Low", "Open", "Volume"):
        data = data.iloc[2:].reset_index(drop=True)

    # Fix unnamed index column saved by pandas
    if "Unnamed: 0" in data.columns and "Datetime" not in data.columns:
        data = data.rename(columns={"Unnamed: 0": "Datetime"})

    # If first column is some index-like column, rename it to Datetime
    first_col = data.columns[0]
    if first_col in ("Ticker", "Date", "index", "Price") and "Datetime" not in data.columns:
        data = data.rename(columns={first_col: "Datetime"})

    # Parse and normalize time (IST, tz-naive)
    if "Datetime" in data.columns:
        dt = pd.to_datetime(data["Datetime"], errors="coerce", utc=True)
        try:
            dt = dt.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        except TypeError:
            dt = dt.dt.tz_localize("UTC").dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

        data["Datetime"] = dt
        data = data.dropna(subset=["Datetime"])

    # Ensure numeric columns are numeric
    for col in ("Open", "High", "Low", "Close", "Volume"):
        if col in data.columns:
            data[col] = pd.to_numeric(data[col], errors="coerce")

    # Sort by time
    if "Datetime" in data.columns:
        data = data.sort_values("Datetime").reset_index(drop=True)

    # Add interval column
    data["intv"] = intv

    # Rename columns to desired schema
    rename_map = {
        "Datetime": "dt",
        "Open": "opn",
        "High": "hgh",
        "Low": "low",
        "Close": "cls",
        "Volume": "vol",
    }
    data = data.rename(columns=rename_map)

    # Keep ONLY the required columns (drop Adj Close or anything else)
    required = ["dt", "intv", "opn", "hgh", "low", "cls", "vol"]
    missing = [c for c in required if c not in data.columns]
    if missing:
        raise ValueError(f"Missing required columns from data: {missing}. Got: {list(data.columns)}")

    data = data[required]

    # Add serial number
    data.insert(0, "sno", range(1, len(data) + 1))

    # Final strict order
    data = data[["sno", "dt", "intv", "opn", "hgh", "low", "cls", "vol"]]
    #print(data.head(20))
    return data


def save_live_cash_to_db(df, sym="^NSEI", source="yahoo", table="live_cash"):
    import pandas as pd

    if df.empty:
        print("save_live_cash_to_db: no rows to save")
        return

    d = df.copy()

    # Ensure dt is datetime
    if "dt" not in d.columns:
        raise ValueError("save_live_cash_to_db: missing dt column")
    if not pd.api.types.is_datetime64_any_dtype(d["dt"]):
        d["dt"] = pd.to_datetime(d["dt"], errors="coerce")
    d = d.dropna(subset=["dt"])

    # Build DB frame
    fetch_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    d["sym"] = sym
    d["source"] = source
    d["fetch_ts"] = fetch_ts
    d["calc_data"] = None
    d["tm"] = d["dt"].dt.time
    d["dt"] = d["dt"].dt.date

    cols = ["sym", "intv", "dt", "tm", "opn", "hgh", "low", "cls", "vol", "calc_data", "source", "fetch_ts"]
    missing = [c for c in cols if c not in d.columns]
    if missing:
        raise ValueError(f"save_live_cash_to_db: missing columns {missing}. Got {list(d.columns)}")

    d = d[cols].copy()
    d = d.astype(object).where(pd.notna(d), None)

    # Insert only delta rows using INSERT IGNORE (requires UNIQUE key on sym,intv,dt,tm)
    if hasattr(conn, "dialect"):
        raw = conn.raw_connection()
        try:
            cur = raw.cursor()
            insert_sql = f"""
                INSERT IGNORE INTO {table}
                (sym, intv, dt, tm, opn, hgh, low, cls, vol, calc_data, source, fetch_ts)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cur.executemany(
                insert_sql,
                d[cols].itertuples(index=False, name=None),
            )
            raw.commit()
            print(f"Saved {cur.rowcount} delta rows to MySQL table {table} (duplicates ignored)")
        finally:
            try:
                cur.close()
            except Exception:
                pass
            raw.close()
        return

    # mysql.connector path
    cur = conn.cursor()
    insert_sql = f"""
        INSERT IGNORE INTO {table}
        (sym, intv, dt, tm, opn, hgh, low, cls, vol, calc_data, source, fetch_ts)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    cur.executemany(
        insert_sql,
        d[cols].itertuples(index=False, name=None),
    )
    conn.commit()
    rowcount = cur.rowcount
    cur.close()
    print(f"Saved {rowcount} delta rows to MySQL table {table} (duplicates ignored)")


def save_scan_calc_to_db(df_scan, sym="^NSEI", table="live_cash"):
    import pandas as pd
    import json
    try:
        from sqlalchemy import text
    except Exception:
        text = None

    if df_scan.empty:
        print("save_scan_calc_to_db: no rows to save")
        return

    d = df_scan.copy()

    # Ensure dt is datetime
    if "dt" not in d.columns:
        raise ValueError("save_scan_calc_to_db: missing dt column")
    if not pd.api.types.is_datetime64_any_dtype(d["dt"]):
        d["dt"] = pd.to_datetime(d["dt"], errors="coerce")
    d = d.dropna(subset=["dt"])

    # Base columns to exclude from calc_data
    base_cols = ["sno", "dt", "intv", "opn", "hgh", "low", "cls", "vol"]
    calc_cols = [c for c in d.columns if c not in base_cols]

    if not calc_cols:
        print("save_scan_calc_to_db: no calc columns found")
        return

    def _row_to_json(r):
        obj = {}
        for k, v in r.items():
            if pd.isna(v):
                obj[k] = None
            else:
                obj[k] = v
        # Ensure valid JSON (no NaN/Infinity)
        return json.dumps(obj, default=str, allow_nan=False)

    d["calc_data"] = d[calc_cols].apply(_row_to_json, axis=1)

    d["tm"] = d["dt"].dt.time
    d["dt"] = d["dt"].dt.date

    update_cols = ["calc_data"]
    key_cols = ["sym", "intv", "dt", "tm"]

    d["sym"] = sym
    d = d[key_cols + update_cols].copy()
    d = d.astype(object).where(pd.notna(d), None)

    # SQLAlchemy engine path
    if hasattr(conn, "dialect"):
        # Use executemany UPDATE for portability
        sql = f"""
            UPDATE {table}
            SET calc_data = :calc_data
            WHERE sym = :sym AND intv = :intv AND dt = :dt AND tm = :tm
        """
        with conn.begin() as cxn:
            stmt = text(sql) if text is not None else sql
            cxn.execute(stmt, d.to_dict(orient="records"))
        print(f"Updated calc_data for {len(d)} rows in {table}")
        return

    # mysql.connector path
    cur = conn.cursor()
    update_sql = f"""
        UPDATE {table}
        SET calc_data = %s
        WHERE sym = %s AND intv = %s AND dt = %s AND tm = %s
    """
    cur.executemany(
        update_sql,
        d[["calc_data", "sym", "intv", "dt", "tm"]].itertuples(index=False, name=None),
    )
    conn.commit()
    cur.close()
    print(f"Updated calc_data for {len(d)} rows in {table}")



def scan_live_data(df):
    import numpy as np
    import pandas as pd

    required = ["sno", "dt", "intv", "opn", "hgh", "low", "cls", "vol"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"scan_live_data: missing columns {missing}. Got {list(df.columns)}")

    d = df.copy()

    # dt
    if not np.issubdtype(d["dt"].dtype, np.datetime64):
        d["dt"] = pd.to_datetime(d["dt"], errors="coerce")
    d = d.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)

    # numeric
    for c in ["opn", "hgh", "low", "cls", "vol"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["opn", "hgh", "low", "cls"])

    # ---- SMA ----
    for n in (20, 50, 100, 200):
        d[f"ma{n}"] = d["cls"].rolling(window=n, min_periods=n).mean()

    # ---- Bollinger Bands (20, 2σ) ----
    bb_n = 20
    bb_k = 2.0
    bb_mid = d["cls"].rolling(bb_n, min_periods=bb_n).mean()
    bb_std = d["cls"].rolling(bb_n, min_periods=bb_n).std(ddof=0)

    d["bb_mid"] = bb_mid
    d["bb_up"] = bb_mid + bb_k * bb_std
    d["bb_low"] = bb_mid - bb_k * bb_std
    d["bb_width"] = (d["bb_up"] - d["bb_low"]) / d["bb_mid"]

    # ---- RSI(14) Wilder RMA ----
    rsi_n = 14
    delta = d["cls"].diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    avg_gain = gain.ewm(alpha=1 / rsi_n, adjust=False, min_periods=rsi_n).mean()
    avg_loss = loss.ewm(alpha=1 / rsi_n, adjust=False, min_periods=rsi_n).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    d["rsi14"] = 100 - (100 / (1 + rs))

    # ---- Candlestick features ----
    o, h, l, c = d["opn"], d["hgh"], d["low"], d["cls"]
    body = (c - o).abs()
    rng = (h - l).replace(0, np.nan)
    upper_wick = (h - np.maximum(o, c))
    lower_wick = (np.minimum(o, c) - l)

    d["candle_body"] = body
    d["candle_range"] = (h - l)
    d["candle_body_pct"] = (body / rng)
    d["upper_wick_pct"] = (upper_wick / rng)
    d["lower_wick_pct"] = (lower_wick / rng)

    bull = c > o
    bear = c < o

    # thresholds
    small_body = (body / rng) <= 0.25
    long_body = (body / rng) >= 0.6
    long_lower = (lower_wick / rng) >= 0.5
    long_upper = (upper_wick / rng) >= 0.5
    tiny_wicks = ((upper_wick / rng) <= 0.1) & ((lower_wick / rng) <= 0.1)

    prev_o, prev_h, prev_l, prev_c = o.shift(1), h.shift(1), l.shift(1), c.shift(1)

    def b2i(s):
        return s.fillna(False).astype(int)

    # Single candle
    d["pat_doji"] = b2i(small_body & ((upper_wick / rng) >= 0.35) & ((lower_wick / rng) >= 0.35))
    d["pat_marubozu_bull"] = b2i(bull & long_body & tiny_wicks)
    d["pat_marubozu_bear"] = b2i(bear & long_body & tiny_wicks)

    d["pat_hammer"] = b2i(bull & small_body & long_lower & (upper_wick / rng <= 0.2))
    d["pat_hanging_man"] = b2i(bear & small_body & long_lower & (upper_wick / rng <= 0.2))

    d["pat_inverted_hammer"] = b2i(bull & small_body & long_upper & (lower_wick / rng <= 0.2))
    d["pat_shooting_star"] = b2i(bear & small_body & long_upper & (lower_wick / rng <= 0.2))

    # Two candle patterns (key ones)
    d["pat_bull_engulf"] = b2i(
        (prev_c < prev_o) & bull &
        (np.minimum(o, c) <= np.minimum(prev_o, prev_c)) &
        (np.maximum(o, c) >= np.maximum(prev_o, prev_c))
    )
    d["pat_bear_engulf"] = b2i(
        (prev_c > prev_o) & bear &
        (np.minimum(o, c) <= np.minimum(prev_o, prev_c)) &
        (np.maximum(o, c) >= np.maximum(prev_o, prev_c))
    )

    d["pat_inside_bar"] = b2i((h < prev_h) & (l > prev_l))
    d["pat_outside_bar"] = b2i((h > prev_h) & (l < prev_l))

    # =========================
    # ✅ ADD 3 SCAN COLUMNS
    # =========================

    # 1) Trend MA20 vs MA50
    d["trend_ma20_ma50"] = np.where(
        d["ma20"].notna() & d["ma50"].notna(),
        np.where(d["ma20"] >= d["ma50"], "BULL", "BEAR"),
        "NA",
    )

    # 2) BB Squeeze (BB inside Keltner Channel)
    #    KC mid = EMA(20), KC range = ATR(20) * 1.5
    kc_n = 20
    kc_mult = 1.5

    # True Range and ATR (Wilder)
    prev_close = d["cls"].shift(1)
    tr = pd.concat(
        [
            (d["hgh"] - d["low"]),
            (d["hgh"] - prev_close).abs(),
            (d["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    atr = tr.ewm(alpha=1 / kc_n, adjust=False, min_periods=kc_n).mean()

    kc_mid = d["cls"].ewm(span=kc_n, adjust=False, min_periods=kc_n).mean()
    d["kc_mid"] = kc_mid
    d["kc_up"] = kc_mid + kc_mult * atr
    d["kc_low"] = kc_mid - kc_mult * atr

    # Squeeze ON when BB is inside KC
    d["bb_squeeze"] = (
        d["bb_up"].notna()
        & d["kc_up"].notna()
        & (d["bb_up"] <= d["kc_up"])
        & (d["bb_low"] >= d["kc_low"])
    ).astype(int)

    # 3) RSI state
    ob, os_ = 70, 30
    d["rsi_state"] = np.where(
        d["rsi14"].notna(),
        np.where(d["rsi14"] >= ob, "OB", np.where(d["rsi14"] <= os_, "OS", "NEUTRAL")),
        "NA",
    )

    # Keep your schema first
    base_cols = required
    extra_cols = [c for c in d.columns if c not in base_cols]
    d = d[base_cols + extra_cols]

    return d


def make_round2_df(df):
    import numpy as np
    import pandas as pd

    d = df.copy()

    # =============================
    # 1️⃣ BASIC VALIDATION
    # =============================
    needed = [
        "sno","dt","intv","cls",
        "ma20","ma50",
        "bb_squeeze","rsi14","rsi_state",
        "pat_bull_engulf","pat_bear_engulf",
        "pat_hammer","pat_shooting_star",
        "pat_marubozu_bull","pat_marubozu_bear"
    ]
    missing = [c for c in needed if c not in d.columns]
    if missing:
        raise ValueError(f"Round2 missing columns: {missing}")

    d = d.sort_values("dt").reset_index(drop=True)

    # =============================
    # 2️⃣ EVENT DETECTION
    # =============================

    # --- MA20 / MA50 Cross ---
    prev_ma20 = d["ma20"].shift(1)
    prev_ma50 = d["ma50"].shift(1)

    d["ma_cross"] = np.where(
        (prev_ma20 < prev_ma50) & (d["ma20"] > d["ma50"]),
        "BULL_CROSS",
        np.where(
            (prev_ma20 > prev_ma50) & (d["ma20"] < d["ma50"]),
            "BEAR_CROSS",
            "NONE"
        )
    )

    # --- BB Squeeze Release ---
    d["squeeze_release"] = np.where(
        (d["bb_squeeze"].shift(1) == 1) & (d["bb_squeeze"] == 0),
        1,
        0
    )

    # =============================
    # 3️⃣ CANDLE SIGNAL COMPRESSION
    # =============================

    d["candle_signal"] = "NONE"

    d.loc[
        (d["pat_bull_engulf"] == 1) | (d["pat_hammer"] == 1) | (d["pat_marubozu_bull"] == 1),
        "candle_signal"
    ] = "BULLISH"

    d.loc[
        (d["pat_bear_engulf"] == 1) | (d["pat_shooting_star"] == 1) | (d["pat_marubozu_bear"] == 1),
        "candle_signal"
    ] = "BEARISH"

    # =============================
    # 4️⃣ TREND LABEL
    # =============================
    d["trend"] = np.where(
        d["ma20"] > d["ma50"], "UP",
        np.where(d["ma20"] < d["ma50"], "DOWN", "SIDE")
    )

    # =============================
    # 5️⃣ SCORING ENGINE (CORE)
    # =============================
    score = np.zeros(len(d))

    # Trend
    score += np.where(d["trend"] == "UP", 15, 0)
    score += np.where(d["trend"] == "DOWN", 15, 0)

    # MA Cross
    score += np.where(d["ma_cross"] != "NONE", 20, 0)

    # Squeeze release (big move coming)
    score += np.where(d["squeeze_release"] == 1, 25, 0)

    # RSI
    score += np.where(d["rsi_state"] == "OS", 15, 0)
    score += np.where(d["rsi_state"] == "OB", 15, 0)

    # Candle confirmation
    score += np.where(d["candle_signal"] != "NONE", 20, 0)

    d["score"] = score.clip(0, 100)

    # =============================
    # 6️⃣ BIAS LOGIC
    # =============================
    d["bias"] = "NEUTRAL"

    d.loc[
        (d["trend"] == "UP") &
        ((d["ma_cross"] == "BULL_CROSS") | (d["candle_signal"] == "BULLISH")),
        "bias"
    ] = "LONG"

    d.loc[
        (d["trend"] == "DOWN") &
        ((d["ma_cross"] == "BEAR_CROSS") | (d["candle_signal"] == "BEARISH")),
        "bias"
    ] = "SHORT"

    # =============================
    # 7️⃣ CONFIDENCE BUCKET
    # =============================
    d["confidence"] = pd.cut(
        d["score"],
        bins=[0, 30, 60, 100],
        labels=["LOW", "MEDIUM", "HIGH"]
    )

    # =============================
    # 8️⃣ FINAL ROUND-2 DF
    # =============================
    round2_cols = [
        "sno","dt","intv","cls",
        "trend","rsi14","rsi_state",
        "bb_squeeze","squeeze_release",
        "ma_cross","candle_signal",
        "bias","score","confidence"
    ]

    round2 = d[round2_cols].copy()

    return round2


def get_live_oc_chain():
    lot = 75
    sym = "NIFTY"
    expdt = ["2026-02-03","2026-02-10","2026-02-17","2026-02-24"]
    syms = sym if isinstance(sym, list) else [sym]
    expdts = expdt if isinstance(expdt, list) else [expdt]

    data_list = []
    for s in syms:
        for e in expdts:
            fn = f"oc_{s}_{e}.txt"
            if agent_mode == "EOD" and os.path.exists(fn):
                with open(fn, 'r', encoding='utf-8') as f:
                    data = f.read().strip()
            else:
                ch = st.get_option_chain(s, e)
                data = str(ch)
                with open(fn, 'w', encoding='utf-8') as f:
                    f.write(data)
            data_list.append(data)

    # Parse payloads and build combined DataFrame
    df_parts = []
    last_obj = None
    for data in data_list:
        obj = ast.literal_eval(data)
        last_obj = obj
        rows = obj.get('rows', [])
        if rows:
            df_parts.append(pd.json_normalize(rows, sep='_'))
    df = pd.concat(df_parts, ignore_index=True) if df_parts else pd.DataFrame()


    # Optional: keep meta for reference
    meta = last_obj.get('meta', {}) if last_obj else {}

    #print(df.head())
    print("df columns:", ", ".join(df.columns.astype(str).tolist()))
    print("df row 0:", df.iloc[0].to_dict())

    # Build a new, slim option chain DataFrame
    df2 = pd.DataFrame({
        'sym': df.get('call_stock'),
        'expdt': df.get('call_expiry'),
        'stk': df.get('strike'),
        'cltp': df.get('call_ltp'),
        'cltt': df.get('call_ltt'),
        'pltp': df.get('call_ltp'),
        'pltt': df.get('call_ltt'),
    })


    lst_upd = datetime.now(timezone.utc).isoformat()
    df2_db = df2.copy()
    df2_db["expdt"] = pd.to_datetime(df2_db["expdt"], format="%d-%b-%Y", errors="coerce").dt.date
    df2_db["cltt"] = pd.to_datetime(df2_db["cltt"], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
    df2_db["pltt"] = pd.to_datetime(df2_db["pltt"], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
    df2_db["lst_upd"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    today = datetime.now().date()
    df2_db["dtoe"] = df2_db["expdt"].apply(lambda d: (d - today).days if d else None)
    df2_db["ppl_c"] = df2_db["cltp"] * lot
    df2_db["ppl_p"] = df2_db["pltp"] * lot
    df2_db = df2_db.astype(object).where(pd.notna(df2_db), None)

    # Save df2 to MySQL (assumes table exists)
    conn = mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        user=os.getenv("DB_USER", "rax"),
        password=os.getenv("DB_PASS", "512"),
        database=os.getenv("DB_NAME", "stockdata"),
        port=int(os.getenv("DB_PORT", "3306")),
    )
    cur = conn.cursor()
    cur.execute("DELETE FROM oc_live")

    insert_sql = """
        INSERT INTO oc_live
        (sym, expdt, stk, cltp, cltt, pltp, pltt, dtoe, ppl_c, ppl_p, lst_upd)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    cur.executemany(
        insert_sql,
        df2_db[["sym", "expdt", "stk", "cltp", "cltt", "pltp", "pltt", "dtoe", "ppl_c", "ppl_p", "lst_upd"]]
        .itertuples(index=False, name=None),
    )
    conn.commit()
    cur.close()
    conn.close()

    print(f"Saved {len(df2_db)} rows to MySQL at {lst_upd}")


"""
    op = st.getop()
    print(op)    
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", None):
        print(op.to_string(index=False))

"""
if __name__=="__main__":
    df=get_live_cash_data(True,"30d","15m")
    save_live_cash_to_db(df, sym="^NSEI", source="yahoo", table="live_cash")
    df1=scan_live_data(df)
    save_scan_calc_to_db(df1, sym="^NSEI", table="live_cash")
    #df2 = make_round2_df(df1)

    #with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", None):
    #    print(df1.to_string(index=False))
