import os
import time
from datetime import datetime
import srv_trade as st
import srv_ic_breeze as ibz
import agent_config as ac
import pandas as pd
import agent_sql as asql
import json


st.setBreezeKey("54675747") # 11-Feb-26
isec = ibz.getBreezeKey("icRax")

conn = asql.conn
eng = asql.engine

def _normalize_op_df(df):
    keep = [
        "segment",
        "stock_code",
        "expiry_date",
        "strike_price",
        "right",
        "action",
        "quantity",
        "average_price",
        "ltp",
        "pnl",
    ]
    rename = {
        "segment": "seg",
        "stock_code": "symbol",
        "expiry_date": "exp",
        "strike_price": "strike",
        "right": "side",
        "action": "action",
        "quantity": "qty",
        "average_price": "avg",
        "ltp": "ltp",
        "pnl": "pnl",
    }

    available = [c for c in keep if c in df.columns]
    df1 = df.loc[:, available].rename(columns=rename)

    if "exp" in df1.columns:
        df1["exp"] = pd.to_datetime(df1["exp"], errors="coerce").dt.strftime("%d-%b-%y")

    cont_cols = ["symbol", "exp", "strike", "side", "action", "qty"]
    missing_cont = [c for c in cont_cols if c not in df1.columns]
    if missing_cont:
        print(f"cont skipped; missing columns: {missing_cont}")
    else:
        df1["cont"] = (
            df1[cont_cols]
            .astype(str)
            .apply(lambda s: s.str.strip())
            .agg("|".join, axis=1)
        )
        df1["cont"] = df1["cont"].str.strip()

    if "pnl" not in df1.columns or df1["pnl"].isna().all():
        for col in ["avg", "ltp", "qty"]:
            if col in df1.columns:
                df1[col] = pd.to_numeric(df1[col], errors="coerce")

        def _row_pnl(r):
            if pd.isna(r.get("avg")) or pd.isna(r.get("ltp")) or pd.isna(r.get("qty")):
                return float("nan")
            if str(r.get("action")).strip().lower() == "sell":
                return (r["avg"] - r["ltp"]) * r["qty"]
            return (r["ltp"] - r["avg"]) * r["qty"]

        df1["pnl"] = df1.apply(_row_pnl, axis=1)

    return df1


def _ensure_live_op_table(conn_):
    sql = """
    CREATE TABLE IF NOT EXISTS live_op (
        id INT AUTO_INCREMENT PRIMARY KEY,
        seg VARCHAR(20),
        symbol VARCHAR(32),
        exp VARCHAR(16),
        strike DECIMAL(12,2),
        side VARCHAR(10),
        action VARCHAR(10),
        qty INT,
        avg DECIMAL(12,4),
        ltp DECIMAL(12,4),
        pnl DECIMAL(14,4),
        cash_ltp DECIMAL(12,4),
        upd_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        inst VARCHAR(32),
        ac VARCHAR(32)
    )
    """
    if hasattr(conn_, "cursor"):
        cur = conn_.cursor()
        cur.execute(sql)
        conn_.commit()
    else:
        try:
            from sqlalchemy import text
        except Exception:
            raise RuntimeError("SQLAlchemy not available to create table via engine.")
        with conn_.begin() as cx:
            cx.execute(text(sql))


def _ensure_api_calls_table(conn_):
    sql = """
    CREATE TABLE IF NOT EXISTS tbl_ic_api_calls (
        id INT AUTO_INCREMENT PRIMARY KEY,
        api_name VARCHAR(64),
        fetch_dt DATE,
        fetch_tm TIME,
        json_data LONGTEXT
    )
    """
    if hasattr(conn_, "cursor"):
        cur = conn_.cursor()
        cur.execute(sql)
        conn_.commit()
    else:
        try:
            from sqlalchemy import text
        except Exception:
            raise RuntimeError("SQLAlchemy not available to create table via engine.")
        with conn_.begin() as cx:
            cx.execute(text(sql))


def _log_api_call(conn_, api_name, json_data):
    if conn_ is None:
        return
    _ensure_api_calls_table(conn_)
    now = datetime.now()
    fetch_dt = now.date()
    fetch_tm = now.time()
    if hasattr(conn_, "cursor"):
        sql = """
        INSERT INTO tbl_ic_api_calls (api_name, fetch_dt, fetch_tm, json_data)
        VALUES (%s, %s, %s, %s)
        """
        cur = conn_.cursor()
        cur.execute(sql, (api_name, fetch_dt, fetch_tm, json_data))
        conn_.commit()
    else:
        try:
            from sqlalchemy import text
        except Exception:
            raise RuntimeError("SQLAlchemy not available to insert via engine.")
        sql = """
        INSERT INTO tbl_ic_api_calls (api_name, fetch_dt, fetch_tm, json_data)
        VALUES (:api_name, :fetch_dt, :fetch_tm, :json_data)
        """
        with conn_.begin() as cx:
            cx.execute(
                text(sql),
                {
                    "api_name": api_name,
                    "fetch_dt": fetch_dt,
                    "fetch_tm": fetch_tm,
                    "json_data": json_data,
                },
            )


