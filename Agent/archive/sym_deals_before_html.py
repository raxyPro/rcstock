# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import pandas as pd
import numpy as np
import argparse
import os
from typing import Dict, List, Optional

import srv_mysql as sdata
import srv_config as ac


# =========================================================
# 1) QUERIES
# =========================================================
def build_tblfo_query(sym: str, tdt: str, cexp: str, nexp: str) -> str:
    return f"""
        SELECT sym, stk, lot, opt, cls, expdt, dt, cash, oi
        FROM tblfo
        WHERE sym = '{sym}'
          AND opt IN ('CE', 'PE', 'XX')
          AND dt = '{tdt}'
          AND expdt IN ('{cexp}', '{nexp}')
    """


def build_tblcm_query(sym: str, tdt: str, lookback_days: int = 10) -> str:
    # NOTE: Column names in tblcm may differ by environment.
    # This query assumes: sym, dt, cls, vol. Adjust if needed.
    return f"""
        SELECT sym, dt AS date, cls AS close,tvol AS volume
        FROM tblcm
        WHERE sym = '{sym}'
          AND dt <= '{tdt}'
        ORDER BY dt DESC
        LIMIT {int(lookback_days)}
    """


# =========================================================
# 2) DB FETCH
# =========================================================
def fetch_dataframe(query: str, engine=None) -> pd.DataFrame:
    if engine is None:
        engine = sdata.getEngine()
    return pd.read_sql(query, engine)


# =========================================================
# 3) CLEANERS
# =========================================================
def clean_tblfo_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()
    out["expdt"] = pd.to_datetime(out["expdt"], errors="coerce")
    out["dt"] = pd.to_datetime(out["dt"], errors="coerce")

    num_cols = ["stk", "lot", "cls", "cash", "oi"]
    for c in num_cols:
        out[c] = pd.to_numeric(out[c], errors="coerce")

    out = out.dropna(subset=["sym", "stk", "opt", "cls", "expdt", "dt", "cash", "lot"])
    return out


def clean_tblcm_dataframe(df: pd.DataFrame, tdt: str) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    out["volume"] = pd.to_numeric(out["volume"], errors="coerce")

    tdt_dt = pd.to_datetime(tdt)
    out = out.dropna(subset=["date", "close", "volume"])
    out = out[out["date"] <= tdt_dt].copy()
    out = out.sort_values("date", ascending=True).copy()

    return out.tail(5).reset_index(drop=True)


# =========================================================
# 4) SUMMARIES
# =========================================================
def get_cash_trend_summary(cm_df: pd.DataFrame) -> Dict[str, object]:
    if cm_df.empty:
        return {
            "cash_price": np.nan,
            "price_change_pct_5d": np.nan,
            "price_trend_note": "no_data",
            "volume_trend_note": "no_data",
            "avg_volume_5d": np.nan,
            "close_series": [],
            "volume_series": [],
        }

    close = cm_df["close"].astype(float)
    vol = cm_df["volume"].astype(float)

    first_close = close.iloc[0]
    last_close = close.iloc[-1]
    cash_price = last_close

    price_change_pct_5d = np.nan
    if first_close and first_close != 0 and np.isfinite(first_close) and np.isfinite(last_close):
        price_change_pct_5d = ((last_close - first_close) / first_close) * 100

    # Simple trend notes with small tolerance to avoid noisy flips
    if np.isfinite(first_close) and np.isfinite(last_close):
        if last_close > first_close * 1.002:
            price_trend_note = "up"
        elif last_close < first_close * 0.998:
            price_trend_note = "down"
        else:
            price_trend_note = "flat"
    else:
        price_trend_note = "unknown"

    first_vol = vol.iloc[0]
    last_vol = vol.iloc[-1]
    if np.isfinite(first_vol) and np.isfinite(last_vol) and first_vol > 0:
        if last_vol > first_vol * 1.05:
            volume_trend_note = "rising"
        elif last_vol < first_vol * 0.95:
            volume_trend_note = "falling"
        else:
            volume_trend_note = "mixed"
    else:
        volume_trend_note = "unknown"

    return {
        "cash_price": float(cash_price),
        "price_change_pct_5d": float(price_change_pct_5d) if np.isfinite(price_change_pct_5d) else np.nan,
        "price_trend_note": price_trend_note,
        "volume_trend_note": volume_trend_note,
        "avg_volume_5d": float(vol.mean()) if not vol.empty else np.nan,
        "close_series": [float(x) for x in close.tolist()],
        "volume_series": [float(x) for x in vol.tolist()],
    }


