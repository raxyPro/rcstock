"""
Trade and option position analysis report.

Changes made:
1. Trade cost is included in P&L.
2. Closed trade P&L is corrected by subtracting total trade cost at contract level.
3. Open/Closed position reports are formatted with aligned columns.
4. Added option_prem_flow_report.txt with daily / weekly / monthly net credit.
5. Code cleaned up and vectorized where practical.
"""

from datetime import datetime
from pathlib import Path
import os
from typing import Optional

import numpy as np
import pandas as pd

import srv_mysql as sdata
import agent_tools as atools
import srv_config as ac

# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------
cn = sdata.getEngine()
BASE_DIR = Path(r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading")
TRADE_FILE = BASE_DIR / "ictrade_logs_for_analysis.csv"
OPEN_POS_FILE = ac.temp_dir + "\\ic\\ic_open_pos.csv"
ANALYSIS_START_DATE = "2026-04-01"

TCODES_TO_SKIP = {
    "Nifty28Apr22k225k",
    "niftydec22k21k",
    "niftyjun20k19k",
    "sen74k",
}

REPORT_TS = datetime.now()

import srv_trade as st
t0 = datetime.now()
print("Loading Open Position Data..........",datetime.now())    
st.getOpenPosCSV()
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Open Position Done")


# ---------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------
def file_age_str(fpath: Path) -> str:
    mt = fpath.stat().st_mtime
    age = datetime.now() - datetime.fromtimestamp(mt)
    return (
        f"{fpath.name}: {age.days}d {age.seconds // 3600}h "
        f"{(age.seconds % 3600) // 60}m old  "
        f"(modified: {datetime.fromtimestamp(mt):%Y-%m-%d %H:%M:%S})"
    )


def safe_float_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0.0).astype(float)


def safe_int_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0).astype(int)


def fmt_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.strftime("%d-%b-%Y").fillna("")


def format_report_df(df: pd.DataFrame, float_cols=None, date_cols=None) -> str:
    """Pretty aligned dataframe text for reports."""
    if df.empty:
        return "No records found."

    out = df.copy()

    if date_cols:
        for col in date_cols:
            if col in out.columns:
                out[col] = fmt_date(out[col])

    if float_cols:
        for col in float_cols:
            if col in out.columns:
                out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0.0).map(lambda x: f"{x:,.2f}")

    return out.to_string(index=False, justify="left")


def write_text_report(file_path: Path, title: str, sections: list[tuple[str, str]]) -> None:
    dash_line = "-" * 150
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(f"{title}\n")
        f.write(f"Generated on: {REPORT_TS:%d-%b-%Y %H:%M:%S}\n")
        f.write(f"{dash_line}\n")
        for header, content in sections:
            f.write(f"{header}\n")
            f.write(f"{dash_line}\n")
            f.write(content.rstrip())
            f.write("\n\n")
        f.write(f"{dash_line}\n")
        f.write("End of Report.\n")
    print(f"Report created: {file_path}")


def open_txt_reports(base_dir: Path, report_ts: datetime, explicit_files: Optional[list[Path]] = None) -> None:
    """
    Open text reports using the OS-associated editor/viewer.

    By default, opens explicitly provided files plus any *.txt files in base_dir
    modified on/after report_ts. Disable by setting env var RC_OPEN_TXT_REPORTS=0.
    """
    env_flag = os.environ.get("RC_OPEN_TXT_REPORTS", "1").strip().lower()
    if env_flag in {"0", "false", "no", "off"}:
        return

    files: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        key = str(p.resolve()).lower()
        if key in seen:
            return
        if p.exists() and p.is_file():
            files.append(p)
            seen.add(key)

    if explicit_files:
        for p in explicit_files:
            _add(p)

    try:
        for p in base_dir.glob("*.txt"):
            try:
                if datetime.fromtimestamp(p.stat().st_mtime) >= report_ts:
                    _add(p)
            except OSError:
                continue
    except OSError:
        pass

    if not files:
        print("No .txt files found to open.")
        return

    if os.name != "nt":
        print("Auto-open is only supported on Windows via file association.")
        for p in files:
            print(f"Report: {p}")
        return

    for p in files:
        try:
            os.startfile(str(p))  # type: ignore[attr-defined]  # Windows only
        except OSError as e:
            print(f"Could not open {p}: {e}")


# ---------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------
print(file_age_str(TRADE_FILE))

trades = pd.read_sql("SELECT * FROM stockdata.tbltrades", cn)

# kept only if you still need these tables later
# df_s = pd.read_sql("SELECT * FROM stockdata.tradestrg", cn)
# df_p = pd.read_sql("SELECT * FROM param WHERE param_type='tradedef'", cn)

