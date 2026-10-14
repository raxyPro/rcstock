# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import warnings
import pandas as pd
import srv_mysql as aq

# ============================================================
# SUPPRESS PANDAS DBAPI WARNING
# ============================================================
warnings.filterwarnings(
    "ignore",
    message="pandas only supports SQLAlchemy connectable.*",
    category=UserWarning
)

conn = aq.getConn()

pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', None)
pd.set_option('display.max_rows', None)


# ============================================================
# 1. GET EXPIRIES FROM tbl_fo_dates
# ============================================================
def get_expiries(conn, symbol="NIFTY", greater_than_date="2026-05-09"):
    sql = f"""
        SELECT DISTINCT expdt
        FROM tbl_fo_dates
        WHERE sym = '{symbol}'
          AND expdt > '{greater_than_date}'
        ORDER BY expdt
    """

    df = pd.read_sql_query(sql, conn)

    if df.empty:
        return []

    df['expdt'] = pd.to_datetime(df['expdt']).dt.strftime('%Y-%m-%d')

    return df['expdt'].tolist()


# ============================================================
# 2. GET CASH OPEN / CLOSE FROM tblyahoo
# ============================================================
def get_cash_data(conn, trade_date, symbol="NIFTY"):
    sql = f"""
        SELECT
            opn AS copn,
            cls AS ccls
        FROM tblyahoo
        WHERE sym = '{symbol}'
          AND dt = '{trade_date}'
        LIMIT 1
    """

    df = pd.read_sql_query(sql, conn)

    if df.empty:
        raise ValueError(
            f"No cash data found in tblyahoo for symbol={symbol}, date={trade_date}"
        )

    copn = float(df.iloc[0]['copn'])
    ccls = float(df.iloc[0]['ccls'])
    cash_move = ccls - copn

    return copn, ccls, cash_move


# ============================================================
# 3. FETCH OPTION DATA FROM tblfo
# ============================================================
def fetch_option_data(conn, trade_date, expiry, symbol="NIFTY"):
    sql = f"""
        SELECT
            sym,
            expdt,
            opt,
            stk,
            opn,
            hgh,
            low,
            cls,
            oi,
            chg_oi
        FROM tblfo
        WHERE dt = '{trade_date}'
          AND sym = '{symbol}'
          AND expdt = '{expiry}'
          AND opt IN ('CE', 'PE')
          AND stk IS NOT NULL
        ORDER BY stk, opt
    """

    df = pd.read_sql_query(sql, conn)

    if df.empty:
        return df

    df['expdt'] = pd.to_datetime(df['expdt']).dt.strftime('%Y-%m-%d')

    return df


# ============================================================
# 4. ADD OI RANK
# rank 1 = highest OI
# ============================================================
def add_oi_rank(df):
    df = df.copy()

    df['oi_rank'] = (
        df.groupby(['expdt', 'opt'])['oi']
        .rank(method='dense', ascending=False)
        .astype('Int64')
    )

    return df


