import pandas as pd
import numpy as np
from datetime import datetime
import srv_mysql as sdata

def getDataA(tdt,cexp,nexp):
    cn = sdata.getEngine()

    query = f"""
        SELECT sym, stk, lot, opt, cls, expdt, dt, cash, oi
        FROM tblfo
        WHERE opt IN ('CE', 'PE')
        AND dt  = '{tdt}'
        AND expdt IN ('{cexp}', '{nexp}')
    """
    df = pd.read_sql(query, cn)
    return df

def getDataB(tdt,cexp,nexp):

    cn = sdata.getEngine()

    file_path = r"C:\Users\Hp\Downloads\FNO_BC27032026.DAT"

    # 1. Read the file
    # We use skipinitialspace=True to handle the extra spaces in your data
    df = pd.read_csv(file_path, header=None, skipinitialspace=True)

    # 2. Define standard NSE F&O Bhavcopy Column Names
    # Based on the sample you provided
    column_headers = [
        "SYMBOL_KEY", "INSTRUMENT", "SYMBOL", "EXPIRY_DT", "STRIKE_PR", 
        "OPTION_TY", "ED", "N", "W_P", "OPEN", "HIGH", "LOW", "CLOSE", 
        "SETTLE_PR", "UNUSED_1", "VOLUME", "VAL_INLAKH", "OPEN_INT", 
        "CHG_IN_OI", "UNUSED_2", "UNUSED_3", "TIMESTAMP", "CONTRACTS", 
        "BID_PR", "ASK_PR", "LAST_PR"
    ]



    # Assign headers (only up to the number of columns available in the file)
    df.columns = column_headers[:len(df.columns)]

    df.drop(columns=['UNUSED_1','UNUSED_2','UNUSED_3','ED','N','W_P','BID_PR','ASK_PR','LAST_PR'],inplace=True)
    df.columns=[
        "skey", "inst", "sym", "expdt", "stk", 
        "opt",  "open", "high", "low", "close", 
        "spr",  "vol", "val", "oi", 
        "chg_oi",   "ts", "cont"
    ]


    # 3. Clean up the data
    # Convert date columns to proper datetime format
    df['expdt'] = pd.to_datetime(df['expdt'], format='%d%m%Y')
    df['ts'] = pd.to_datetime(df['ts'], format='%d/%b/%Y')

    # Strip any remaining whitespace from string columns
    df = df.apply(lambda x: x.str.strip() if x.dtype == "object" else x)

    query = f"""
        SELECT sym, stk, lot, opt, cls, expdt, dt, cash, oi
        FROM tblfo
        WHERE opt IN ('CE', 'PE')
        AND dt  = '{tdt}'
        AND expdt IN ('{cexp}', '{nexp}')
    """
    df = pd.read_sql(query, cn)
    return df