trades = trades.query("tcode != 'Skip'").copy()
trades["tdate"] = pd.to_datetime(trades["tdate"], errors="coerce")
trades = trades[trades["tdate"] >= ANALYSIS_START_DATE].copy()
trades = trades[~trades["tcode"].isin(TCODES_TO_SKIP)].copy()

trades["qty"] = safe_int_series(trades["qty"])
trades["entp"] = safe_float_series(trades["entp"])
trades["value"] = trades["entp"] * trades["qty"]
trades["cont"] = trades["cont"].astype(str).str.strip()
trades["act"] = trades["act"].astype(str).str.strip().str.title()
trades["cost"] = safe_float_series(trades.apply(atools.calculate_ic_fo_trade_cost, axis=1))

# signed cash-flow from premium only (before charges)
# Sell => credit, Buy => debit
trades["cash_flow"] = np.where(trades["act"].eq("Sell"), trades["value"], -trades["value"])

# signed cash-flow net of charges
trades["net_cash_flow"] = trades["cash_flow"] - trades["cost"]

trades.sort_values(["tcode", "cont", "tdate"], inplace=True)


# ---------------------------------------------------------------------
# Contract-level position summary
# ---------------------------------------------------------------------
buy_mask = trades["act"].eq("Buy")
sell_mask = trades["act"].eq("Sell")

contract_summary = (
    trades.groupby(["tcode", "cont"], as_index=False)
    .agg(
        buy_value=("value", lambda s: s[buy_mask.loc[s.index]].sum()),
        sell_value=("value", lambda s: s[sell_mask.loc[s.index]].sum()),
        buy_qty=("qty", lambda s: s[buy_mask.loc[s.index]].sum()),
        sell_qty=("qty", lambda s: s[sell_mask.loc[s.index]].sum()),
        trade_cost=("cost", "sum"),
        first_trade_dt=("tdate", "min"),
        last_trade_dt=("tdate", "max"),
    )
)

contract_summary["net_qty"] = contract_summary["buy_qty"] - contract_summary["sell_qty"]
contract_summary["flow"] = np.select(
    [contract_summary["net_qty"] > 0, contract_summary["net_qty"] < 0],
    ["Long", "Short"],
    default="Flat",
)
contract_summary["status"] = np.where(contract_summary["net_qty"] != 0, "Open", "Closed")
contract_summary["ltp"] = 0.0

# gross realized/unrealized value based P&L before cost
contract_summary["gross_pl"] = contract_summary["sell_value"] - contract_summary["buy_value"]

# pull LTP for open positions
if 1:  # OPEN_POS_FILE.exists():
    open_pos = pd.read_csv(OPEN_POS_FILE)
    open_pos["cont"] = open_pos["cont"].astype(str).str.strip()
    if "ltp" in open_pos.columns:
        open_pos["ltp"] = safe_float_series(open_pos["ltp"])
        ltp_map = open_pos.drop_duplicates(subset=["cont"]).set_index("cont")["ltp"]
        contract_summary["ltp"] = contract_summary["cont"].map(ltp_map).fillna(0.0)
else:
    open_pos = pd.DataFrame(columns=["cont", "ltp"])
    print(f"Warning: open position file not found: {OPEN_POS_FILE}")

# gross MTM by replacing open leg with LTP
long_open_mask = contract_summary["buy_qty"] > contract_summary["sell_qty"]
short_open_mask = contract_summary["sell_qty"] > contract_summary["buy_qty"]

contract_summary.loc[long_open_mask, "gross_pl"] = (
    contract_summary.loc[long_open_mask, "sell_value"]
    + (contract_summary.loc[long_open_mask, "buy_qty"] - contract_summary.loc[long_open_mask, "sell_qty"])
    * contract_summary.loc[long_open_mask, "ltp"]
    - contract_summary.loc[long_open_mask, "buy_value"]
)

contract_summary.loc[short_open_mask, "gross_pl"] = (
    contract_summary.loc[short_open_mask, "sell_value"]
    - (
        contract_summary.loc[short_open_mask, "buy_value"]
        + (contract_summary.loc[short_open_mask, "sell_qty"] - contract_summary.loc[short_open_mask, "buy_qty"])
        * contract_summary.loc[short_open_mask, "ltp"]
    )
)

# final P&L includes total trade cost
contract_summary["pl"] = contract_summary["gross_pl"] - contract_summary["trade_cost"]

contract_summary["booked_pl"] = np.where(contract_summary["status"].eq("Closed"), contract_summary["pl"], 0.0)
contract_summary["unrel_pl"] = np.where(contract_summary["status"].eq("Open"), contract_summary["pl"], 0.0)