def get_futures_summary(fo_df: pd.DataFrame, cexp: str, nexp: str) -> Dict[str, object]:
    if fo_df.empty:
        return {
            "near_fut": np.nan,
            "far_fut": np.nan,
            "fut_spread": np.nan,
            "near_basis": np.nan,
            "far_basis": np.nan,
            "term_structure_note": "no_data",
        }

    out = fo_df.copy()
    out["expdt"] = pd.to_datetime(out["expdt"], errors="coerce")
    cexp_dt = pd.to_datetime(cexp)
    nexp_dt = pd.to_datetime(nexp)

    fut = out[out["opt"] == "XX"].copy()
    near_fut = fut.loc[fut["expdt"] == cexp_dt, "cls"].head(1)
    far_fut = fut.loc[fut["expdt"] == nexp_dt, "cls"].head(1)

    near_fut_val = float(near_fut.iloc[0]) if not near_fut.empty else np.nan
    far_fut_val = float(far_fut.iloc[0]) if not far_fut.empty else np.nan

    cash_price = pd.to_numeric(out["cash"], errors="coerce").dropna().head(1)
    cash_val = float(cash_price.iloc[0]) if not cash_price.empty else np.nan

    fut_spread = far_fut_val - near_fut_val if np.isfinite(far_fut_val) and np.isfinite(near_fut_val) else np.nan
    near_basis = near_fut_val - cash_val if np.isfinite(near_fut_val) and np.isfinite(cash_val) else np.nan
    far_basis = far_fut_val - cash_val if np.isfinite(far_fut_val) and np.isfinite(cash_val) else np.nan

    term_structure_note = "unknown"
    if np.isfinite(fut_spread):
        if fut_spread > 0.0:
            term_structure_note = "contango"
        elif fut_spread < 0.0:
            term_structure_note = "backwardation"
        else:
            term_structure_note = "flat_curve"

    return {
        "near_fut": near_fut_val,
        "far_fut": far_fut_val,
        "fut_spread": fut_spread,
        "near_basis": near_basis,
        "far_basis": far_basis,
        "term_structure_note": term_structure_note,
    }


# =========================================================
# 5) STRIKE SELECTION
# =========================================================
def get_atm_strikes(
    fo_df: pd.DataFrame,
    cash_price: float,
    opt_type: str,
    n_strikes: int = 5,
) -> List[float]:
    if fo_df.empty or not np.isfinite(cash_price) or n_strikes <= 0:
        return []

    opt_df = fo_df[fo_df["opt"] == opt_type].copy()
    if opt_df.empty:
        return []

    strikes = pd.to_numeric(opt_df["stk"], errors="coerce").dropna()
    if strikes.empty:
        return []

    uniq = strikes.drop_duplicates().sort_values()
    abs_diff = (uniq - cash_price).abs()
    ranked = pd.DataFrame({"stk": uniq, "abs_diff": abs_diff}).sort_values("abs_diff", ascending=True)

    if opt_type == "CE":
        preferred = ranked[ranked["stk"] >= cash_price]
    elif opt_type == "PE":
        preferred = ranked[ranked["stk"] <= cash_price]
    else:
        preferred = ranked

    chosen = preferred["stk"].head(n_strikes).tolist()
    if len(chosen) < n_strikes:
        remaining = ranked[~ranked["stk"].isin(chosen)]["stk"].head(n_strikes - len(chosen)).tolist()
        chosen.extend(remaining)

    return [float(x) for x in chosen]


