# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import pandas as pd
import numpy as np
from typing import List, Optional, Tuple
import srv_mysql as sdata
import srv_config as ac


# =========================================================
# 1) FETCH
# =========================================================
def build_tblfo_query(tdt: str, cexp: str, nexp: str) -> str:
    return f"""
        SELECT sym, stk, lot, opt, cls, expdt, dt, cash, oi
        FROM tblfo
        WHERE opt IN ('CE', 'PE', 'XX')
          AND dt = '{tdt}'
          AND expdt IN ('{cexp}', '{nexp}')
    """


def fetch_tblfo_dataframe(
    tdt: str,
    cexp: str,
    nexp: str,
    *,
    engine=None,
    cache_csv_path: Optional[str] = None,
    save_cache: bool = True,
    read_cache: bool = False,
) -> pd.DataFrame:
    if cache_csv_path and read_cache:
        return pd.read_csv(cache_csv_path)

    if engine is None:
        engine = sdata.getEngine()

    query = build_tblfo_query(tdt, cexp, nexp)
    df = pd.read_sql(query, engine)

    if cache_csv_path and save_cache:
        df.to_csv(cache_csv_path, index=False)

    return df


# =========================================================
# 2) CLEAN
# =========================================================
def clean_tblfo_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["expdt"] = pd.to_datetime(df["expdt"])
    df["dt"] = pd.to_datetime(df["dt"])

    num_cols = ["stk", "lot", "cls", "cash", "oi"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=["sym", "stk", "opt", "cls", "expdt", "cash"])
    return df


# =========================================================
# 3) BUILD RAW CALENDAR DEAL DETAILS
# =========================================================
def get_futures_by_expiry(df: pd.DataFrame, expdt: pd.Timestamp, out_col: str) -> pd.DataFrame:
    fut = (
        df[(df["opt"] == "XX") & (df["expdt"] == expdt)]
        .groupby("sym", as_index=False)
        .agg(**{out_col: ("cls", "first")})
    )
    return fut


def get_option_chain_by_expiry(df: pd.DataFrame, expdt: pd.Timestamp, prefix: str) -> pd.DataFrame:
    opt_df = df[(df["expdt"] == expdt) & (df["opt"].isin(["CE", "PE"]))].copy()

    return opt_df.rename(
        columns={
            "cls": f"{prefix}_cls",
            "oi": f"{prefix}_oi",
            "cash": f"{prefix}_spot",
            "lot": f"{prefix}_lot",
        }
    )


def merge_calendar_legs(
    near_df: pd.DataFrame,
    far_df: pd.DataFrame,
    near_fut: pd.DataFrame,
    far_fut: pd.DataFrame,
) -> pd.DataFrame:
    cal = pd.merge(
        near_df[["sym", "stk", "opt", "near_cls", "near_oi", "near_spot", "near_lot"]],
        far_df[["sym", "stk", "opt", "far_cls", "far_oi", "far_spot", "far_lot"]],
        on=["sym", "stk", "opt"],
        how="inner",
    )

    cal = cal.merge(near_fut, on="sym", how="left")
    cal = cal.merge(far_fut, on="sym", how="left")

    cal = cal[cal["near_lot"] == cal["far_lot"]].copy()
    cal["cash"] = cal["near_spot"]
    cal["lot"] = cal["near_lot"]

    return cal


def add_calendar_metrics(cal: pd.DataFrame) -> pd.DataFrame:
    out = cal.copy()

    out["fut_spread"] = out["far_fut"] - out["near_fut"]
    out["near_basis"] = out["near_fut"] - out["cash"]
    out["far_basis"] = out["far_fut"] - out["cash"]

    out["net_debit"] = out["far_cls"] - out["near_cls"]
    out["spread_value"] = out["net_debit"] * out["lot"]

    out["min_oi"] = out[["near_oi", "far_oi"]].min(axis=1)
    out["oi_ratio"] = np.where(out["far_oi"] > 0, out["near_oi"] / out["far_oi"], np.nan)

    out["atm_diff"] = (out["stk"] - out["cash"]).abs()
    out["moneyness_pct"] = np.where(
        out["cash"] != 0,
        ((out["stk"] - out["cash"]) / out["cash"]) * 100,
        np.nan,
    )

    return out


def get_calendar_deal_details(
    df: pd.DataFrame,
    cexp: str,
    nexp: str,
) -> pd.DataFrame:
    df = clean_tblfo_dataframe(df)
    cexp_dt = pd.to_datetime(cexp)
    nexp_dt = pd.to_datetime(nexp)

    near_fut = get_futures_by_expiry(df, cexp_dt, "near_fut")
    far_fut = get_futures_by_expiry(df, nexp_dt, "far_fut")

    near_df = get_option_chain_by_expiry(df, cexp_dt, "near")
    far_df = get_option_chain_by_expiry(df, nexp_dt, "far")

    cal = merge_calendar_legs(near_df, far_df, near_fut, far_fut)
    cal = add_calendar_metrics(cal)

    return cal


