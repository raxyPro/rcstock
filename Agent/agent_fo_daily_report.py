import pandas as pd
import srv_db_sql as sdb

pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', None)
pd.set_option('display.max_rows', None)


# ============================================================
# 1. GET SPOT SUMMARY
# ============================================================
def get_spot_summary(conn, date, symbol="NIFTY"):
    q = f"SELECT * FROM tblyahoo WHERE dt='{date}'"
    df = pd.read_sql_query(q, conn)

    if df.empty:
        print(f"No spot data found for {date}")
        return None

    row = df.iloc[0]
    open_, high_, low_, close_ = row['opn'], row['hgh'], row['low'], row['cls']

    print(f"\n=== SPOT SUMMARY ({symbol}) on {date} ===")
    print(f"Open: {open_} High: {high_} Low: {low_} Close: {close_}")
    print(f"Movement (High - Close): {high_ - close_}")
    print(f"Performance (Close - Open): {close_ - open_}")
    print("====================================================")

    return close_


# ============================================================
# 2. FETCH OPTION DATA FOR A SPECIFIC EXPIRY
# ============================================================
def fetch_option_data(conn, date, expiry):
    sql = f"""
        SELECT dt, sym, expdt, typ, stk, opn, hgh, low, cls, oi, chg_oi
        FROM nifty
        WHERE dt = '{date}'
        AND expdt = '{expiry}'
    """
    df = pd.read_sql_query(sql, conn)
    return df


# ============================================================
# 3. BUILD OPTION CHAIN (CE+PE MERGED)
# ============================================================
def build_option_chain(df, underlying_price):
    ce = df[df['typ'] == 'CE'].copy()
    pe = df[df['typ'] == 'PE'].copy()

    if ce.empty or pe.empty:
        return None

    # Compute CE metrics
    ce['move'] = ce['hgh'] - ce['low']
    ce['perf'] = ce['cls'] - ce['opn']

    # Compute PE metrics
    pe['move'] = pe['hgh'] - pe['low']
    pe['perf'] = pe['cls'] - pe['opn']

    # Merge on strike (CE + PE)
    chain = ce.merge(
        pe,
        on=['stk'],
        suffixes=('_ce', '_pe'),
        how='inner'
    )

    # Remove invalid/zero strikes
    chain = chain[
        (chain['opn_ce'] > 0) &
        (chain['cls_ce'] > 0) &
        (chain['opn_pe'] > 0) &
        (chain['cls_pe'] > 0)
    ]

    if chain.empty:
        return None

    # Combined CE+PE price
    chain['comb_open'] = chain['opn_ce'] + chain['opn_pe']
    chain['comb_close'] = chain['cls_ce'] + chain['cls_pe']
    chain['comb_diff'] = chain['comb_close'] - chain['comb_open']

    return chain


# ============================================================
# 4. FILTER CHAIN — ONLY ATM ± 10 STRIKES
# ============================================================
def filter_chain_by_atm(chain, underlying_price, strike_step=50, num_strikes=10):
    atm = round(underlying_price / strike_step) * strike_step
    lower = atm - strike_step * num_strikes
    upper = atm + strike_step * num_strikes
    return chain[(chain['stk'] >= lower) & (chain['stk'] <= upper)].sort_values(by='stk')


# ============================================================
# 5. COMPUTE HIGHEST OI STRIKE FOR AN EXPIRY
# ============================================================
def compute_highest_oi(df):
    oi_grp = (
        df.groupby("stk")["oi"]
        .sum()
        .reset_index()
        .sort_values("oi", ascending=False)
    )
    return oi_grp.iloc[0]["stk"], oi_grp.iloc[0]["oi"]