# =========================================================
# 6) CALENDAR SPREAD CREATION (NO RANKING)
# =========================================================
def create_calendar_spread_dataframe(
    fo_df: pd.DataFrame,
    cexp: str,
    nexp: str,
    opt_type: str,
    strike_list: List[float],
) -> pd.DataFrame:
    if fo_df.empty or not strike_list:
        return pd.DataFrame()

    out = clean_tblfo_dataframe(fo_df)
    if out.empty:
        return pd.DataFrame()

    cexp_dt = pd.to_datetime(cexp)
    nexp_dt = pd.to_datetime(nexp)

    base = out[(out["opt"] == opt_type) & (out["stk"].isin(strike_list))].copy()
    near_df = base[base["expdt"] == cexp_dt].copy()
    far_df = base[base["expdt"] == nexp_dt].copy()

    if near_df.empty or far_df.empty:
        return pd.DataFrame()

    near_df = near_df.rename(
        columns={
            "cls": "near_cls",
            "oi": "near_oi",
            "cash": "near_cash",
            "lot": "near_lot",
        }
    )
    far_df = far_df.rename(
        columns={
            "cls": "far_cls",
            "oi": "far_oi",
            "cash": "far_cash",
            "lot": "far_lot",
        }
    )

    cal = pd.merge(
        near_df[["sym", "opt", "stk", "near_cls", "near_oi", "near_cash", "near_lot"]],
        far_df[["sym", "opt", "stk", "far_cls", "far_oi", "far_cash", "far_lot"]],
        on=["sym", "opt", "stk"],
        how="inner",
    )

    if cal.empty:
        return cal

    cal = cal[cal["near_lot"] == cal["far_lot"]].copy()
    cal["cash"] = cal["near_cash"]
    cal["lot"] = cal["near_lot"]

    cal["net_debit"] = cal["far_cls"] - cal["near_cls"]
    cal["debt_amt"] = cal["net_debit"] * cal["lot"]

    cal["prem_in"] = cal["lot"] * cal["near_cls"]
    cal["prem_out"] = cal["lot"] * cal["far_cls"]
    cal["max_loss"] = cal["debt_amt"]

    cal["min_oi"] = cal[["near_oi", "far_oi"]].min(axis=1)
    cal["oi_ratio"] = np.where(cal["far_oi"] > 0, cal["near_oi"] / cal["far_oi"], np.nan)

    cal["atm_diff"] = (cal["stk"] - cal["cash"]).abs()
    cal["moneyness_pct"] = np.where(
        cal["cash"] != 0,
        ((cal["stk"] - cal["cash"]) / cal["cash"]) * 100,
        np.nan,
    )
    cal["moneyness_abs"] = pd.to_numeric(cal["moneyness_pct"], errors="coerce").abs()
    cal["debit_pct"] = np.where(cal["cash"] != 0, cal["net_debit"] / cal["cash"], np.nan)

    # Keep only sensible numeric rows
    num_keep = ["cash", "lot", "near_cls", "far_cls", "net_debit", "min_oi", "atm_diff", "debit_pct"]
    for c in num_keep:
        cal[c] = pd.to_numeric(cal[c], errors="coerce")
    cal = cal.dropna(subset=["sym", "opt", "stk", "cash", "lot", "near_cls", "far_cls"])

    return cal


