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
def build_tblfo_query(tdt: str, expdt: str) -> str:
    return f"""
        SELECT sym, lot, opt, cls, expdt, dt, cash, oi
        FROM tblfo
        WHERE opt = 'XX'
          AND dt = '{tdt}'
          AND expdt = '{expdt}'
    """


def fetch_tblfo_dataframe(
    tdt: str,
    expdt: str,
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

    query = build_tblfo_query(tdt, expdt)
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

    num_cols = ["lot", "cls", "cash", "oi"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=["sym", "lot", "cls", "cash", "oi", "dt", "expdt"])
    return df


# =========================================================
# 3) BUILD RAW CASH+FUT ARB DEAL DETAILS (NO RANKING)
# =========================================================
def create_cash_fut_dataframe(
    df: pd.DataFrame,
    expdt: str,
    *,
    min_oi_cutoff: int = 100,
    min_spread_pct: float = 0.25,
    min_days_to_expiry: int = 3,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = clean_tblfo_dataframe(df)
    expdt_dt = pd.to_datetime(expdt)
    out = out[(out["opt"] == "XX") & (out["expdt"] == expdt_dt)].copy()

    if out.empty:
        return out

    out["fut"] = out["cls"]
    out["spread"] = out["fut"] - out["cash"]
    out["spread_pct"] = np.where(out["cash"] != 0, (out["spread"] / out["cash"]) * 100, np.nan)

    out["days_to_expiry"] = (out["expdt"] - out["dt"]).dt.days
    out["annualized_spread_pct"] = np.where(
        (out["cash"] != 0) & (out["days_to_expiry"] > 0),
        (out["spread"] / out["cash"]) * (365 / out["days_to_expiry"]) * 100,
        np.nan,
    )

    out["trade_value_cash"] = out["cash"] * out["lot"]
    out["trade_value_fut"] = out["fut"] * out["lot"]
    out["gross_spread_value"] = out["spread"] * out["lot"]

    out = out[
        (out["cash"] > 0)
        & (out["fut"] > 0)
        & (out["lot"] > 0)
        & (out["oi"] >= min_oi_cutoff)
        & (out["spread"] > 0)
        & (out["spread_pct"] >= min_spread_pct)
        & (out["days_to_expiry"] >= min_days_to_expiry)
    ].copy()

    return out


# =========================================================
# 4) RANKING
# =========================================================
def add_ranking(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        out = df.copy()
        out["trade_score"] = pd.Series(dtype="float64")
        return out

    out = df.copy()

    spread_pct = pd.to_numeric(out["spread_pct"], errors="coerce").fillna(-np.inf)
    ann_pct = pd.to_numeric(out["annualized_spread_pct"], errors="coerce").fillna(-np.inf)
    oi = pd.to_numeric(out["oi"], errors="coerce").fillna(-np.inf)
    gross = pd.to_numeric(out["gross_spread_value"], errors="coerce").fillna(-np.inf)

    spread_score = spread_pct.rank(pct=True, ascending=True)
    ann_score = ann_pct.rank(pct=True, ascending=True)
    oi_score = oi.rank(pct=True, ascending=True)
    gross_score = gross.rank(pct=True, ascending=True)

    out["trade_score"] = (
        0.30 * spread_score.fillna(0.0)
        + 0.30 * ann_score.fillna(0.0)
        + 0.20 * oi_score.fillna(0.0)
        + 0.20 * gross_score.fillna(0.0)
    )

    return out.sort_values(
        ["trade_score", "annualized_spread_pct", "spread_pct", "oi", "gross_spread_value"],
        ascending=[False, False, False, False, False],
    ).copy()


# =========================================================
# 5) OUTPUT
# =========================================================
def get_output_columns() -> List[str]:
    return [
        "sym",
        "dt",
        "expdt",
        "cash",
        "fut",
        "spread",
        "spread_pct",
        "annualized_spread_pct",
        "days_to_expiry",
        "oi",
        "lot",
        "trade_value_cash",
        "trade_value_fut",
        "gross_spread_value",
        "trade_score",
    ]


def report_top_deals(df: pd.DataFrame, *, cols: Optional[List[str]] = None, top_n: int = 10) -> None:
    if cols is None:
        cols = get_output_columns()

    print(f"\n================ TOP {top_n} CASH BUY + FUT SELL DEALS ================\n")
    if df.empty:
        print("No deals found")
    else:
        print(df[cols].head(top_n).to_string(index=False))


def report_first_trade_per_symbol(
    df: pd.DataFrame, *, cols: Optional[List[str]] = None
) -> pd.DataFrame:
    if cols is None:
        cols = get_output_columns()

    print("\n================ FIRST DEAL PER SYMBOL ================\n")
    if df.empty:
        print("No deals found")
        return df.head(0).copy()

    first_df = df.groupby("sym", as_index=False).first()
    print(first_df[cols].to_string(index=False))
    return first_df


def save_reports(
    *,
    out_dir: str,
    top_df: pd.DataFrame,
    first_df: pd.DataFrame,
    cols: List[str],
    top_n: int = 10,
) -> None:
    top_df[cols].head(top_n).to_csv(out_dir + "top_10_cash_fut_deals.csv", index=False)
    first_df[cols].to_csv(out_dir + "first_cash_fut_trade_per_symbol.csv", index=False)


# =========================================================
# 6) MAIN
# =========================================================
def main() -> None:
    tdt, expdt = "2026-04-20", "2026-04-28"

    df = fetch_tblfo_dataframe(
        tdt,
        expdt,
        cache_csv_path=ac.temp_dir + "temp_cash_fut.csv",
        save_cache=True,
        read_cache=False,
    )

    deals = create_cash_fut_dataframe(
        df,
        expdt,
        min_oi_cutoff=100,
        min_spread_pct=0.25,
        min_days_to_expiry=3,
    )
    ranked = add_ranking(deals)

    cols = get_output_columns()
    report_top_deals(ranked, cols=cols, top_n=10)
    first_df = report_first_trade_per_symbol(ranked, cols=cols)

    save_reports(out_dir=ac.temp_dir, top_df=ranked, first_df=first_df, cols=cols, top_n=10)


if __name__ == "__main__":
    main()