# =========================================================
# 4) RANKING
# =========================================================
def split_call_put_deals(
    cal: pd.DataFrame,
    *,
    min_oi_cutoff: int = 100,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    call_cal = cal.query("opt == 'CE' and stk >= cash").copy()
    put_cal = cal.query("opt == 'PE' and stk <= cash").copy()

    call_cal = call_cal[call_cal["min_oi"] >= min_oi_cutoff].copy()
    put_cal = put_cal[put_cal["min_oi"] >= min_oi_cutoff].copy()

    return call_cal, put_cal


def create_calendar_dataframes(
    df: pd.DataFrame,
    cexp: str,
    nexp: str,
    *,
    min_oi_cutoff: int = 100,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    cal = get_calendar_deal_details(df, cexp, nexp)
    call_cal, put_cal = split_call_put_deals(cal, min_oi_cutoff=min_oi_cutoff)
    return call_cal, put_cal


def add_trade_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        out = df.copy()
        out["debit_pct"] = pd.Series(dtype="float64")
        out["moneyness_abs"] = pd.Series(dtype="float64")
        return out

    out = df.copy()

    cash = pd.to_numeric(out["cash"], errors="coerce")
    net_debit = pd.to_numeric(out["net_debit"], errors="coerce")
    out["debit_pct"] = np.where(cash.notna() & (cash != 0), net_debit / cash, np.nan)

    moneyness_pct = pd.to_numeric(out["moneyness_pct"], errors="coerce")
    out["moneyness_abs"] = moneyness_pct.abs()

    return out


def apply_trade_filters(
    df: pd.DataFrame,
    *,
    max_moneyness_pct: float = 3.0,
    min_near_cls: float = 0.05,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()

    moneyness_abs = pd.to_numeric(out["moneyness_abs"], errors="coerce")
    near_cls = pd.to_numeric(out["near_cls"], errors="coerce")

    out = out[moneyness_abs <= max_moneyness_pct].copy()
    out = out[near_cls >= min_near_cls].copy()

    return out


def add_trade_score(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        out = df.copy()
        out["trade_score"] = pd.Series(dtype="float64")
        return out

    out = df.copy()

    atm_diff = pd.to_numeric(out["atm_diff"], errors="coerce").fillna(np.inf)
    debit_pct = pd.to_numeric(out["debit_pct"], errors="coerce").fillna(np.inf)
    min_oi = pd.to_numeric(out["min_oi"], errors="coerce").fillna(-np.inf)
    oi_ratio = pd.to_numeric(out["oi_ratio"], errors="coerce")
    ratio_diff = (oi_ratio - 1.0).abs().fillna(np.inf)
    moneyness_abs = pd.to_numeric(out["moneyness_abs"], errors="coerce").fillna(np.inf)

    atm_score = 1.0 - atm_diff.rank(pct=True, ascending=True)
    debit_score = 1.0 - debit_pct.rank(pct=True, ascending=True)
    oi_score = min_oi.rank(pct=True, ascending=True)
    ratio_score = 1.0 - ratio_diff.rank(pct=True, ascending=True)
    moneyness_score = 1.0 - moneyness_abs.rank(pct=True, ascending=True)

    out["trade_score"] = (
        0.40 * atm_score.fillna(0.0)
        + 0.25 * debit_score.fillna(0.0)
        + 0.15 * oi_score.fillna(0.0)
        + 0.05 * ratio_score.fillna(0.0)
        + 0.15 * moneyness_score.fillna(0.0)
    )

    return out


def add_ranking(
    df: pd.DataFrame,
    *,
    max_moneyness_pct: float = 3.0,
    min_near_cls: float = 0.05,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = add_trade_derived_columns(df)
    out = apply_trade_filters(out, max_moneyness_pct=max_moneyness_pct, min_near_cls=min_near_cls)
    out = add_trade_score(out)

    return out.sort_values(
        ["trade_score", "min_oi", "atm_diff", "debit_pct"],
        ascending=[False, False, True, True],
    ).copy()


def rank_calendar_deals(
    df: pd.DataFrame,
    *,
    max_moneyness_pct: float = 3.0,
    min_near_cls: float = 0.05,
) -> pd.DataFrame:
    return add_ranking(df, max_moneyness_pct=max_moneyness_pct, min_near_cls=min_near_cls)


def get_top_trades(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    if df.empty or top_n <= 0:
        return df.head(0).copy()
    return df.head(top_n).copy()


# =========================================================
# 5) OUTPUT
# =========================================================
def get_output_columns() -> List[str]:
    return [
        "sym",
        "opt",
        "cash",
        "near_fut",
        "far_fut",
        "fut_spread",
        "near_basis",
        "far_basis",
        "stk",
        "lot",
        "near_cls",
        "far_cls",
        "net_debit",
        "debit_pct",
        "spread_value",
        "near_oi",
        "far_oi",
        "min_oi",
        "oi_ratio",
        "trade_score",
        "atm_diff",
        "moneyness_abs",
        "moneyness_pct",
    ]


def print_top_deals(title: str, df: pd.DataFrame, cols: List[str], top_n: int = 10) -> None:
    print(f"\n================ {title} ================\n")
    if df.empty:
        print("No trades found")
    else:
        print(df[cols].head(top_n).to_string(index=False))


def report_top_deals(
    call_cal: pd.DataFrame,
    put_cal: pd.DataFrame,
    *,
    cols: Optional[List[str]] = None,
    top_n: int = 10,
) -> None:
    if cols is None:
        cols = get_output_columns()
    print_top_deals(f"TOP {top_n} CALL TRADES", call_cal, cols, top_n=top_n)
    print_top_deals(f"TOP {top_n} PUT TRADES", put_cal, cols, top_n=top_n)


def report_first_trade_per_symbol(
    call_cal: pd.DataFrame,
    put_cal: pd.DataFrame,
    *,
    cols: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    if cols is None:
        cols = get_output_columns()

    call_first = call_cal[call_cal["stk"] > call_cal["cash"]].groupby("sym", as_index=False).first()
    put_first = put_cal[put_cal["stk"] < put_cal["cash"]].groupby("sym", as_index=False).first()

    print_top_deals("FIRST CALL TRADE PER SYMBOL", call_first, cols, top_n=len(call_first))
    print_top_deals("FIRST PUT TRADE PER SYMBOL", put_first, cols, top_n=len(put_first))

    return call_first, put_first


def save_top_deals(
    out_dir: str,
    call_top: pd.DataFrame,
    put_top: pd.DataFrame,
    cols: List[str],
) -> None:
    call_top[cols].to_csv(out_dir + "top_10_call_calendar.csv", index=False)
    put_top[cols].to_csv(out_dir + "top_10_put_calendar.csv", index=False)


# =========================================================
# 6) MAIN WRAPPER
# =========================================================
def cal_deals(
    tdt: str,
    cexp: str,
    nexp: str,
    *,
    min_oi_cutoff: int = 100,
    max_moneyness_pct: float = 3.0,
    min_near_cls: float = 0.05,
    top_n_trade: int = 10,
    engine=None,
    cache_csv_path: Optional[str] = None,
    save_cache: bool = True,
    read_cache: bool = False,
) -> Tuple[pd.DataFrame, pd.DataFrame, List[str]]:
    df = fetch_tblfo_dataframe(
        tdt,
        cexp,
        nexp,
        engine=engine,
        cache_csv_path=cache_csv_path,
        save_cache=save_cache,
        read_cache=read_cache,
    )

    # part 1: get all details
    cal = get_calendar_deal_details(df, cexp, nexp)

    # part 2: split + rank
    call_cal, put_cal = split_call_put_deals(cal, min_oi_cutoff=min_oi_cutoff)
    call_ranked = rank_calendar_deals(
        call_cal,
        max_moneyness_pct=max_moneyness_pct,
        min_near_cls=min_near_cls,
    )
    put_ranked = rank_calendar_deals(
        put_cal,
        max_moneyness_pct=max_moneyness_pct,
        min_near_cls=min_near_cls,
    )

    top_call = get_top_trades(call_ranked, top_n=top_n_trade)
    top_put = get_top_trades(put_ranked, top_n=top_n_trade)

    cols = get_output_columns()
    return top_call, top_put, cols


def main() -> None:
    tdt, cexp, nexp = "2026-04-20", "2026-04-28", "2026-05-26"

    df = fetch_tblfo_dataframe(
        tdt,
        cexp,
        nexp,
        cache_csv_path=ac.temp_dir + "temp.csv",
        save_cache=True,
        read_cache=False,
    )

    call_raw, put_raw = create_calendar_dataframes(df, cexp, nexp, min_oi_cutoff=100)
    call_ranked = add_ranking(call_raw, max_moneyness_pct=3.0, min_near_cls=0.05)
    put_ranked = add_ranking(put_raw, max_moneyness_pct=3.0, min_near_cls=0.05)

    cols = get_output_columns()
    report_top_deals(call_ranked, put_ranked, cols=cols, top_n=10)
    report_first_trade_per_symbol(call_ranked, put_ranked, cols=cols)

    top_call = get_top_trades(call_ranked, top_n=10)
    top_put = get_top_trades(put_ranked, top_n=10)
    save_top_deals(ac.temp_dir, top_call, top_put, cols)


if __name__ == "__main__":
    main()