# =========================================================
# 7) RANKING
# =========================================================
def add_ranking(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        out = df.copy()
        out["trade_score"] = pd.Series(dtype="float64")
        return out

    out = df.copy()

    atm_diff = pd.to_numeric(out["atm_diff"], errors="coerce").fillna(np.inf)
    debit_pct = pd.to_numeric(out["debit_pct"], errors="coerce").fillna(np.inf)
    min_oi = pd.to_numeric(out["min_oi"], errors="coerce").fillna(-np.inf)
    ratio_diff = (pd.to_numeric(out["oi_ratio"], errors="coerce") - 1.0).abs().fillna(np.inf)
    moneyness_abs = pd.to_numeric(out["moneyness_abs"], errors="coerce").fillna(np.inf)

    atm_score = 1.0 - atm_diff.rank(pct=True, ascending=True)
    debit_score = 1.0 - debit_pct.rank(pct=True, ascending=True)
    oi_score = min_oi.rank(pct=True, ascending=True)
    ratio_score = 1.0 - ratio_diff.rank(pct=True, ascending=True)
    moneyness_score = 1.0 - moneyness_abs.rank(pct=True, ascending=True)

    out["trade_score"] = (
        0.35 * atm_score.fillna(0.0)
        + 0.20 * debit_score.fillna(0.0)
        + 0.20 * oi_score.fillna(0.0)
        + 0.10 * ratio_score.fillna(0.0)
        + 0.15 * moneyness_score.fillna(0.0)
    )

    return out.sort_values(
        ["trade_score", "min_oi", "atm_diff", "debit_pct"],
        ascending=[False, False, True, True],
    ).copy()


# =========================================================
# 8) REPORTING
# =========================================================
def get_report_columns() -> List[str]:
    return [
        "sym",
        "opt",
        "stk",
        "lot",
        "near_cls",
        "far_cls",
        "net_debit",
        "debt_amt",
        "prem_in",
        "prem_out",
        "max_loss",
        "min_oi",
        "oi_ratio",
        "atm_diff",
        "moneyness_pct",
        "trade_score",
    ]


def print_header_report(
    sym: str,
    tdt: str,
    cexp: str,
    nexp: str,
    cash_summary: Dict[str, object],
    fut_summary: Dict[str, object],
) -> None:
    print(f"\nFinding cal deals for {sym} from {cexp} to {nexp} for date {tdt}\n")

    cash_price = cash_summary.get("cash_price", np.nan)
    price_trend = cash_summary.get("price_trend_note", "unknown")
    vol_trend = cash_summary.get("volume_trend_note", "unknown")
    chg_pct = cash_summary.get("price_change_pct_5d", np.nan)
    avg_vol = cash_summary.get("avg_volume_5d", np.nan)

    print(f"cash price: {cash_price}")
    print(f"5 day close trend: {price_trend}")
    print(f"5 day price change %: {chg_pct}")
    print(f"5 day volume trend: {vol_trend}")
    print(f"avg volume (5d): {avg_vol}\n")

    print(f"current expiry future: {fut_summary.get('near_fut', np.nan)}")
    print(f"next expiry future: {fut_summary.get('far_fut', np.nan)}")
    print(f"futures spread: {fut_summary.get('fut_spread', np.nan)}")
    print(f"near basis: {fut_summary.get('near_basis', np.nan)}")
    print(f"far basis: {fut_summary.get('far_basis', np.nan)}")
    print(f"futures note: {fut_summary.get('term_structure_note', 'unknown')}\n")


def print_spread_report(
    call_df: pd.DataFrame,
    put_df: pd.DataFrame,
    *,
    cols: Optional[List[str]] = None,
    top_n: int = 10,
) -> None:
    if cols is None:
        cols = get_report_columns()

    print("\n================ TOP CALL CALENDAR SPREADS ================\n")
    if call_df.empty:
        print("No call calendar spreads found")
    else:
        print(call_df.reindex(columns=cols).head(top_n).to_string(index=False))

    print("\n================ TOP PUT CALENDAR SPREADS ================\n")
    if put_df.empty:
        print("No put calendar spreads found")
    else:
        print(put_df.reindex(columns=cols).head(top_n).to_string(index=False))


def save_reports(
    *,
    out_dir: str,
    sym: str,
    call_df: pd.DataFrame,
    put_df: pd.DataFrame,
    cols: Optional[List[str]] = None,
) -> None:
    if cols is None:
        cols = get_report_columns()

    os.makedirs(out_dir, exist_ok=True)
    safe_sym = str(sym).strip().upper().replace(" ", "_")

    # Use reindex to avoid KeyError when df is empty or missing some columns.
    call_out = call_df.reindex(columns=cols)
    put_out = put_df.reindex(columns=cols)

    call_out.to_csv(os.path.join(out_dir, f"{safe_sym}_call_calendar_adv.csv"), index=False)
    put_out.to_csv(os.path.join(out_dir, f"{safe_sym}_put_calendar_adv.csv"), index=False)


# =========================================================
# 9) MAIN
# =========================================================
def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    # Defaults (used when a parameter is not provided on the command line)
    defaults = {
        "sym": "HAL",
        "tdt": "2026-04-20",
        "cexp": "2026-04-28",
        "nexp": "2026-05-26",
        "lookback_days": 10,
        "n_strikes": 5,
        "top_n": 10,
        "out_dir": ac.temp_dir,
    }

    exp_dt_map = {
        "APR": "2026-04-28",
        "MAY": "2026-05-26",
        "JUN": "2026-06-30",
        "JUL": "2026-07-28",
        "AUG": "2026-08-26",
        "SEP": "2026-09-29",
        "OCT": "2026-10-27",
        "NOV": "2026-11-25",
        "DEC": "2026-12-29"
    }

    def _resolve_expdt(value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        raw = str(value).strip()
        if not raw:
            return raw
        key = raw.upper()
        if key in exp_dt_map:
            return exp_dt_map[key]
        key3 = key[:3]
        if key3 in exp_dt_map:
            return exp_dt_map[key3]
        return raw

    p = argparse.ArgumentParser(description="Find advanced calendar spread deals from tblfo/tblcm")

    # Positional (optional) inputs for quick usage:
    # python cal_spread_adv.py HAL 2026-04-20 2026-04-28 2026-05-26
    p.add_argument("sym_pos", nargs="?", help=f"Symbol (default: {defaults['sym']})")
    p.add_argument("tdt_pos", nargs="?", help=f"Trade date YYYY-MM-DD (default: {defaults['tdt']})")
    p.add_argument("cexp_pos", nargs="?", help=f"Current expiry YYYY-MM-DD (default: {defaults['cexp']})")
    p.add_argument("nexp_pos", nargs="?", help=f"Next expiry YYYY-MM-DD (default: {defaults['nexp']})")

    # Named options (override positional/defaults)
    p.add_argument("--sym", help="Symbol")
    p.add_argument("--tdt", help="Trade date YYYY-MM-DD")
    p.add_argument("--cexp", help="Current expiry YYYY-MM-DD")
    p.add_argument("--nexp", help="Next expiry YYYY-MM-DD")
    p.add_argument("--lookback-days", type=int, default=defaults["lookback_days"], help="tblcm lookback days")
    p.add_argument("--n-strikes", type=int, default=defaults["n_strikes"], help="ATM strikes per side")
    p.add_argument("--top-n", type=int, default=defaults["top_n"], help="Rows to print per side")
    p.add_argument("--out-dir", default=defaults["out_dir"], help="Output folder for CSVs")

    args = p.parse_args(argv)

    args.sym = (args.sym or args.sym_pos or defaults["sym"]).strip().upper()
    args.tdt = args.tdt or args.tdt_pos or defaults["tdt"]
    args.cexp = _resolve_expdt(args.cexp or args.cexp_pos or defaults["cexp"])
    args.nexp = _resolve_expdt(args.nexp or args.nexp_pos or defaults["nexp"])
    return args


def main(argv: Optional[List[str]] = None) -> None:
    args = _parse_args(argv)

    sym = args.sym
    tdt = args.tdt
    cexp = args.cexp
    nexp = args.nexp
    lookback_days = int(args.lookback_days)
    n_strikes = int(args.n_strikes)
    top_n = int(args.top_n)
    out_dir = str(args.out_dir)

    engine = sdata.getEngine()

    fo_query = build_tblfo_query(sym, tdt, cexp, nexp)
    fo_raw = fetch_dataframe(fo_query, engine=engine)
    fo_df = clean_tblfo_dataframe(fo_raw)

    cm_query = build_tblcm_query(sym, tdt, lookback_days=lookback_days)
    cm_raw = fetch_dataframe(cm_query, engine=engine)
    cm_df = clean_tblcm_dataframe(cm_raw, tdt=tdt)

    cash_summary = get_cash_trend_summary(cm_df)
    fut_summary = get_futures_summary(fo_df, cexp=cexp, nexp=nexp)

    cash_price = cash_summary.get("cash_price", np.nan)
    if not np.isfinite(cash_price):
        cash_price_series = pd.to_numeric(fo_df.get("cash"), errors="coerce")
        cash_price_series = cash_price_series.dropna()
        cash_price = float(cash_price_series.head(1).iloc[0]) if not cash_price_series.empty else np.nan
        cash_summary["cash_price"] = cash_price

    ce_strikes = get_atm_strikes(fo_df, float(cash_price), "CE", n_strikes=n_strikes)
    pe_strikes = get_atm_strikes(fo_df, float(cash_price), "PE", n_strikes=n_strikes)

    call_raw = create_calendar_spread_dataframe(fo_df, cexp, nexp, "CE", ce_strikes)
    put_raw = create_calendar_spread_dataframe(fo_df, cexp, nexp, "PE", pe_strikes)

    call_ranked = add_ranking(call_raw)
    put_ranked = add_ranking(put_raw)

    print_header_report(sym, tdt, cexp, nexp, cash_summary=cash_summary, fut_summary=fut_summary)
    print_spread_report(call_ranked, put_ranked, cols=get_report_columns(), top_n=top_n)
    save_reports(out_dir=out_dir, sym=sym, call_df=call_ranked, put_df=put_ranked, cols=get_report_columns())


if __name__ == "__main__":
    main()