def get_calendar_spreads(tdt, cexp, nexp, min_oi=1000, min_cls=5.0, top_n=10):
    """
    Scan for top calendar spread opportunities (CE + PE) 2-3 days before expiry.

    Strategy logic:
    - Near leg: SELL the near-expiry ATM option (premium decay fastest near expiry)
    - Far leg:  BUY the far-expiry same-strike option (protection + retains value)
    - Net debit = far_cls - near_cls  (you pay this upfront)
    - Ideal setup: near IV >> far IV (near leg overpriced due to expiry-week rush)

    Ranking score penalises distance from ATM and rewards
    low net debit relative to far-leg premium (IV edge proxy).

    Args:
        tdt     : trade date e.g. '2026-03-25'
        cexp    : near expiry  e.g. '2026-03-27'
        nexp    : far  expiry  e.g. '2026-04-28'
        min_oi  : minimum OI on near leg for liquidity
        min_cls : minimum near-leg close price (filter junk)
        top_n   : how many results to return per opt type
    """

    print(f"\n[INFO] Calendar Spread Scan  |  Trade date : {tdt}")
    print(f"[INFO] Near expiry : {cexp}  |  Far expiry : {nexp}")
    print(f"[INFO] Filters     : min_oi={min_oi}  min_cls={min_cls}  top_n={top_n}")

    # ------------------------------------------------------------------
    # 1. Fetch CE + PE for both expiries in one shot
    # ------------------------------------------------------------------

    df=getDataB(tdt,cexp,nexp)



    if df.empty:
        print("[WARN] No data fetched. Check date / expiry values.")
        return pd.DataFrame(), pd.DataFrame()

    df['dt']    = pd.to_datetime(df['dt'])
    df['expdt'] = pd.to_datetime(df['expdt'])

    print(f"[INFO] Rows fetched: {len(df)}")

    cexp_ts = pd.Timestamp(cexp)
    nexp_ts = pd.Timestamp(nexp)

    results = {}

    for opt_type in ['CE', 'PE']:
        print(f"\n--- Processing {opt_type} ---")

        sub = df[df['opt'] == opt_type].copy()

        near  = sub[sub['expdt'] == cexp_ts].copy()
        far   = sub[sub['expdt'] == nexp_ts].copy()

        print(f"[INFO] Near rows: {len(near)}  |  Far rows: {len(far)}")

        if near.empty or far.empty:
            print(f"[WARN] Skipping {opt_type} — one expiry has no data.")
            results[opt_type] = pd.DataFrame()
            continue

        # ------------------------------------------------------------------
        # 2. Find ATM strike per symbol on the near leg
        # ------------------------------------------------------------------
        near['atm_diff'] = abs(near['stk'] - near['cash'])
        atm_near = near.loc[
            near.groupby('sym')['atm_diff'].idxmin()
        ].copy()

        print(f"[INFO] ATM near-leg rows: {len(atm_near)}")

        # ------------------------------------------------------------------
        # 3. Merge near ATM with matching far-expiry strike
        # ------------------------------------------------------------------
        merged = pd.merge(
            atm_near,
            far[['sym', 'stk', 'lot', 'cls', 'oi']],
            on=['sym', 'stk', 'lot'],
            suffixes=('_near', '_far')
        )

        if merged.empty:
            print(f"[WARN] No matching strikes across expiries for {opt_type}.")
            results[opt_type] = pd.DataFrame()
            continue

        # ------------------------------------------------------------------
        # 4. Calculations
        # ------------------------------------------------------------------
        merged['net_debit']   = merged['cls_far'] - merged['cls_near']
        merged['total_cost']  = merged['net_debit'] * merged['lot']

        # Distance from ATM in % — lower is better
        merged['dist_pct'] = abs(
            (merged['stk'] - merged['cash']) / merged['cash']
        ) * 100

        # IV Edge Proxy: how cheap is the far leg relative to the near leg?
        # Lower ratio = near leg is pricier relative to far = better edge
        # Capped to avoid div-by-zero
        merged['iv_edge_ratio'] = merged['cls_near'] / merged['cls_far'].clip(lower=0.01)

        # Quality score: lower dist_pct is good, higher iv_edge_ratio is good
        # Normalise both to 0-1 and combine
        merged['score'] = (
            merged['iv_edge_ratio'] * 0.6          # IV edge weight
            - merged['dist_pct']    * 0.4          # penalty for OTM
        )

        # ------------------------------------------------------------------
        # 5. Filters
        # ------------------------------------------------------------------
        final = merged[
            (merged['oi_near']   >= min_oi)  &   # liquidity near leg
            (merged['oi_far']    >= min_oi)  &   # liquidity far leg
            (merged['cls_near']  >= min_cls) &   # avoid junk near leg
            (merged['cls_far']   >= min_cls) &   # avoid junk far leg
            (merged['net_debit'] > 0)            # valid debit calendar
        ].copy()

        # ------------------------------------------------------------------
        # 6. Rank and pick top N
        # ------------------------------------------------------------------
        final = final.sort_values('score', ascending=False).head(top_n)

        print(f"[INFO] {opt_type} tradable setups after filter: {len(final)}")
        results[opt_type] = final

    # ------------------------------------------------------------------
    # 7. Format output columns
    # ------------------------------------------------------------------
    output_cols = [
        'sym', 'cash', 'stk',
        'cls_near', 'oi_near',
        'cls_far',  'oi_far',
        'net_debit', 'total_cost',
        'dist_pct',  'iv_edge_ratio', 'score'
    ]

    for opt_type in ['CE', 'PE']:
        df_out = results.get(opt_type, pd.DataFrame())
        if not df_out.empty:
            results[opt_type] = df_out[[c for c in output_cols if c in df_out.columns]]

    return results.get('CE', pd.DataFrame()), results.get('PE', pd.DataFrame())


def print_results(df, label):
    if df.empty:
        print(f"\n[{label}] No setups found.")
        return
    pd.set_option('display.float_format', '{:.2f}'.format)
    pd.set_option('display.max_columns', 20)
    pd.set_option('display.width', 180)
    print(f"\n{'='*90}")
    print(f"  TOP CALENDAR SPREADS — {label}")
    print(f"{'='*90}")
    print(df.to_string(index=False))


# ------------------------------------------------------------------
# ▶️  RUN
# ------------------------------------------------------------------
if __name__ == "__main__":
    tdt,cexp,nexp  = '2026-03-20','2026-03-30','2026-04-28'
    tdt,cexp,nexp  = '2025-12-24','2025-12-30','2026-01-27'    

    ce_df, pe_df = get_calendar_spreads(
        tdt, cexp, nexp,
        min_oi=500,
        min_cls=5.0,
        top_n=10
    )

    print_results(ce_df, "CALL (CE)")
    print_results(pe_df, "PUT  (PE)")

    if not ce_df.empty:
        ce_df.to_csv("cal_CE.csv", index=False)
        print("\n[INFO] Saved cal_CE.csv")

    if not pe_df.empty:
        pe_df.to_csv("cal_PE.csv", index=False)
        print("\n[INFO] Saved cal_PE.csv")
