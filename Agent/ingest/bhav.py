# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#this is agent bhav gets data from multiple sources and saves to disk and also updates the database
from datetime import datetime, timedelta, date
import os
import time
import srv_config as sy

def SaveBhavData2Disk(dataSource,from_date, to_date, interval, overwrite, calc_ind, bd_flag, sym_pairs):
    #to get data from Yahoo and Save to Disk
    

    sdt = from_date
    edt = to_date
    if bd_flag not in ("base", "delta"):
        raise ValueError("mode must be 'base' or 'delta'")

    out_dir = os.path.join(sy.data_dir, "api-data", "yahoo", bd_flag)
    os.makedirs(out_dir, exist_ok=True)


    from_label = sdt.strftime("%d-%b-%Y")
    to_label = edt.strftime("%d-%b-%Y")

    # yfinance end is exclusive; add one day to include edt for daily bars.
    end_excl = edt + timedelta(days=1)
    start_str = sdt.strftime("%Y-%m-%d")
    end_str = end_excl.strftime("%Y-%m-%d")

    intv_map = {"d": "1d", "w": "1wk", "m": "1mo"}
    interval_in = str(interval).strip()
    yf_interval = intv_map.get(interval_in.lower(), interval_in)
    file_intv = yf_interval


    failures = []
    for sym, ticker in sym_pairs.items():
        out_name = f"{sym}_{from_label}_{to_label}_{file_intv}.csv"
        out_path = os.path.join(out_dir, out_name)

        if (not overwrite) and os.path.exists(out_path):
            print("skip (exists):", out_name)
            continue

        print("download:", sym, ticker, start_str, "->", edt.strftime("%Y-%m-%d"), yf_interval)
        try:
            params = {
                "symbol": ticker,
                "interval": "custom",
                "intv": yf_interval,
                "from_date": from_label,
                "to_date": to_label,
                "calc_ind": calc_ind,
            }
            out_df = getYahooData(params)

            if out_df is None or out_df.empty:
                print("empty:", sym)
                failures.append((sym, "empty"))
                continue

            out_df.insert(0, "symbol", sym)
            out_df.to_csv(out_path, index=False)

            # Gentle pacing; Yahoo endpoints can throttle.
            time.sleep(0.25)

        except Exception as e:
            print("fail:", sym, str(e))
            failures.append((sym, str(e)))
            time.sleep(1.0)

    print("done. files:", len(sym_pairs) - len(failures), "failures:", len(failures))
    return {"out_dir": out_dir, "mode": bd_flag, "symbols": [s for s, _ in sym_pairs.items()], "failures": failures}