# ============================================================
# 6. DISPLAY CHAIN
# ============================================================
def display_chain(chain, date, expiry, symbol):

    cols = [
        'stk',

        # CE Prices
        'opn_ce', 'hgh_ce', 'low_ce', 'cls_ce',
        'move_ce', 'perf_ce',
        'oi_ce', 'chg_oi_ce',

        # PE Prices
        'opn_pe', 'hgh_pe', 'low_pe', 'cls_pe',
        'move_pe', 'perf_pe',
        'oi_pe', 'chg_oi_pe',

        # Combined CE+PE
        'comb_open', 'comb_close', 'comb_diff'
    ]

    print(f"\n================== OPTION CHAIN ==================")
    print(f"Date: {date} | Expiry: {expiry} | Symbol: {symbol}")
    print("===================================================")
    print(chain[cols].sort_values(by='stk'))


# ============================================================
# 7. SEPARATE: SUMMARY TABLE FOR MAX OI PER EXPIRY
# ============================================================
def generate_max_oi_report():
    DB_NAME = "nse_fo.db"
    TABLE_NAME = "nifty"

    conn = sdb.getConn(DB_NAME)

    q_exp = f"SELECT DISTINCT expdt FROM {TABLE_NAME} ORDER BY expdt;"
    df_exp = pd.read_sql_query(q_exp, conn)

    results = []

    for exp in df_exp['expdt']:

        q = f"""
            SELECT typ, stk, oi
            FROM {TABLE_NAME}
            WHERE expdt = '{exp}' AND oi IS NOT NULL
        """
        df = pd.read_sql_query(q, conn)

        if df.empty:
            continue

        ce = df[df['typ'] == 'CE']
        pe = df[df['typ'] == 'PE']

        # highest CE
        ce_strike = ce.sort_values("oi", ascending=False).iloc[0]["stk"] if not ce.empty else None
        ce_oi = ce.sort_values("oi", ascending=False).iloc[0]["oi"] if not ce.empty else None

        # highest PE
        pe_strike = pe.sort_values("oi", ascending=False).iloc[0]["stk"] if not pe.empty else None
        pe_oi = pe.sort_values("oi", ascending=False).iloc[0]["oi"] if not pe.empty else None

        results.append({
            "expiry": exp,
            "max_ce_strike": ce_strike,
            "max_ce_oi": ce_oi,
            "max_pe_strike": pe_strike,
            "max_pe_oi": pe_oi,
        })

    conn.close()

    out_df = pd.DataFrame(results)

    print("\n=========== MAX OI SUMMARY (CALL & PUT) ===========")
    print(out_df.to_string(index=False))
    print("====================================================\n")

    return out_df


# ============================================================
# MAIN RUNNER
# ============================================================
def run_option_chain(today_date, expiries, symbol="NIFTY"):

    nse_conn = sdb.getConn("nse_cash.db")
    fo_conn = sdb.getConn("nse_fo.db")

    # SPOT SUMMARY
    underlying = get_spot_summary(nse_conn, today_date, symbol)
    if underlying is None:
        return

    # PROCESS EXPIRIES
    for expiry in expiries:
        df = fetch_option_data(fo_conn, today_date, expiry)

        if df.empty:
            print(f"\nNo options data for expiry {expiry}")
            continue

        chain = build_option_chain(df, underlying)
        if chain is None or chain.empty:
            print(f"\nIncomplete chain for expiry {expiry}")
            continue

        chain = filter_chain_by_atm(chain, underlying)

        display_chain(chain, today_date, expiry, symbol)

        # Highest OI Strike
        top_strike, top_oi = compute_highest_oi(df)
        print(f"\n>>> Highest OI Strike for {expiry}: {top_strike} (OI={top_oi})")
        print("----------------------------------------------------------")


# ============================================================
# RUN (ENTRY POINT)
# ============================================================
if __name__ == "__main__":

    expiries = [
        '2025-12-23','2025-12-30','2026-01-27','2026-02-24',
        '2026-03-31','2026-04-28','2026-05-26','2026-06-30',
        '2026-07-28','2026-08-25','2026-09-29','2026-10-27',
        '2026-11-24','2026-12-29'
    ]

    run_option_chain("2025-12-18", expiries, "NIFTY")
    generate_max_oi_report()