def _save_live_op_db(conn_, df1, inst, ac_code):
    if conn_ is None or df1 is None or df1.empty:
        return
    _ensure_live_op_table(conn_)
    cols = ["seg", "symbol", "exp", "strike", "side", "action", "qty", "avg", "ltp", "pnl", "cash_ltp"]
    insert_cols = cols + ["inst", "ac"]

    for c in cols:
        if c not in df1.columns:
            df1[c] = None

    rows = []
    for _, r in df1[cols].iterrows():
        rows.append((
            r.get("seg"),
            r.get("symbol"),
            r.get("exp"),
            r.get("strike"),
            r.get("side"),
            r.get("action"),
            r.get("qty"),
            r.get("avg"),
            r.get("ltp"),
            r.get("pnl"),
            r.get("cash_ltp"),
            inst,
            ac_code,
        ))

    if hasattr(conn_, "cursor"):
        del_sql = "DELETE FROM live_op WHERE inst=%s AND ac=%s"
        cur = conn_.cursor()
        cur.execute(del_sql, (inst, ac_code))
        sql = f"""
        INSERT INTO live_op ({", ".join(insert_cols)})
        VALUES ({", ".join(["%s"] * len(insert_cols))})
        """
        cur.executemany(sql, rows)
        conn_.commit()
    else:
        try:
            from sqlalchemy import text
        except Exception:
            raise RuntimeError("SQLAlchemy not available to insert via engine.")
        placeholders = ", ".join([f":{c}" for c in insert_cols])
        sql = f"INSERT INTO live_op ({', '.join(insert_cols)}) VALUES ({placeholders})"
        del_sql = "DELETE FROM live_op WHERE inst=:inst AND ac=:ac"
        payload = []
        for r in rows:
            payload.append({k: v for k, v in zip(insert_cols, r)})
        with conn_.begin() as cx:
            cx.execute(text(del_sql), {"inst": inst, "ac": ac_code})
            cx.execute(text(sql), payload)


def get_op_save(conn_=None, inst=None, ac_code=None, force_refresh=True, refresh_sec=60):
    day_op_path = os.path.join(ac.temp_dir, "day_op.csv")
    need_refresh = not os.path.exists(day_op_path)
    if not need_refresh:
        age_sec = time.time() - os.path.getmtime(day_op_path)
        need_refresh = age_sec >= refresh_sec

    if need_refresh or force_refresh:
        print("live data fetched")
        df = st.getop()
        df.to_csv(day_op_path, index=False)
    else:
        print("reading from cache")
        df = pd.read_csv(day_op_path)

    if os.path.exists(day_op_path):
        last_fetch_ts = os.path.getmtime(day_op_path)
        last_fetch_dt = datetime.fromtimestamp(last_fetch_ts)
        print(f"last live fetch: {last_fetch_dt:%d-%b-%Y %I:%M:%S %p}")

    df1 = _normalize_op_df(df)
    if "symbol" in df1.columns:
        cash_map = {}
        sym_series = df1["symbol"].dropna().astype(str).str.strip().str.upper()
        for sym in sym_series.unique().tolist():
            try:
                val = st.getCashQuotes(sym)
                cash_map[sym] = val
            except Exception as e:
                print(f"cash quote failed for {sym}: {e}")
                cash_map[sym] = None
        df1["cash_ltp"] = sym_series.map(cash_map)
        api_name = f"{inst}{ac_code} op with cash"
        _log_api_call(conn_, api_name, df1.to_json(orient="records"))
    _save_live_op_db(conn_, df1, inst, ac_code)
    return df1


def ICOpFetch(force_refresh=True, refresh_sec=60):
    inst="ic"
    ac_code="ram73"    
    db_conn = eng if eng is not None else conn
    return get_op_save(
        conn_=db_conn,
        inst=inst,
        ac_code=ac_code,
        force_refresh=force_refresh,
        refresh_sec=refresh_sec,
    )


if __name__ == "__main__":
    ICOpFetch()