def updatedbfromyahoodata(intv, mode="base", symbols=None):
    """
    Update tblbhav from Yahoo CSV files created by downloadYahooNifty50BaseData().

    symbols:
      - None: loads Nifty50 symbol list from DB
      - List[str|dict]: list of Yahoo symbols/tickers; labels are normalized to match filenames.

    mode='base':
      - If DB min/max date matches file first/last date, skip.
      - Otherwise delete and reload for that symbol/intv.

    mode='delta':
      - Always delete and reload for that symbol/intv.
    """
    import os
    import pandas as pd
    import pystock_conf as pc
    import srv_config as sy

    intv_map = {"d": "1d", "w": "1wk", "m": "1mo"}
    intv_norm = str(intv).strip().lower()
    if intv_norm not in intv_map:
        raise ValueError("intv must be one of: 'd', 'w', 'm'")

    mode_norm = str(mode).strip().lower() if mode is not None else "base"
    if mode_norm not in ("base", "delta"):
        raise ValueError("mode must be 'base' or 'delta'")

    data_dir = os.path.join(sy.data_dir, "api-data", "yahoo", mode_norm)
    if not os.path.isdir(data_dir):
        raise FileNotFoundError(f"Directory not found: {data_dir}")

    file_intv = intv_map[intv_norm]

    def _parse_dd_mmm_yyyy(s):
        from datetime import datetime
        return datetime.strptime(str(s).strip(), "%d-%b-%Y").date()

    def _pick_file(sym):
        # Pick best matching file: base -> widest range; delta -> latest to_date.
        candidates = []
        for fn in os.listdir(data_dir):
            if not fn.lower().endswith(".csv"):
                continue
            if not fn.startswith(sym + "_"):
                continue
            if not fn.endswith(f"_{file_intv}.csv"):
                continue

            stem = fn[:-4]
            parts = stem.split("_")
            if len(parts) < 4:
                continue

            # SYMBOL_FROM_TO_INTV
            try:
                to_s = parts[-2]
                from_s = parts[-3]
                from_d = _parse_dd_mmm_yyyy(from_s)
                to_d = _parse_dd_mmm_yyyy(to_s)
                candidates.append((from_d, to_d, fn))
            except Exception:
                continue

        if not candidates:
            return None

        if mode_norm == "delta":
            candidates.sort(key=lambda x: (x[1], x[0]), reverse=True)  # latest to_date
        else:
            candidates.sort(key=lambda x: ((x[1] - x[0]).days, x[1]), reverse=True)  # widest range
        return os.path.join(data_dir, candidates[0][2])

    def _db_min_max(cur, sym):
        cur.execute(
            "select min(dt) as mindt, max(dt) as maxdt from tblbhav where ncode=%s and intv=%s",
            (sym, intv_norm),
        )
        row = cur.fetchone()
        if not row:
            return None, None
        return row[0], row[1]

    def _delete_sym(cur, sym):
        cur.execute("delete from tblbhav where ncode=%s and intv=%s", (sym, intv_norm))

    def _insert_from_file(cur, sym, df):
        # Expect files produced by getYahooData() with dt/tm/open/high/low/close/aclose/vol + indicators.
        if "dt" not in df.columns:
            raise ValueError("Missing 'dt' column in file")

        df = df.copy()
        df["dt"] = pd.to_datetime(df["dt"]).dt.strftime("%Y-%m-%d")
        df = df.sort_values("dt").reset_index(drop=True)

        for col in ("open", "high", "low", "close", "aclose", "vol", "rsi14", "ma20", "ma50", "ma100", "ma200"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            else:
                df[col] = None

        df["mavol10"] = df["vol"].rolling(window=10).mean()
        if "tm" not in df.columns:
            df["tm"] = "00:00:00"
        df["tm"] = df["tm"].fillna("00:00:00")

        from datetime import datetime
        ts_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insert_sql = """
        INSERT INTO tblbhav (ncode,intv,dt,tm,opn,hgh,low,cls,acls,vol,mavol10,rsi14,ma20,ma50,ma100,ma200,ts,src)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """

        rows = []
        for _, r in df.iterrows():
            rows.append(
                (
                    sym,
                    intv_norm,
                    r["dt"],
                    r["tm"],
                    None if pd.isna(r["open"]) else float(r["open"]),
                    None if pd.isna(r["high"]) else float(r["high"]),
                    None if pd.isna(r["low"]) else float(r["low"]),
                    None if pd.isna(r["close"]) else float(r["close"]),
                    None if pd.isna(r["aclose"]) else float(r["aclose"]),
                    None if pd.isna(r["vol"]) else float(r["vol"]),
                    None if pd.isna(r["mavol10"]) else float(r["mavol10"]),
                    None if pd.isna(r["rsi14"]) else float(r["rsi14"]),
                    None if pd.isna(r["ma20"]) else float(r["ma20"]),
                    None if pd.isna(r["ma50"]) else float(r["ma50"]),
                    None if pd.isna(r["ma100"]) else float(r["ma100"]),
                    None if pd.isna(r["ma200"]) else float(r["ma200"]),
                    ts_now,
                    "yahoo",
                )
            )

        if rows:
            cur.executemany(insert_sql, rows)

    def _normalize_symbol_label(item):
        if isinstance(item, dict):
            label = item.get("sym") or item.get("ncode") or item.get("label") or item.get("ticker") or item.get("symbol")
        else:
            label = item
        s = str(label).strip() if label is not None else ""
        if not s:
            raise ValueError("Empty symbol entry")
        if s.upper() in ("NIFTY", "^NSEI"):
            return "NIFTY"
        if s.upper().endswith(".NS"):
            return s[:-3]
        if s.startswith("^"):
            clean = s.replace("^", "")
            return clean if clean else s
        return s

    # Load symbols
    if symbols is None:
        ok, df_syms = pc.getDF("select ncode from tblstockmaster where ncode in (select ncode from tblgroup where grp='Nifty50')")
        if not ok or df_syms is None or df_syms.empty:
            raise RuntimeError("Unable to load Nifty50 symbols from DB (tblgroup/tblstockmaster)")
        sym_items = [str(s).strip() for s in df_syms["ncode"].tolist() if str(s).strip()]
    else:
        sym_items = list(symbols) if isinstance(symbols, (list, tuple, set)) else [symbols]

    symbols = []
    seen = set()
    for it in sym_items:
        lbl = _normalize_symbol_label(it)
        if lbl not in seen:
            symbols.append(lbl)
            seen.add(lbl)

    mydb = pc.getMSCon()
    cur = mydb.cursor()

    failures = []
    updated = 0
    skipped = 0

    for sym in symbols:
        try:
            fp = _pick_file(sym)
            if not fp or not os.path.exists(fp):
                if mode_norm == "delta":
                    print("skip (no file):", sym)
                    skipped += 1
                    continue
                print("missing file:", sym)
                failures.append((sym, "missing file"))
                continue

            df = pd.read_csv(fp)
            if df is None or df.empty:
                print("empty file:", sym)
                failures.append((sym, "empty file"))
                continue

            # Compare ranges (use min/max; don't assume file is sorted)
            if "dt" not in df.columns:
                raise ValueError("Missing 'dt' column in file")
            dt_ser = pd.to_datetime(df["dt"], errors="coerce").dropna()
            if dt_ser.empty:
                raise ValueError("No valid 'dt' values in file")
            file_first = dt_ser.min().strftime("%Y-%m-%d")
            file_last = dt_ser.max().strftime("%Y-%m-%d")
            db_min, db_max = _db_min_max(cur, sym)
            db_min_s = db_min.strftime("%Y-%m-%d") if db_min is not None else None
            db_max_s = db_max.strftime("%Y-%m-%d") if db_max is not None else None

            if mode_norm == "base" and db_min_s == file_first and db_max_s == file_last:
                print("skip (range matches):", sym, intv_norm, file_first, "->", file_last)
                skipped += 1
                continue

            print("reload:", sym, intv_norm, "file:", os.path.basename(fp))
            _delete_sym(cur, sym)
            _insert_from_file(cur, sym, df)
            mydb.commit()
            updated += 1

        except Exception as e:
            mydb.rollback()
            print("fail:", sym, str(e))
            failures.append((sym, str(e)))

    cur.close()
    mydb.close()

    print("done. updated:", updated, "skipped:", skipped, "failures:", len(failures))
    return {"mode": mode_norm, "intv": intv_norm, "data_dir": data_dir, "updated": updated, "skipped": skipped, "failures": failures}

    
if __name__=="__main__":


    symbols={'BANKNIFTY': '^NSEBANK'}
    fdate=date(2000,1,1)
    tdate=date(2025,12,31)
    tdatew=date(2026,1,2)

    SaveBhavData2Disk("Yahoo",fdate,tdate,"d",overwrite=False,calc_ind="yes",bd_flag="base",sym_pairs=symbols)
    SaveBhavData2Disk("Yahoo",fdate,tdatew,"w",overwrite=False,calc_ind="yes",bd_flag="base",sym_pairs=symbols)
    SaveBhavData2Disk("Yahoo",fdate,tdate,"m",overwrite=False,calc_ind="yes",bd_flag="base",sym_pairs=symbols)

    SaveBhavData2Disk("Yahoo",fdate,tdate,"d",overwrite=False,calc_ind="yes",bd_flag="delta",sym_pairs=symbols)
    SaveBhavData2Disk("Yahoo",fdate,tdate,"w",overwrite=False,calc_ind="yes",bd_flag="delta",sym_pairs=symbols)
    SaveBhavData2Disk("Yahoo",fdate,tdate,"m",overwrite=False,calc_ind="yes",bd_flag="delta",sym_pairs=symbols)

    exit(1)

    updatedbfromyahoodata("d", bd_flag="base",symbols=symbols)
    updatedbfromyahoodata("w", bd_flag="base",symbols=symbols)
    updatedbfromyahoodata("m", bd_flag="base",symbols=symbols)

    updatedbfromyahoodata("d", bd_flag="delta",symbols=symbols)
    updatedbfromyahoodata("w", bd_flag="delta",symbols=symbols)
    updatedbfromyahoodata("m", bd_flag="delta",symbols=symbols)