# ---------------------------------------------------------------------
# Strategy-level summary
# ---------------------------------------------------------------------
strategy_dates = (
    trades.groupby("tcode", as_index=False)
    .agg(
        opendt=("tdate", "min"),
        last_trade_dt=("tdate", "max"),
    )
)

strategy_summary = (
    contract_summary.groupby("tcode", as_index=False)
    .agg(
        no_of_cont=("cont", "count"),
        open_count=("status", lambda s: (s == "Open").sum()),
        close_count=("status", lambda s: (s == "Closed").sum()),
        booked_pl=("booked_pl", "sum"),
        unrel_pl=("unrel_pl", "sum"),
        trade_cost=("trade_cost", "sum"),
    )
    .merge(strategy_dates, on="tcode", how="left")
)

strategy_summary["total_pl"] = strategy_summary["booked_pl"] + strategy_summary["unrel_pl"]
strategy_summary["status"] = np.where(strategy_summary["open_count"] > 0, "Open", "Closed")
strategy_summary["closedt"] = np.where(
    strategy_summary["status"].eq("Closed"),
    strategy_summary["last_trade_dt"],
    pd.NaT,
)
strategy_summary["closedt"] = pd.to_datetime(strategy_summary["closedt"], errors="coerce")


# ---------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------
def write_analysis_file(stat: str) -> None:
    stat = stat.title()
    tcode_list = strategy_summary.loc[strategy_summary["status"].eq(stat), "tcode"].tolist()

    strategy_rows = strategy_summary[strategy_summary["status"].eq(stat)].copy()
    contract_rows = contract_summary[contract_summary["tcode"].isin(tcode_list)].copy()

    if stat == "Open":
        report_file = BASE_DIR / "op.txt"
        strategy_cols = [
            "opendt",
            "tcode",
            "no_of_cont",
            "open_count",
            "close_count",
            "trade_cost",
            "booked_pl",
            "unrel_pl",
            "total_pl",
            "status",
        ]
        strategy_rows = strategy_rows[strategy_cols].sort_values(["opendt", "tcode"])
        contract_cols = [
            "tcode",
            "cont",
            "buy_qty",
            "sell_qty",
            "net_qty",
            "flow",
            "ltp",
            "buy_value",
            "sell_value",
            "trade_cost",
            "pl",
            "status",
        ]
        contract_rows = contract_rows[contract_cols].sort_values(["tcode", "cont"])
        title = "Trade Analysis - Open Positions"
        sections = [
            (
                "Summary of Open Positions",
                format_report_df(
                    strategy_rows,
                    float_cols=["trade_cost", "booked_pl", "unrel_pl", "total_pl"],
                    date_cols=["opendt"],
                ),
            ),
            (
                "Details of Open Positions",
                format_report_df(
                    contract_rows,
                    float_cols=["ltp", "buy_value", "sell_value", "trade_cost", "pl"],
                ),
            ),
        ]
    else:
        report_file = BASE_DIR / "cp.txt"
        strategy_cols = [
            "closedt",
            "opendt",
            "tcode",
            "no_of_cont",
            "trade_cost",
            "booked_pl",
            "total_pl",
            "status",
        ]
        strategy_rows = strategy_rows[strategy_cols].sort_values(["closedt", "tcode"])
        contract_cols = [
            "tcode",
            "cont",
            "buy_qty",
            "sell_qty",
            "trade_cost",
            "buy_value",
            "sell_value",
            "pl",
            "status",
        ]
        contract_rows = contract_rows[contract_cols].sort_values(["tcode", "cont"])
        title = "Trade Analysis - Closed Positions"
        sections = [
            (
                "Summary of Closed Positions",
                format_report_df(
                    strategy_rows,
                    float_cols=["trade_cost", "booked_pl", "total_pl"],
                    date_cols=["closedt", "opendt"],
                ),
            ),
            (
                "Details of Closed Positions",
                format_report_df(
                    contract_rows,
                    float_cols=["trade_cost", "buy_value", "sell_value", "pl"],
                ),
            ),
        ]

    write_text_report(report_file, title, sections)


