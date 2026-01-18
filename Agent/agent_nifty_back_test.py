import pandas as pd
import srv_db_sql as sdb

pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)
    
def get_nifty_spot_daily(trade_date):
    """
    Fetch and print NIFTY spot data for a given trading date (YYYY-MM-DD).
    Source: nse_cash.db -> tblyahoo.
    """
    conn = sdb.getConn("nse_cash.db")
    df = pd.read_sql_query(
        "SELECT * FROM tblyahoo WHERE dt = ?",
        conn,
        params=(trade_date,),
    )
    conn.close()

    if df.empty:
        print(f"No NIFTY spot data found for {trade_date}")
        return None

    row = df.iloc[0]
    print(f"\n=== NIFTY SPOT ({trade_date}) ===")
    print(f"Open: {row['opn']} High: {row['hgh']} Low: {row['low']} Close: {row['cls']}")
    print("================================")
    return row


import pandas as pd
import srv_db_sql as sdb


def print_atm_option_summary_from_nifty(start_date, end_date, strike_step=50):
    """
    Print: dt | next_expiry | spot_close | ATM_strike | CE O/C | PE O/C
    Uses ONLY nse_fo.db -> nifty table (schema you shared).

    Assumptions:
    - sym='NIFTY' rows include underlying spot/close in column `cash` (common in FO bhavcopy).
      If your spot is stored in a different column, change `spot_col` below.
    - dt and expdt can be NUM (epoch/int) or text; we normalize using date(...).
    """

    fo_conn = sdb.getConn("nse_fo.db")
    cur = fo_conn.cursor()

    spot_col = "cash"   # change to "pclose" or "cls" ONLY if your data meaning differs

    # trading dates present in nifty table in range
    date_rows = pd.read_sql_query(
        """
        SELECT DISTINCT date(dt) AS dt
        FROM nifty
        WHERE sym='NIFTY'
          AND date(dt) BETWEEN date(?) AND date(?)
        ORDER BY date(dt)
        """,
        fo_conn,
        params=(start_date, end_date),
    )

    for _, r in date_rows.iterrows():
        dt = r["dt"]

        # next expiry on/after dt
        expdt = cur.execute(
            """
            SELECT MIN(date(expdt))
            FROM nifty
            WHERE sym='NIFTY'
              AND date(dt)=date(?)
              AND date(expdt) >= date(?)
            """,
            (dt, dt),
        ).fetchone()[0]

        if not expdt:
            print(f"{dt} | No expiry found")
            continue

        # spot close from same table (pick any row for that day; cash should be same)
        spot = cur.execute(
            f"""
            SELECT {spot_col}
            FROM nifty
            WHERE sym='NIFTY' AND date(dt)=date(?)
              AND {spot_col} IS NOT NULL
            ORDER BY trd DESC
            LIMIT 1
            """,
            (dt,),
        ).fetchone()

        if not spot or spot[0] is None:
            print(f"{dt} | {expdt} | No spot in nifty.{spot_col}")
            continue

        spot = float(spot[0])
        atm_strike = round(spot / strike_step) * strike_step

        # CE / PE at ATM strike for next expiry
        ce = cur.execute(
            """
            SELECT opn, cls
            FROM nifty
            WHERE sym='NIFTY'
              AND date(dt)=date(?) AND date(expdt)=date(?)
              AND typ='CE' AND stk=?
            ORDER BY trd DESC
            LIMIT 1
            """,
            (dt, expdt, atm_strike),
        ).fetchone()

        pe = cur.execute(
            """
            SELECT opn, cls
            FROM nifty
            WHERE sym='NIFTY'
              AND date(dt)=date(?) AND date(expdt)=date(?)
              AND typ='PE' AND stk=?
            ORDER BY trd DESC
            LIMIT 1
            """,
            (dt, expdt, atm_strike),
        ).fetchone()

        ce_opn, ce_cls = (ce[0], ce[1]) if ce else (None, None)
        pe_opn, pe_cls = (pe[0], pe[1]) if pe else (None, None)

        print(
            f"{dt} | {expdt} | spot:{spot:.2f} | ATM:{atm_strike:.0f} | "
            f"CE O:{ce_opn} C:{ce_cls} | PE O:{pe_opn} C:{pe_cls}"
        )

    fo_conn.close()