# ============================================================
# 5. BUILD OPTION CHAIN FOR ONE EXPIRY
# ============================================================
def build_option_chain_for_expiry(df, copn, ccls, cash_move):
    if df.empty:
        return None

    df = add_oi_rank(df)

    ce = df[df['opt'] == 'CE'].copy()
    pe = df[df['opt'] == 'PE'].copy()

    if ce.empty or pe.empty:
        return None

    ce = ce.rename(columns={
        'sym': 'symbol',
        'expdt': 'expiry',
        'oi_rank': 'call_oi_rank',
        'chg_oi': 'call_oi_chg',
        'oi': 'call_oi',
        'cls': 'call_cls',
        'hgh': 'call_high',
        'low': 'call_low',
        'opn': 'call_opn',
        'stk': 'strike'
    })

    pe = pe.rename(columns={
        'sym': 'symbol',
        'expdt': 'expiry',
        'oi_rank': 'put_oi_rank',
        'chg_oi': 'put_oi_chg',
        'oi': 'put_oi',
        'cls': 'put_cls',
        'hgh': 'put_high',
        'low': 'put_low',
        'opn': 'put_opn',
        'stk': 'strike'
    })

    ce_cols = [
        'symbol',
        'expiry',
        'call_oi_rank',
        'call_oi_chg',
        'call_oi',
        'call_cls',
        'call_high',
        'call_low',
        'call_opn',
        'strike'
    ]

    pe_cols = [
        'expiry',
        'put_oi_rank',
        'put_oi_chg',
        'put_oi',
        'put_cls',
        'put_high',
        'put_low',
        'put_opn',
        'strike'
    ]

    ce = ce[ce_cols]
    pe = pe[pe_cols]

    chain = ce.merge(
        pe,
        on=['expiry', 'strike'],
        how='inner'
    )

    if chain.empty:
        return None

    chain = chain[
        (chain['call_opn'] > 0) &
        (chain['call_cls'] > 0) &
        (chain['put_opn'] > 0) &
        (chain['put_cls'] > 0)
    ]

    if chain.empty:
        return None

    # ========================================================
    # ADD CASH COLUMNS
    # ========================================================
    chain['copn'] = copn
    chain['ccls'] = ccls
    chain['cash_move'] = cash_move

    # ========================================================
    # ADD OPTION MOVEMENT COLUMNS
    # ========================================================
    chain['call_move'] = chain['call_cls'] - chain['call_opn']
    chain['put_move'] = chain['put_cls'] - chain['put_opn']

    # Avoid duplicate strike column in CSV
    chain['call_strike'] = chain['strike']
    chain['put_strike'] = chain['strike']

    chain = chain.sort_values(['expiry', 'strike'])

    final_cols = [
        'symbol',
        'expiry',

        'copn',
        'ccls',
        'cash_move',

        'call_oi_rank',
        'call_oi_chg',
        'call_oi',
        'call_cls',
        'call_high',
        'call_low',
        'call_opn',
        'call_move',
        'call_strike',

        'put_oi_rank',
        'put_oi_chg',
        'put_oi',
        'put_cls',
        'put_high',
        'put_low',
        'put_opn',
        'put_move',
        'put_strike'
    ]

    return chain[final_cols]


# ============================================================
# 6. GENERATE ONE CSV FOR ALL EXPIRIES
# ============================================================
def generate_option_chain_csv(
    conn,
    trade_date,
    expiries,
    symbol="NIFTY",
    output_file="option_chain.csv",
    show_skipped=False
):
    all_chains = []
    skipped_expiries = []

    # Read cash data once for the trade date
    copn, ccls, cash_move = get_cash_data(
        conn=conn,
        trade_date=trade_date,
        symbol=symbol
    )

    print("\nCash Data")
    print("--------------------------------------------------")
    print(f"Symbol    : {symbol}")
    print(f"Date      : {trade_date}")
    print(f"Cash Open : {copn}")
    print(f"Cash Close: {ccls}")
    print(f"Cash Move : {cash_move}")
    print("--------------------------------------------------")

    for expiry in expiries:
        df = fetch_option_data(conn, trade_date, expiry, symbol)

        chain = build_option_chain_for_expiry(
            df=df,
            copn=copn,
            ccls=ccls,
            cash_move=cash_move
        )

        if chain is None or chain.empty:
            skipped_expiries.append(expiry)

            if show_skipped:
                print(f"Skipped incomplete CE/PE chain for expiry {expiry}")

            continue

        all_chains.append(chain)

    if not all_chains:
        print("No valid option-chain data found.")
        return pd.DataFrame()

    final_df = pd.concat(all_chains, ignore_index=True)

    final_df.to_csv(output_file, index=False)

    print("\nOption-chain CSV generated successfully.")
    print(f"File: {output_file}")
    print(f"Symbol: {symbol}")
    print(f"Trade date: {trade_date}")
    print(f"Expiries processed: {len(all_chains)}")
    print(f"Expiries skipped: {len(skipped_expiries)}")

    if show_skipped and skipped_expiries:
        print("\nSkipped expiries:")
        print(skipped_expiries)

    return final_df


# ============================================================
# RUN ENTRY POINT
# ============================================================
if __name__ == "__main__":

    symbol = "NIFTY"
    trade_date = "2026-05-08"
    expiry_after = "2026-05-09"

    expiries = get_expiries(
        conn=conn,
        symbol=symbol,
        greater_than_date=expiry_after
    )

    print("\nExpiries found:")
    print(expiries)

    output_file = str(agent_env.OUTPUT_DIR / f"{symbol}_option_chain_{trade_date}.csv")

    option_chain_df = generate_option_chain_csv(
        conn=conn,
        trade_date=trade_date,
        expiries=expiries,
        symbol=symbol,
        output_file=output_file,
        show_skipped=False
    )

    print("\nPreview:")
    print(option_chain_df.head(20).to_string(index=False))

    conn.close()