# ---------------------------------------------------------------------
# Option premium flow report
# ---------------------------------------------------------------------
def write_option_premium_flow_report() -> None:
    option_trades = trades[trades["cont"].astype(str).str.contains("OPT", case=False, na=False)].copy()

    if option_trades.empty:
        content = "No option trades found for the selected period."
        write_text_report(
            BASE_DIR / "prem.txt",
            "Option Premium Flow Report",
            [("Option Premium Flow", content)],
        )
        return

    # -----------------------------------------------------------------
    # Close-out cash required/received for all OPEN option positions
    # (based on current LTP from open_pos.csv)
    # -----------------------------------------------------------------
    opt_contracts = contract_summary[
        contract_summary["cont"].astype(str).str.contains("OPT", case=False, na=False)
    ].copy()
    open_opt = opt_contracts[opt_contracts["status"].eq("Open")].copy()

    if open_opt.empty:
        close_summary_txt = "No open option positions found."
        close_detail_txt = "No open option positions found."
    else:
        open_opt["close_action"] = np.where(open_opt["net_qty"] > 0, "Sell", "Buy")
        open_opt["close_qty"] = open_opt["net_qty"].abs().astype(int)

        # Cash impact if we close now at LTP:
        # net_qty > 0 => Sell => receive cash (+)
        # net_qty < 0 => Buy  => pay cash (-)
        open_opt["close_cash"] = open_opt["net_qty"] * open_opt["ltp"]

        missing_ltp_count = int((pd.to_numeric(open_opt["ltp"], errors="coerce").fillna(0.0) <= 0.0).sum())
        receive_cash = float(open_opt.loc[open_opt["close_cash"] > 0, "close_cash"].sum())
        pay_cash = float(-open_opt.loc[open_opt["close_cash"] < 0, "close_cash"].sum())
        net_cash = float(open_opt["close_cash"].sum())

        close_summary = pd.DataFrame(
            [
                {
                    "open_option_contracts": int(len(open_opt)),
                    "missing_or_zero_ltp": missing_ltp_count,
                    "cash_to_pay": pay_cash,
                    "cash_to_receive": receive_cash,
                    "net_cash_(receive+_pay-)": net_cash,
                }
            ]
        )

        close_details = open_opt[
            ["tcode", "cont", "flow", "net_qty", "ltp", "close_action", "close_qty", "close_cash"]
        ].copy()
        close_details["abs_close_cash"] = close_details["close_cash"].abs()
        close_details = close_details.sort_values(["abs_close_cash"], ascending=False).drop(columns=["abs_close_cash"])

        close_summary_txt = format_report_df(
            close_summary,
            float_cols=["cash_to_pay", "cash_to_receive", "net_cash_(receive+_pay-)"],
        )
        close_detail_txt = format_report_df(
            close_details,
            float_cols=["ltp", "close_cash"],
        )

    option_trades["trade_day"] = option_trades["tdate"].dt.normalize()
    option_trades["trade_week"] = option_trades["tdate"].dt.to_period("W").astype(str)
    option_trades["trade_month"] = option_trades["tdate"].dt.to_period("M").astype(str)

    daily = (
        option_trades.groupby("trade_day", as_index=False)
        .agg(
            gross_credit=("cash_flow", "sum"),
            trade_cost=("cost", "sum"),
            net_credit=("net_cash_flow", "sum"),
        )
        .sort_values("trade_day")
    )

    weekly = (
        option_trades.groupby("trade_week", as_index=False)
        .agg(
            gross_credit=("cash_flow", "sum"),
            trade_cost=("cost", "sum"),
            net_credit=("net_cash_flow", "sum"),
        )
        .sort_values("trade_week")
    )

    monthly = (
        option_trades.groupby("trade_month", as_index=False)
        .agg(
            gross_credit=("cash_flow", "sum"),
            trade_cost=("cost", "sum"),
            net_credit=("net_cash_flow", "sum"),
        )
        .sort_values("trade_month")
    )

    sections = [
        ("Cash Needed/Received To Close All Open Options", close_summary_txt),
        ("Open Options Close-Out Details (Using LTP)", close_detail_txt),
        (
            "Daily Wise Net Credit",
            format_report_df(daily, float_cols=["gross_credit", "trade_cost", "net_credit"], date_cols=["trade_day"]),
        ),
        (
            "Week Wise Net Credit",
            format_report_df(weekly, float_cols=["gross_credit", "trade_cost", "net_credit"]),
        ),
        (
            "Monthly Wise Net Credit",
            format_report_df(monthly, float_cols=["gross_credit", "trade_cost", "net_credit"]),
        ),
    ]

    write_text_report(
        BASE_DIR / "prem.txt",
        "Option Premium Flow Report",
        sections,
    )


# ---------------------------------------------------------------------
# Execute
# ---------------------------------------------------------------------
write_analysis_file("Open")
write_analysis_file("Closed")
write_option_premium_flow_report()
open_txt_reports(
    BASE_DIR,
    REPORT_TS,
    explicit_files=[BASE_DIR / "op.txt", BASE_DIR / "cp.txt", BASE_DIR / "prem.txt"],
)

elapsed = datetime.now() - REPORT_TS
print(f"Completed in {elapsed.total_seconds():.2f} seconds.")