import time
import pandas as pd
import srv_db_sql as sdb


def overnight_straddle_pl_fast(
    start_date="2025-11-30",
    end_date="2025-12-31",
    lots=10,
    strike_step=50,
    spot_col="cash",
    out_csv="overnight_straddle_pl_20251130_20251231.csv",
):
    t0 = time.time()
    print("Start time:", time.strftime("%Y-%m-%d %H:%M:%S"))

    conn = None
    try:
        conn = sdb.getConn("nse_fo.db")

        # read once (include buffer for next-day sell)
        df = pd.read_sql_query(
            f"""
            SELECT
                date(dt)    AS dt,
                date(expdt) AS expdt,
                sym, typ, stk,
                opn, cls,
                {spot_col}  AS spot,
                lot,
                trd
            FROM nifty
            WHERE sym='NIFTY'
              AND date(dt) BETWEEN date(?) AND date(date(?), '+7 day')
            """,
            conn,
            params=(start_date, end_date),
        )

        if df.empty:
            print("No data in nifty for given range.")
            return pd.DataFrame()

        df["dt"] = pd.to_datetime(df["dt"])
        df["expdt"] = pd.to_datetime(df["expdt"])

        # trading dates in requested window
        dts = sorted(df[(df["dt"] >= pd.to_datetime(start_date)) &
                        (df["dt"] <= pd.to_datetime(end_date))]["dt"].drop_duplicates().tolist())
        if len(dts) < 2:
            print("Not enough trading days in range.")
            return pd.DataFrame()

        next_day = {dts[i]: dts[i + 1] for i in range(len(dts) - 1)}

        # expiry selection map (roll on expiry day)
        exp_ge = (
            df[df["expdt"] >= df["dt"]]
            .groupby("dt")["expdt"]
            .min()
            .rename("exp_ge")
        )
        exp_gt = (
            df[df["expdt"] > df["dt"]]
            .groupby("dt")["expdt"]
            .min()
            .rename("exp_gt")
        )
        exp_map = pd.concat([exp_ge, exp_gt], axis=1).reset_index()
        exp_map["expdt"] = exp_map.apply(
            lambda r: r["exp_gt"] if pd.notna(r["exp_ge"]) and (r["exp_ge"] == r["dt"]) else r["exp_ge"],
            axis=1
        )
        exp_map = exp_map[["dt", "expdt"]].dropna()

        # spot per dt (pick row with highest trd for stability)
        spot_df = (
            df[df["spot"].notna()]
            .sort_values(["dt", "trd"], ascending=[True, False])
            .drop_duplicates(["dt"])[["dt", "spot"]]
        )

        # lot size per dt (again pick highest trd row; fallback 75 later)
        lot_df = (
            df[df["lot"].notna()]
            .sort_values(["dt", "trd"], ascending=[True, False])
            .drop_duplicates(["dt"])[["dt", "lot"]]
        )

        # option price snapshots (de-dup by trd)
        opt = df[df["typ"].isin(["CE", "PE"])].copy()
        opt = opt.sort_values(["dt", "expdt", "typ", "stk", "trd"],
                              ascending=[True, True, True, True, False])
        opt = opt.drop_duplicates(["dt", "expdt", "typ", "stk"])

        buy_px = opt[["dt", "expdt", "typ", "stk", "cls"]].rename(columns={"cls": "buy_px"})
        sell_px = opt[["dt", "expdt", "typ", "stk", "opn"]].rename(columns={"opn": "sell_px"})

        # build base trades rows: one per buy day (except last)
        trades = pd.DataFrame({"buy_dt": dts[:-1]})
        trades["sell_dt"] = trades["buy_dt"].map(next_day)

        # merge expiry, spot, lot
        trades = trades.merge(exp_map.rename(columns={"dt": "buy_dt"}), on="buy_dt", how="left")
        trades = trades.merge(spot_df.rename(columns={"dt": "buy_dt"}), on="buy_dt", how="left")
        trades = trades.merge(lot_df.rename(columns={"dt": "buy_dt"}), on="buy_dt", how="left")

        trades["lot"] = trades["lot"].fillna(75).astype(int)
        trades["qty"] = trades["lot"] * int(lots)

        # ATM strike from spot
        trades["atm"] = (trades["spot"] / strike_step).round() * strike_step

        # helper: merge leg prices
        def add_leg(tr, typ):
            # BUY (close on buy_dt)
            b = buy_px[buy_px["typ"] == typ].copy()
            b = b.rename(columns={"dt": "buy_dt", "expdt": "expdt", "stk": "atm"})
            b = b[["buy_dt", "expdt", "atm", "buy_px"]]
            tr = tr.merge(b, on=["buy_dt", "expdt", "atm"], how="left")
            tr = tr.rename(columns={"buy_px": f"{typ.lower()}_buy"})

            # SELL (open on sell_dt)
            s = sell_px[sell_px["typ"] == typ].copy()
            s = s.rename(columns={"dt": "sell_dt", "expdt": "expdt", "stk": "atm"})
            s = s[["sell_dt", "expdt", "atm", "sell_px"]]
            tr = tr.merge(s, on=["sell_dt", "expdt", "atm"], how="left")
            tr = tr.rename(columns={"sell_px": f"{typ.lower()}_sell"})

            return tr

        trades = add_leg(trades, "CE")
        trades = add_leg(trades, "PE")

        # P/L
        trades["ce_pl"] = (trades["ce_sell"] - trades["ce_buy"]) * trades["qty"]
        trades["pe_pl"] = (trades["pe_sell"] - trades["pe_buy"]) * trades["qty"]
        trades["total_pl"] = trades[["ce_pl", "pe_pl"]].sum(axis=1, skipna=True)
        trades["cum_pl"] = trades["total_pl"].fillna(0).cumsum()

        # notes
        def mk_note(r):
            notes = []
            if pd.isna(r["expdt"]): notes.append("no_expiry")
            if pd.isna(r["spot"]): notes.append("no_spot")
            if pd.isna(r["ce_buy"]) or pd.isna(r["ce_sell"]): notes.append("ce_missing")
            if pd.isna(r["pe_buy"]) or pd.isna(r["pe_sell"]): notes.append("pe_missing")
            return ";".join(notes)

        trades["note"] = trades.apply(mk_note, axis=1)

        # format output
        out = trades.copy()
        out["buy_dt"] = out["buy_dt"].dt.strftime("%Y-%m-%d")
        out["sell_dt"] = out["sell_dt"].dt.strftime("%Y-%m-%d")
        out["expdt"] = out["expdt"].dt.strftime("%Y-%m-%d")
        out = out[
            ["buy_dt", "sell_dt", "expdt", "spot", "atm", "lot", "qty",
             "ce_buy", "ce_sell", "ce_pl",
             "pe_buy", "pe_sell", "pe_pl",
             "total_pl", "cum_pl", "note"]
        ]

        # save CSV (ignore exceptions)
        try:
            out.to_csv(out_csv, index=False)
        except Exception:
            pass

        print(out)
        print("\nTOTAL P/L:", out["total_pl"].sum(skipna=True))
        return out

    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        t1 = time.time()
        print("End time  :", time.strftime("%Y-%m-%d %H:%M:%S"))
        print("Elapsed(s):", round(t1 - t0, 3))


if __name__ == "__main__":
    overnight_straddle_pl_fast(
        start_date="2025-08-01",
        end_date="2025-12-31",
        lots=10,
        strike_step=50,
        spot_col="cash",
        out_csv="overnight_straddle_pl_20251130_20251231.csv",
    )
