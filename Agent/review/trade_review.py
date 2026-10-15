"""
Trade and option position analysis report.

Changes made:
1. Trade cost is included in P&L.
2. Closed trade P&L is corrected by subtracting total trade cost at contract level.
3. Open/Closed position reports are formatted with aligned columns.
4. Added option_prem_flow_report.txt with daily / weekly / monthly net credit.
5. Code cleaned up and vectorized where practical.
"""

# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------

from datetime import datetime
from pathlib import Path
import os
import html
from typing import Optional

import numpy as np
import pandas as pd

import srv_mysql as sdata
from common import trade_cost as atools
import srv_config as ac

# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------
cn = sdata.getEngine()
BASE_DIR = Path(os.getenv("TRADING_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading"))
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

import srv_ic_trade as st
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


def fmt_money(x) -> str:
    try:
        v = float(x)
    except Exception:
        return ""
    return f"{v:,.2f}"


def fmt_qty(x) -> str:
    try:
        v = int(float(x))
    except Exception:
        return ""
    return f"{v:,d}"


def pnl_class(x) -> str:
    try:
        v = float(x)
    except Exception:
        return ""
    if v > 0:
        return "pos"
    if v < 0:
        return "neg"
    return "zero"


def badge_html(value: str, *, kind: str = "pill") -> str:
    v = str(value or "").strip()
    if not v:
        return ""
    cls = "badge"
    if kind:
        cls += f" {kind}"
    vv = v.lower()
    if vv in {"open", "closed"}:
        cls += f" st-{vv}"
    elif vv in {"long", "short", "flat"}:
        cls += f" fl-{vv}"
    elif vv in {"buy", "sell"}:
        cls += f" act-{vv}"
    return f'<span class="{cls}">{html.escape(v)}</span>'


def parse_contract_label(contract: str) -> dict[str, str]:
    """
    Best-effort readable label for contracts like:
    OPT-NIFTY-26-May-2026-24500-C-E-I
    """
    s = str(contract or "").strip()
    out = {"label": s, "expiry": "", "full": s}
    if not s:
        return out

    parts = s.split("-")
    if len(parts) < 4:
        return out

    # Heuristic for "OPT-UNDERLYING-EXPIRY-STRIKE-..."
    if parts[0].upper() == "OPT":
        underlying = parts[1] if len(parts) > 1 else ""
        expiry = parts[2] if len(parts) > 2 else ""
        strike = parts[3] if len(parts) > 3 else ""
        right = ""
        for p in parts[4:]:
            if p.upper() in {"CE", "PE"}:
                right = p.upper()
                break
            if p.upper() == "C":
                right = "CE"
                break
            if p.upper() == "P":
                right = "PE"
                break
        label = " ".join([x for x in [underlying.upper(), strike, right] if x]).strip()
        out["label"] = label if label else s
        out["expiry"] = expiry
        return out

    return out


def _format_num(x) -> str:
    try:
        v = float(x)
    except Exception:
        return ""
    return f"{v:,.2f}"


def _prepare_df_for_html(df: pd.DataFrame, float_cols=None, date_cols=None) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()
    if date_cols:
        for col in date_cols:
            if col in out.columns:
                out[col] = fmt_date(out[col])

    if float_cols:
        for col in float_cols:
            if col in out.columns:
                out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0.0).map(_format_num)

    return out


def df_to_html_table(df: pd.DataFrame, *, float_cols=None, date_cols=None, table_id: Optional[str] = None) -> str:
    if df.empty:
        return '<div class="empty">No records found.</div>'
    out = _prepare_df_for_html(df, float_cols=float_cols, date_cols=date_cols)
    tid = f' id="{html.escape(table_id)}"' if table_id else ""
    return out.to_html(index=False, escape=True, classes="tbl", border=0).replace("<table", f"<table{tid}", 1)


def drilldown_html(*, tcode: str, cont: str, trades_df: pd.DataFrame, row_id: str) -> str:
    tf = trades_df[(trades_df["tcode"].astype(str) == tcode) & (trades_df["cont"].astype(str) == cont)].copy()
    if tf.empty:
        return '<div class="empty">No underlying trades found.</div>'

    # Trade timeline (compact)
    show_cols = ["tdate", "act", "qty", "entp", "value", "cost", "net_cash_flow"]
    show_cols = [c for c in show_cols if c in tf.columns]

    tf_disp = tf[show_cols].copy()
    if "tdate" in tf_disp.columns:
        tf_disp["tdate"] = fmt_date(tf_disp["tdate"])

    # numeric formatting + badges
    for c in ["entp", "value", "cost", "net_cash_flow"]:
        if c in tf_disp.columns:
            tf_disp[c] = pd.to_numeric(tf_disp[c], errors="coerce").fillna(0.0).map(fmt_money)
    if "qty" in tf_disp.columns:
        tf_disp["qty"] = pd.to_numeric(tf_disp["qty"], errors="coerce").fillna(0).astype(int).map(fmt_qty)
    if "act" in tf_disp.columns:
        tf_disp["act"] = tf_disp["act"].astype(str).str.title().map(lambda x: badge_html(x, kind="chip"))

    # subtotals
    qty_buy = int(tf.loc[tf.get("act", "").astype(str).str.title().eq("Buy"), "qty"].sum()) if "qty" in tf.columns else 0
    qty_sell = (
        int(tf.loc[tf.get("act", "").astype(str).str.title().eq("Sell"), "qty"].sum()) if "qty" in tf.columns else 0
    )
    gross_cash = float(tf.get("cash_flow", pd.Series(dtype=float)).sum()) if "cash_flow" in tf.columns else float("nan")
    tot_cost = float(tf.get("cost", pd.Series(dtype=float)).sum()) if "cost" in tf.columns else float("nan")
    net_cash = (
        float(tf.get("net_cash_flow", pd.Series(dtype=float)).sum()) if "net_cash_flow" in tf.columns else float("nan")
    )

    subtotal = f"""
      <div class="subtotals">
        <div><span class="k">Total Buy Qty</span><span class="v">{fmt_qty(qty_buy)}</span></div>
        <div><span class="k">Total Sell Qty</span><span class="v">{fmt_qty(qty_sell)}</span></div>
        <div><span class="k">Gross Cash Flow</span><span class="v {pnl_class(gross_cash)}">{fmt_money(gross_cash)}</span></div>
        <div><span class="k">Total Cost</span><span class="v">{fmt_money(tot_cost)}</span></div>
        <div><span class="k">Net Cash Flow</span><span class="v {pnl_class(net_cash)}">{fmt_money(net_cash)}</span></div>
      </div>
    """

    table_html = tf_disp.to_html(index=False, escape=False, classes="tbl sub", border=0)
    return f'<div class="drill" id="{html.escape(row_id)}">{subtotal}{table_html}</div>'


def table_html(
    df: pd.DataFrame,
    *,
    columns: list[str],
    money_cols: Optional[list[str]] = None,
    qty_cols: Optional[list[str]] = None,
    date_cols: Optional[list[str]] = None,
    badge_cols: Optional[dict[str, str]] = None,
    pnl_cols: Optional[list[str]] = None,
    table_id: Optional[str] = None,
    row_meta: Optional[callable] = None,
    pre_cols: Optional[list[tuple[str, callable]]] = None,
) -> str:
    if df.empty:
        return '<div class="empty">No records found.</div>'

    money_cols = money_cols or []
    qty_cols = qty_cols or []
    date_cols = date_cols or []
    badge_cols = badge_cols or {}
    pnl_cols = pnl_cols or []
    pre_cols = pre_cols or []

    cols = [c for c in columns if c in df.columns]
    if not cols:
        return '<div class="empty">No columns to display.</div>'

    disp = df[cols].copy()

    for c in date_cols:
        if c in disp.columns:
            disp[c] = fmt_date(disp[c])
    for c in qty_cols:
        if c in disp.columns:
            disp[c] = pd.to_numeric(disp[c], errors="coerce").fillna(0).astype(int).map(fmt_qty)
    for c in money_cols:
        if c in disp.columns:
            disp[c] = pd.to_numeric(disp[c], errors="coerce").fillna(0.0).map(fmt_money)
    for c in badge_cols.keys():
        if c in disp.columns:
            disp[c] = disp[c].map(lambda x: badge_html(x, kind=badge_cols.get(c, "pill")))

    parts: list[str] = []
    tid = f' id="{html.escape(table_id)}"' if table_id else ""
    parts.append(f'<table class="tbl"{tid} data-role="sortable">')
    parts.append("<thead><tr>")

    for hdr, _fn in pre_cols:
        parts.append(f'<th data-type="text">{html.escape(hdr)}</th>')

    for c in cols:
        dtype = "text"
        if c in money_cols or c in qty_cols:
            dtype = "num"
        elif c in date_cols:
            dtype = "date"
        parts.append(f'<th data-type="{dtype}">{html.escape(c)}</th>')

    parts.append("</tr></thead><tbody>")

    disp_records = disp.to_dict(orient="records")
    for i, row in enumerate(disp_records):
        meta = row_meta(df.iloc[i]) if row_meta else {}
        meta = meta or {}
        attrs = " ".join([f'data-{html.escape(str(k))}="{html.escape(str(v))}"' for k, v in meta.items()])
        parts.append(f"<tr {attrs}>")

        for _hdr, fn in pre_cols:
            try:
                parts.append(f"<td>{fn(df.iloc[i])}</td>")
            except Exception:
                parts.append("<td></td>")

        for c in cols:
            cell = row.get(c, "")
            cell_html = str(cell)
            if c in badge_cols:
                parts.append(f"<td>{cell_html}</td>")
            elif c in pnl_cols:
                try:
                    raw_v = float(df.iloc[i][c])
                except Exception:
                    raw_v = 0.0
                parts.append(f'<td class="num {pnl_class(raw_v)}">{html.escape(cell_html)}</td>')
            elif c in money_cols or c in qty_cols:
                parts.append(f'<td class="num">{html.escape(cell_html)}</td>')
            else:
                parts.append(f"<td>{html.escape(cell_html)}</td>")

        parts.append("</tr>")

    parts.append("</tbody></table>")
    return "".join(parts)


# ---------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------
print(file_age_str(TRADE_FILE))

trades = pd.read_sql("SELECT * FROM stockdata.tbl_trades_fo", cn)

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
def compute_option_premium_flow_frames() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    option_trades = trades[trades["cont"].astype(str).str.contains("OPT", case=False, na=False)].copy()

    if option_trades.empty:
        empty = pd.DataFrame()
        return empty, empty, empty, empty, empty

    # -----------------------------------------------------------------
    # Close-out cash required/received for all OPEN option positions
    # (based on current LTP from open_pos.csv)
    # -----------------------------------------------------------------
    opt_contracts = contract_summary[
        contract_summary["cont"].astype(str).str.contains("OPT", case=False, na=False)
    ].copy()
    open_opt = opt_contracts[opt_contracts["status"].eq("Open")].copy()

    if open_opt.empty:
        close_summary = pd.DataFrame()
        close_details = pd.DataFrame()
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
                    "net_cash": net_cash,
                }
            ]
        )

        close_details = open_opt[
            ["tcode", "cont", "flow", "net_qty", "ltp", "close_action", "close_qty", "close_cash"]
        ].copy()
        close_details["abs_close_cash"] = close_details["close_cash"].abs()
        close_details = close_details.sort_values(["abs_close_cash"], ascending=False).drop(columns=["abs_close_cash"])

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

    return close_summary, close_details, daily, weekly, monthly


# ---------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------
def write_html_report() -> Path:
    report_file = BASE_DIR / "trade_analysis_report.html"

    # ---------------------------
    # Open / Closed frames
    # ---------------------------
    open_tcodes = strategy_summary.loc[strategy_summary["status"].eq("Open"), "tcode"].tolist()
    open_strategy = strategy_summary[strategy_summary["status"].eq("Open")].copy()
    open_contracts = contract_summary[contract_summary["tcode"].isin(open_tcodes)].copy()

    open_strategy_cols = [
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
    open_contract_cols = [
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
    open_strategy = open_strategy[open_strategy_cols].sort_values(["opendt", "tcode"])
    open_contracts = open_contracts[open_contract_cols].sort_values(["tcode", "cont"])

    closed_tcodes = strategy_summary.loc[strategy_summary["status"].eq("Closed"), "tcode"].tolist()
    closed_strategy = strategy_summary[strategy_summary["status"].eq("Closed")].copy()
    closed_contracts = contract_summary[contract_summary["tcode"].isin(closed_tcodes)].copy()

    closed_strategy_cols = [
        "closedt",
        "opendt",
        "tcode",
        "no_of_cont",
        "trade_cost",
        "booked_pl",
        "total_pl",
        "status",
    ]
    closed_contract_cols = [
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
    closed_strategy = closed_strategy[closed_strategy_cols].sort_values(["closedt", "tcode"])
    closed_contracts = closed_contracts[closed_contract_cols].sort_values(["tcode", "cont"])

    # ---------------------------
    # Fund flow frames
    # ---------------------------
    close_summary, close_details, daily, weekly, monthly = compute_option_premium_flow_frames()

    # ---------------------------
    # Drilldown trades (common)
    # ---------------------------
    trade_cols = [
        "tdate",
        "tcode",
        "cont",
        "act",
        "qty",
        "entp",
        "value",
        "cost",
        "cash_flow",
        "net_cash_flow",
    ]
    trade_cols = [c for c in trade_cols if c in trades.columns]
    drill_trades = trades[trade_cols].copy()

    # ---------------------------
    # KPIs / Insights
    # ---------------------------
    total_open_pl = float(strategy_summary.loc[strategy_summary["status"].eq("Open"), "total_pl"].sum())
    total_booked_pl = float(strategy_summary["booked_pl"].sum())
    total_unrel_pl = float(strategy_summary["unrel_pl"].sum())
    total_trade_cost = float(strategy_summary["trade_cost"].sum())
    open_strat_count = int((strategy_summary["status"] == "Open").sum())
    closed_strat_count = int((strategy_summary["status"] == "Closed").sum())


    def _best_worst_contract(df: pd.DataFrame) -> tuple[Optional[pd.Series], Optional[pd.Series]]:
        if df.empty or "pl" not in df.columns:
            return None, None
        best = df.loc[df["pl"].idxmax()] if len(df) else None
        worst = df.loc[df["pl"].idxmin()] if len(df) else None
        return best, worst

    def _best_worst_strategy(df: pd.DataFrame) -> tuple[Optional[pd.Series], Optional[pd.Series]]:
        if df.empty or "total_pl" not in df.columns:
            return None, None
        best = df.loc[df["total_pl"].idxmax()] if len(df) else None
        worst = df.loc[df["total_pl"].idxmin()] if len(df) else None
        return best, worst

    open_only = strategy_summary[strategy_summary["status"].eq("Open")].copy()
    open_best_strat, open_worst_strat = _best_worst_strategy(open_only)

    closed_only = strategy_summary[strategy_summary["status"].eq("Closed")].copy()
    best_closed_strat, worst_closed_strat = _best_worst_strategy(closed_only)

    open_close_cash = open_contracts.copy()
    if not open_close_cash.empty:
        open_close_cash["close_cash"] = open_close_cash["net_qty"] * open_close_cash["ltp"]
        total_long_close_cash = float(open_close_cash.loc[open_close_cash["close_cash"] > 0, "close_cash"].sum())
        total_short_close_cash = float(-open_close_cash.loc[open_close_cash["close_cash"] < 0, "close_cash"].sum())
    else:
        total_long_close_cash = 0.0
        total_short_close_cash = 0.0

    win_count = int((closed_only.get("total_pl", pd.Series(dtype=float)) > 0).sum()) if not closed_only.empty else 0
    loss_count = int((closed_only.get("total_pl", pd.Series(dtype=float)) < 0).sum()) if not closed_only.empty else 0
    avg_closed_pl = float(closed_only.get("total_pl", pd.Series(dtype=float)).mean()) if not closed_only.empty else 0.0

    best_day = daily.loc[daily["net_credit"].idxmax()] if not daily.empty and "net_credit" in daily.columns else None
    worst_day = daily.loc[daily["net_credit"].idxmin()] if not daily.empty and "net_credit" in daily.columns else None
    current_month = datetime.now().strftime("%Y-%m")
    current_month_net = 0.0
    if not monthly.empty and "trade_month" in monthly.columns:
        mm = monthly[monthly["trade_month"].astype(str).str.startswith(current_month)].copy()
        if not mm.empty:
            current_month_net = float(mm["net_credit"].sum())

    css = """
    :root{
      --bg:#0b1020; --panel:#0f1730; --panel2:#121c39; --text:#e9eefc; --muted:#a9b3d6;
      --line:rgba(255,255,255,.12); --accent:#67b7ff; --accent2:#9d7bff; --good:#23d18b; --bad:#ff5f5f;
      --shadow: 0 10px 26px rgba(0,0,0,.25);
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
      --sans: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial, "Noto Sans", "Liberation Sans", sans-serif;
    }
    [data-theme="light"]{
      --bg:#f6f8ff; --panel:#ffffff; --panel2:#ffffff; --text:#111827; --muted:#5b6478;
      --line:rgba(17,24,39,.14); --accent:#2563eb; --accent2:#7c3aed; --good:#0f9d58; --bad:#dc2626;
      --shadow: 0 12px 28px rgba(15,23,42,.12);
    }
    html,body{background:var(--bg); color:var(--text); font-family:var(--sans); margin:0; padding:0;}
    .wrap{max-width:1480px; margin:18px auto; padding:0 18px 24px;}
    .hdr{display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap;}
    .hdr h1{font-size:18px; margin:0; font-weight:750; letter-spacing:.2px}
    .meta{color:var(--muted); font-size:12px; font-family:var(--mono); display:flex; gap:10px; align-items:center; flex-wrap:wrap;}
    .btn{cursor:pointer; background:transparent; color:var(--text); border:1px solid var(--line);
         padding:8px 10px; border-radius:10px; font-weight:650; letter-spacing:.2px}
    .btn:hover{border-color:rgba(103,183,255,.55)}
    .tabs{display:flex; gap:8px; margin:12px 0 10px; flex-wrap:wrap;}
    .tabbtn{cursor:pointer; background:transparent; color:var(--muted); border:1px solid var(--line);
            padding:9px 12px; border-radius:12px; font-weight:750; letter-spacing:.2px}
    .tabbtn.active{color:var(--text); border-color:rgba(103,183,255,.55); background:rgba(103,183,255,.10);}
    .tab{display:none;}
    .tab.active{display:block;}

    .grid{display:grid; gap:12px;}
    .kpis{grid-template-columns: repeat(7, minmax(160px, 1fr));}
    @media (max-width: 1320px){ .kpis{grid-template-columns: repeat(4, minmax(160px, 1fr));} }
    @media (max-width: 820px){ .kpis{grid-template-columns: repeat(2, minmax(160px, 1fr));} }
    .card{background:var(--panel); border:1px solid var(--line); border-radius:16px; padding:14px; box-shadow:var(--shadow);}
    .card h2{font-size:14px; margin:0 0 8px 0; font-weight:800}
    .sub{color:var(--muted); font-size:12px; margin:-2px 0 10px 0;}
    .kpi{padding:12px;}
    .kpi .k{color:var(--muted); font-size:11px; font-weight:800; letter-spacing:.4px; text-transform:uppercase}
    .kpi .v{font-family:var(--mono); font-size:18px; font-weight:900; margin-top:6px}

    .filters{display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:10px 0 0 0;}
    .filters input,.filters select{background:transparent; color:var(--text); border:1px solid var(--line); border-radius:10px; padding:8px 10px;}
    .filters .pillbtn{cursor:pointer; border:1px solid var(--line); background:transparent; color:var(--text);
                     border-radius:999px; padding:7px 10px; font-weight:750}
    .filters .pillbtn.active{border-color:rgba(103,183,255,.65); background:rgba(103,183,255,.10);}
    .filters .rc{color:var(--muted); font-size:12px; font-family:var(--mono); margin-left:auto}

    .tablewrap{overflow:auto; border-radius:14px; border:1px solid var(--line); background:var(--panel2);}
    .tbl{width:100%; border-collapse:separate; border-spacing:0; font-size:12px;}
    .tbl th, .tbl td{border-bottom:1px solid var(--line); padding:9px 10px; vertical-align:top; text-align:left; white-space:nowrap;}
    .tbl th{position:sticky; top:0; background:rgba(18,28,57,.92); backdrop-filter: blur(6px); z-index:2; font-weight:900; cursor:pointer;}
    [data-theme="light"] .tbl th{background:rgba(255,255,255,.92);}
    .tbl tbody tr:nth-child(odd) td{background:rgba(255,255,255,.02);}
    .tbl tbody tr:hover td{background:rgba(103,183,255,.08);}
    .tbl .num{text-align:right; font-variant-numeric: tabular-nums; font-family:var(--mono);}
    .tbl .muted{color:var(--muted); font-size:11px;}

    .badge{display:inline-flex; align-items:center; gap:6px; border:1px solid var(--line); border-radius:999px;
           padding:2px 8px; font-weight:900; font-size:11px; letter-spacing:.2px}
    .badge.pill{}
    .badge.chip{border-radius:10px; padding:2px 7px;}
    .st-open{border-color:rgba(103,183,255,.55); background:rgba(103,183,255,.12);}
    .st-closed{border-color:rgba(169,179,214,.35); background:rgba(169,179,214,.10);}
    .fl-long{border-color:rgba(35,209,139,.55); background:rgba(35,209,139,.12);}
    .fl-short{border-color:rgba(255,95,95,.55); background:rgba(255,95,95,.12);}
    .fl-flat{border-color:rgba(169,179,214,.35); background:rgba(169,179,214,.10);}
    .act-buy{border-color:rgba(255,95,95,.55); background:rgba(255,95,95,.10);}
    .act-sell{border-color:rgba(35,209,139,.55); background:rgba(35,209,139,.10);}

    .pos{color:var(--good) !important;}
    .neg{color:var(--bad) !important;}
    .zero{color:var(--muted) !important;}

    .clickrow{cursor:pointer;}
    .chev{display:inline-block; width:16px; text-align:center; margin-right:6px; color:var(--muted)}
    .viewtr{color:var(--accent); font-weight:900;}
    .drillrow{display:none;}
    .drill{padding:10px; background:rgba(0,0,0,.08); border-radius:14px;}
    [data-theme="light"] .drill{background:rgba(37,99,235,.06);}
    .subtotals{display:grid; grid-template-columns: repeat(5, minmax(140px, 1fr)); gap:8px; margin-bottom:10px;}
    @media (max-width: 1100px){ .subtotals{grid-template-columns: repeat(2, minmax(160px, 1fr));} }
    .subtotals .k{color:var(--muted); font-size:11px; font-weight:900; text-transform:uppercase; letter-spacing:.4px;}
    .subtotals .v{font-family:var(--mono); font-size:13px; font-weight:900; margin-top:3px; display:block}

    .mini{display:flex; align-items:center; gap:10px;}
    .bar{height:10px; width:140px; border-radius:999px; background:rgba(169,179,214,.15); overflow:hidden; border:1px solid var(--line);}
    .bar > span{display:block; height:100%; width:0%; background:var(--good);}
    .bar.neg > span{background:var(--bad);}

    .empty{color:var(--muted); padding:10px 2px; font-size:12px;}

    @media print{
      :root{ --bg:#ffffff; --panel:#ffffff; --panel2:#ffffff; --text:#000000; --muted:#333333; --line:#dddddd; --shadow:none; }
      body{background:#fff;}
      .tabs, .filters, .btn, .note{display:none !important;}
      .tab{display:block !important;}
      .card{box-shadow:none;}
      .tbl th{position:static;}
      .tablewrap{overflow:visible;}
      .drillrow{display:table-row;}
    }
    """

    js = """
    function showTab(tabId){
      document.querySelectorAll('.tab').forEach(t=>t.classList.remove('active'));
      document.querySelectorAll('.tabbtn').forEach(b=>b.classList.remove('active'));
      document.getElementById(tabId).classList.add('active');
      document.querySelector('[data-tab=\"'+tabId+'\"]').classList.add('active');
    }

    function toggleTheme(){
      const root = document.documentElement;
      const cur = root.getAttribute('data-theme') || 'dark';
      const next = (cur === 'dark') ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      localStorage.setItem('ta_theme', next);
      const b = document.getElementById('themeBtn');
      if(b) b.textContent = (next === 'dark') ? 'Light mode' : 'Dark mode';
    }

    function initTheme(){
      const saved = localStorage.getItem('ta_theme') || 'dark';
      document.documentElement.setAttribute('data-theme', saved);
      const b = document.getElementById('themeBtn');
      if(b) b.textContent = (saved === 'dark') ? 'Light mode' : 'Dark mode';
    }

    function parseNum(s){
      if(s === null || s === undefined) return 0;
      const x = String(s).replace(/[^0-9.\\-]/g,'').trim();
      if(!x) return 0;
      const v = Number(x);
      return Number.isFinite(v) ? v : 0;
    }
    function parseDate(s){
      // dd-Mon-yyyy
      const m = String(s||'').match(/(\\d{2})-([A-Za-z]{3})-(\\d{4})/);
      if(!m) return 0;
      const map = {Jan:0,Feb:1,Mar:2,Apr:3,May:4,Jun:5,Jul:6,Aug:7,Sep:8,Oct:9,Nov:10,Dec:11};
      const d = Number(m[1]); const mon = map[m[2]]; const y = Number(m[3]);
      const dt = new Date(y, mon, d);
      return dt.getTime() || 0;
    }

    function attachSorting(){
      document.querySelectorAll('table[data-role=\"sortable\"]').forEach(tbl=>{
        const ths = tbl.querySelectorAll('thead th');
        ths.forEach((th, idx)=>{
          th.addEventListener('click', ()=> sortTable(tbl, idx, th.getAttribute('data-type') || 'text'));
        });
      });
    }

    function sortTable(tbl, colIdx, type){
      const tbody = tbl.querySelector('tbody');
      if(!tbody) return;
      const dir = (tbl.getAttribute('data-sort-dir') === 'asc') ? 'desc' : 'asc';
      tbl.setAttribute('data-sort-dir', dir);

      const rows = Array.from(tbody.querySelectorAll('tr')).filter(r=>!r.classList.contains('drillrow'));
      const pairs = rows.map(r=>{
        const rid = r.getAttribute('data-rid');
        const drill = rid ? tbody.querySelector('tr.drillrow[data-rid=\"'+rid+'\"]') : null;
        return {r, drill};
      });

      const getKey = (row)=>{
        const cell = row.children[colIdx];
        const txt = cell ? cell.textContent.trim() : '';
        if(type==='num') return parseNum(txt);
        if(type==='date') return parseDate(txt);
        return txt.toLowerCase();
      };

      pairs.sort((a,b)=>{
        const ka = getKey(a.r); const kb = getKey(b.r);
        if(ka < kb) return dir==='asc' ? -1 : 1;
        if(ka > kb) return dir==='asc' ? 1 : -1;
        return 0;
      });

      pairs.forEach(p=>{ tbody.appendChild(p.r); if(p.drill) tbody.appendChild(p.drill); });
    }

    function setProfitMode(scopeId, mode){
      const scope = document.getElementById(scopeId);
      if(!scope) return;
      scope.setAttribute('data-profit-mode', mode);
      scope.querySelectorAll('.pillbtn[data-mode]').forEach(b=>{
        b.classList.toggle('active', b.getAttribute('data-mode')===mode);
      });
      applyFilters(scopeId);
    }

    function applyFilters(scopeId){
      const scope = document.getElementById(scopeId);
      const tbl = scope ? scope.querySelector('table') : null;
      if(!scope || !tbl) return;
      const search = (scope.querySelector('input[data-role=\"search\"]')?.value || '').toLowerCase().trim();
      const flow = (scope.querySelector('select[data-role=\"flow\"]')?.value || '').toLowerCase().trim();
      const status = (scope.querySelector('select[data-role=\"status\"]')?.value || '').toLowerCase().trim();
      const mode = (scope.getAttribute('data-profit-mode') || 'all');
      const tbody = tbl.querySelector('tbody');
      if(!tbody) return;

      let shown = 0;
      const rows = Array.from(tbody.querySelectorAll('tr')).filter(r=>!r.classList.contains('drillrow'));
      rows.forEach(r=>{
        const rid = r.getAttribute('data-rid');
        const drill = rid ? tbody.querySelector('tr.drillrow[data-rid=\"'+rid+'\"]') : null;

        const hay = (r.getAttribute('data-search') || '').toLowerCase();
        const rflow = (r.getAttribute('data-flow') || '').toLowerCase();
        const rstatus = (r.getAttribute('data-status') || '').toLowerCase();
        const pl = parseNum(r.getAttribute('data-pl') || '0');

        let ok = true;
        if(search && !hay.includes(search)) ok = false;
        if(flow && flow !== 'all' && rflow !== flow) ok = false;
        if(status && status !== 'all' && rstatus !== status) ok = false;
        if(mode==='profit' && !(pl>0)) ok = false;
        if(mode==='loss' && !(pl<0)) ok = false;

        r.style.display = ok ? '' : 'none';
        if(drill) drill.style.display = 'none'; // hide drills on filter changes
        if(ok) shown++;
      });

      const rc = scope.querySelector('[data-role=\"rowcount\"]');
      if(rc) rc.textContent = shown + ' rows';
    }

    function resetFilters(scopeId){
      const scope = document.getElementById(scopeId);
      if(!scope) return;
      const s = scope.querySelector('input[data-role=\"search\"]'); if(s) s.value='';
      const f = scope.querySelector('select[data-role=\"flow\"]'); if(f) f.value='all';
      const st = scope.querySelector('select[data-role=\"status\"]'); if(st) st.value='all';
      setProfitMode(scopeId, 'all');
      applyFilters(scopeId);
    }

    function toggleDrill(rid){
      const drill = document.querySelector('tr.drillrow[data-rid=\"'+rid+'\"]');
      const row = document.querySelector('tr.clickrow[data-rid=\"'+rid+'\"]');
      if(!drill || !row) return;
      const open = drill.style.display !== 'none' && drill.style.display !== '';
      const newShow = (drill.style.display === 'table-row');
      const show = !newShow;
      drill.style.display = show ? 'table-row' : 'none';
      const chev = row.querySelector('[data-role=\"chev\"]');
      if(chev) chev.textContent = show ? '▾' : '▸';
    }

    function attachDrillToggles(){
      document.querySelectorAll('tr.clickrow[data-rid]').forEach(r=>{
        r.addEventListener('click', (e)=>{
          const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
          if(tag==='a' || tag==='button' || tag==='input' || tag==='select') return;
          toggleDrill(r.getAttribute('data-rid'));
        });
      });
    }

    window.addEventListener('DOMContentLoaded', ()=>{
      initTheme();
      showTab('tab-open');
      attachSorting();
      attachDrillToggles();
      ['open-scope','closed-scope'].forEach(id=>applyFilters(id));
    });
    """

    def _kpi_card(title: str, value: float, *, is_money: bool = True) -> str:
        vtxt = fmt_money(value) if is_money else fmt_qty(value)
        cls = pnl_class(value) if is_money else ""
        return f'<div class="card kpi"><div class="k">{html.escape(title)}</div><div class="v {cls}">{vtxt}</div></div>'

    kpi_cards = "".join(
        [
            _kpi_card("Total Open P&L", total_open_pl),
            _kpi_card("Total Booked P&L", total_booked_pl),
            _kpi_card("Total Unrealized P&L", total_unrel_pl),
            _kpi_card("Total Trade Cost", total_trade_cost),
            _kpi_card("Open Strategies", float(open_strat_count), is_money=False),
            _kpi_card("Closed Strategies", float(closed_strat_count), is_money=False),
        ]
    )


    def _insight_item(label: str, value: str, cls: str = "") -> str:
        return f'<div class="kpi"><div class="k">{html.escape(label)}</div><div class="v {cls}">{value}</div></div>'

    def _cont_line(s: Optional[pd.Series], pl_col: str = "pl") -> str:
        if s is None or s is False:
            return '<span class="muted">n/a</span>'
        cont = str(s.get("cont", ""))
        tcode = str(s.get("tcode", ""))
        plv = float(s.get(pl_col, 0.0))
        lab = parse_contract_label(cont)
        headline = f"{html.escape(tcode)} · {html.escape(lab.get('label',''))}"
        sub = html.escape(lab.get("expiry", ""))
        return f'<div><div style="font-weight:900">{headline}</div><div class="muted">{sub}</div><div class="{pnl_class(plv)}" style="font-family:var(--mono); font-weight:900">{fmt_money(plv)}</div></div>'

    def _strat_line(s: Optional[pd.Series], pl_col: str = "total_pl") -> str:
        if s is None or s is False:
            return '<span class="muted">n/a</span>'
        tcode = str(s.get("tcode", ""))
        opendt = s.get("opendt", "")
        closedt = s.get("closedt", "")
        plv = float(s.get(pl_col, 0.0))
        od = fmt_date(pd.Series([opendt])).iloc[0] if opendt is not None else ""
        cd = fmt_date(pd.Series([closedt])).iloc[0] if closedt is not None else ""
        sub = " · ".join([x for x in [("Open: " + od) if od else "", ("Close: " + cd) if cd else ""] if x])
        return (
            f'<div><div style="font-weight:900">{html.escape(tcode)}</div>'
            f'<div class="muted">{html.escape(sub)}</div>'
            f'<div class="{pnl_class(plv)}" style="font-family:var(--mono); font-weight:900">{fmt_money(plv)}</div></div>'
        )

    open_insights = (
        '<div class="grid" style="grid-template-columns: repeat(4, minmax(220px, 1fr)); gap:12px;">'
        + _insight_item("Biggest open profit strategy", _strat_line(open_best_strat, pl_col="total_pl"))
        + _insight_item("Biggest open loss strategy", _strat_line(open_worst_strat, pl_col="total_pl"))
        + _insight_item(
            "Total short exposure close cash (pay)",
            f'<span class="neg" style="font-family:var(--mono); font-weight:900">{fmt_money(total_short_close_cash)}</span>',
        )
        + _insight_item(
            "Total long close cash (receive)",
            f'<span class="pos" style="font-family:var(--mono); font-weight:900">{fmt_money(total_long_close_cash)}</span>',
        )
        + "</div>"
    )

    closed_insights = (
        '<div class="grid" style="grid-template-columns: repeat(4, minmax(220px, 1fr)); gap:12px;">'
        + _insight_item(
            "Best closed strategy",
            _strat_line(best_closed_strat, pl_col="total_pl"),
        )
        + _insight_item(
            "Worst closed strategy",
            _strat_line(worst_closed_strat, pl_col="total_pl"),
        )
        + _insight_item("Win / Loss count", f'<span style="font-family:var(--mono); font-weight:900">{win_count} / {loss_count}</span>')
        + _insight_item(
            "Average closed P&L",
            f'<span class="{pnl_class(avg_closed_pl)}" style="font-family:var(--mono); font-weight:900">{fmt_money(avg_closed_pl)}</span>',
        )
        + "</div>"
    )

    fund_insights = (
        '<div class="grid" style="grid-template-columns: repeat(4, minmax(220px, 1fr)); gap:12px;">'
        + _insight_item(
            "Best net credit day",
            f'<span style="font-weight:900">{html.escape(fmt_date(pd.Series([best_day.get("trade_day")])).iloc[0] if best_day is not None else "")}</span>'
            f'<div class="{pnl_class(float(best_day.get("net_credit",0.0)) if best_day is not None else 0.0)}" style="font-family:var(--mono); font-weight:900">{fmt_money(float(best_day.get("net_credit",0.0)) if best_day is not None else 0.0)}</div>',
        )
        + _insight_item(
            "Worst net credit day",
            f'<span style="font-weight:900">{html.escape(fmt_date(pd.Series([worst_day.get("trade_day")])).iloc[0] if worst_day is not None else "")}</span>'
            f'<div class="{pnl_class(float(worst_day.get("net_credit",0.0)) if worst_day is not None else 0.0)}" style="font-family:var(--mono); font-weight:900">{fmt_money(float(worst_day.get("net_credit",0.0)) if worst_day is not None else 0.0)}</div>',
        )
        + _insight_item(
            "Current month net credit",
            f'<span class="{pnl_class(current_month_net)}" style="font-family:var(--mono); font-weight:900">{fmt_money(current_month_net)}</span>',
        )
        + _insight_item(
            "Close-out net cash (options)",
            f'<span class="{pnl_class(float(close_summary.get("net_cash", pd.Series([0.0])).iloc[0]) if not close_summary.empty else 0.0)}" style="font-family:var(--mono); font-weight:900">'
            f'{fmt_money(float(close_summary.get("net_cash", pd.Series([0.0])).iloc[0]) if not close_summary.empty else 0.0)}</span>',
        )
        + "</div>"
    )

    open_summary_html = '<div class="tablewrap">' + table_html(
        open_strategy,
        columns=open_strategy_cols,
        money_cols=["trade_cost", "booked_pl", "unrel_pl", "total_pl"],
        date_cols=["opendt"],
        badge_cols={"status": "pill"},
        pnl_cols=["booked_pl", "unrel_pl", "total_pl"],
        table_id="open-summary",
    ) + "</div>"

    closed_summary_html = '<div class="tablewrap">' + table_html(
        closed_strategy,
        columns=closed_strategy_cols,
        money_cols=["trade_cost", "booked_pl", "total_pl"],
        date_cols=["closedt", "opendt"],
        badge_cols={"status": "pill"},
        pnl_cols=["booked_pl", "total_pl"],
        table_id="closed-summary",
    ) + "</div>"

    def contract_table_html(contract_df: pd.DataFrame, *, table_id: str, scope_id: str) -> str:
        if contract_df.empty:
            return '<div class="empty">No records found.</div>'

        rows: list[str] = []
        rows.append(f'<table class="tbl" id="{html.escape(table_id)}" data-role="sortable">')
        rows.append("<thead><tr>")
        headers = [
            ("", "text"),
            ("tcode", "text"),
            ("contract", "text"),
            ("buy_qty", "num"),
            ("sell_qty", "num"),
        ]
        extra = []
        if "net_qty" in contract_df.columns:
            extra.append(("net_qty", "num"))
        if "flow" in contract_df.columns:
            extra.append(("flow", "text"))
        if "ltp" in contract_df.columns:
            extra.append(("ltp", "num"))
        extra += [("buy_value", "num"), ("sell_value", "num"), ("trade_cost", "num"), ("pl", "num")]
        if "status" in contract_df.columns:
            extra.append(("status", "text"))
        headers += extra

        for h, ty in headers:
            label = h if h else " "
            rows.append(f'<th data-type="{ty}">{html.escape(label)}</th>')
        rows.append("</tr></thead><tbody>")

        for i, r in contract_df.reset_index(drop=True).iterrows():
            rid = f"{scope_id}-{i}"
            tcode = str(r.get("tcode", ""))
            cont = str(r.get("cont", ""))
            lab = parse_contract_label(cont)
            status = str(r.get("status", ""))
            flow = str(r.get("flow", ""))
            plv = float(r.get("pl", 0.0))

            search = " ".join([tcode, cont, lab.get("label", ""), lab.get("expiry", "")]).strip()
            chev = '<span class="chev" data-role="chev">▸</span>'
            view = '<span class="viewtr">View trades</span>'

            contract_cell = (
                f'<div style="font-weight:900">{html.escape(lab.get("label", cont))}</div>'
                f'<div class="muted">{html.escape(lab.get("expiry",""))}</div>'
                f'<div class="muted" style="font-family:var(--mono)">{html.escape(cont)}</div>'
            )

            row_attrs = (
                f'data-rid="{html.escape(rid)}" '
                f'data-search="{html.escape(search)}" '
                f'data-pl="{plv}" '
                f'data-flow="{html.escape(flow)}" '
                f'data-status="{html.escape(status)}"'
            )

            rows.append(f'<tr class="clickrow" {row_attrs}>')
            rows.append(f"<td>{chev}{view}</td>")
            rows.append(f"<td>{html.escape(tcode)}</td>")
            rows.append(f"<td>{contract_cell}</td>")
            rows.append(f'<td class="num">{fmt_qty(r.get("buy_qty",0))}</td>')
            rows.append(f'<td class="num">{fmt_qty(r.get("sell_qty",0))}</td>')
            if "net_qty" in contract_df.columns:
                rows.append(f'<td class="num">{fmt_qty(r.get("net_qty",0))}</td>')
            if "flow" in contract_df.columns:
                rows.append(f"<td>{badge_html(flow)}</td>")
            if "ltp" in contract_df.columns:
                rows.append(f'<td class="num">{fmt_money(r.get("ltp",0.0))}</td>')
            rows.append(f'<td class="num">{fmt_money(r.get("buy_value",0.0))}</td>')
            rows.append(f'<td class="num">{fmt_money(r.get("sell_value",0.0))}</td>')
            rows.append(f'<td class="num">{fmt_money(r.get("trade_cost",0.0))}</td>')
            rows.append(f'<td class="num {pnl_class(plv)}">{fmt_money(plv)}</td>')
            if "status" in contract_df.columns:
                rows.append(f"<td>{badge_html(status)}</td>")
            rows.append("</tr>")

            drill = drilldown_html(tcode=tcode, cont=cont, trades_df=drill_trades, row_id=f"drill-{rid}")
            rows.append(f'<tr class="drillrow" data-rid="{html.escape(rid)}"><td colspan="{len(headers)}">{drill}</td></tr>')

        rows.append("</tbody></table>")
        return '<div class="tablewrap">' + "".join(rows) + "</div>"

    # Redesign open contracts table (compact: open_qty, flow, avg_price, ltp, cost, pl, status)
    open_contracts_view = open_contracts.copy()
    if "net_qty" in open_contracts_view.columns:
        open_contracts_view["open_qty"] = open_contracts_view["net_qty"].abs().astype(int)
    else:
        open_contracts_view["open_qty"] = 0

    def _avg_price_row(r: pd.Series) -> float:
        try:
            net_qty = float(r.get("net_qty", 0.0))
            buy_value = float(r.get("buy_value", 0.0))
            sell_value = float(r.get("sell_value", 0.0))
        except Exception:
            return 0.0
        if net_qty > 0:
            return (buy_value - sell_value) / net_qty if net_qty else 0.0
        if net_qty < 0:
            return (sell_value - buy_value) / abs(net_qty) if net_qty else 0.0
        return 0.0

    open_contracts_view["avg_price"] = open_contracts_view.apply(_avg_price_row, axis=1)

    def open_contract_table_html(contract_df: pd.DataFrame, *, table_id: str, scope_id: str) -> str:
        if contract_df.empty:
            return '<div class="empty">No records found.</div>'

        rows: list[str] = []
        rows.append(f'<table class="tbl" id="{html.escape(table_id)}" data-role="sortable">')
        rows.append("<thead><tr>")
        headers = [
            ("", "text"),
            ("tcode", "text"),
            ("contract", "text"),
            ("open_qty", "num"),
            ("flow", "text"),
            ("avg_price", "num"),
            ("ltp", "num"),
            ("trade_cost", "num"),
            ("pl", "num"),
            ("status", "text"),
        ]
        for h, ty in headers:
            label = h if h else " "
            rows.append(f'<th data-type="{ty}">{html.escape(label)}</th>')
        rows.append("</tr></thead><tbody>")

        for i, r in contract_df.reset_index(drop=True).iterrows():
            rid = f"{scope_id}-{i}"
            tcode = str(r.get("tcode", ""))
            cont = str(r.get("cont", ""))
            lab = parse_contract_label(cont)
            status = str(r.get("status", ""))
            flow = str(r.get("flow", ""))
            plv = float(r.get("pl", 0.0))

            search = " ".join([tcode, cont, lab.get("label", ""), lab.get("expiry", "")]).strip()
            chev = '<span class="chev" data-role="chev">▸</span>'
            view = '<span class="viewtr">View trades</span>'

            contract_cell = (
                f'<div style="font-weight:900">{html.escape(lab.get("label", cont))}</div>'
                f'<div class="muted">{html.escape(lab.get("expiry",""))}</div>'
                f'<div class="muted" style="font-family:var(--mono)">{html.escape(cont)}</div>'
            )

            row_attrs = (
                f'data-rid="{html.escape(rid)}" '
                f'data-search="{html.escape(search)}" '
                f'data-pl="{plv}" '
                f'data-flow="{html.escape(flow)}" '
                f'data-status="{html.escape(status)}"'
            )

            rows.append(f'<tr class="clickrow" {row_attrs}>')
            rows.append(f"<td>{chev}{view}</td>")
            rows.append(f"<td>{html.escape(tcode)}</td>")
            rows.append(f"<td>{contract_cell}</td>")
            rows.append(f'<td class="num">{fmt_qty(r.get("open_qty",0))}</td>')
            rows.append(f"<td>{badge_html(flow)}</td>")
            rows.append(f'<td class="num">{fmt_money(r.get("avg_price",0.0))}</td>')
            rows.append(f'<td class="num">{fmt_money(r.get("ltp",0.0))}</td>')
            rows.append(f'<td class="num">{fmt_money(r.get("trade_cost",0.0))}</td>')
            rows.append(f'<td class="num {pnl_class(plv)}">{fmt_money(plv)}</td>')
            rows.append(f"<td>{badge_html(status)}</td>")
            rows.append("</tr>")

            drill = drilldown_html(tcode=tcode, cont=cont, trades_df=drill_trades, row_id=f"drill-{rid}")
            rows.append(f'<tr class="drillrow" data-rid="{html.escape(rid)}"><td colspan="{len(headers)}">{drill}</td></tr>')

        rows.append("</tbody></table>")
        return '<div class="tablewrap">' + "".join(rows) + "</div>"

    open_contract_html = open_contract_table_html(open_contracts_view, table_id="open-contracts", scope_id="open-scope")
    closed_contract_html = contract_table_html(closed_contracts, table_id="closed-contracts", scope_id="closed-scope")

    def flow_table_with_bars(df: pd.DataFrame, *, date_col: str, id_: str) -> str:
        if df.empty:
            return '<div class="empty">No records found.</div>'
        d = df.copy()
        # newest first
        if date_col in d.columns:
            d = d.sort_values(date_col, ascending=False)
        max_abs = float(d["net_credit"].abs().max()) if "net_credit" in d.columns and len(d) else 0.0
        max_abs = max_abs if max_abs > 0 else 1.0

        rows: list[str] = []
        rows.append(f'<table class="tbl" id="{html.escape(id_)}" data-role="sortable">')
        rows.append("<thead><tr>")
        for h, ty in [(date_col, "date"), ("gross_credit", "num"), ("trade_cost", "num"), ("net_credit", "num"), ("", "text")]:
            label = h if h else " "
            rows.append(f'<th data-type="{ty}">{html.escape(label)}</th>')
        rows.append("</tr></thead><tbody>")
        for _i, r in d.iterrows():
            dv = r.get(date_col, "")
            dtxt = fmt_date(pd.Series([dv])).iloc[0] if date_col in d.columns else str(dv)
            net = float(r.get("net_credit", 0.0))
            pct = min(100.0, abs(net) / max_abs * 100.0)
            bar_cls = "bar neg" if net < 0 else "bar"
            bar = f'<div class="mini"><div class="{bar_cls}"><span style="width:{pct:.2f}%"></span></div></div>'
            rows.append("<tr>")
            rows.append(f"<td>{html.escape(dtxt)}</td>")
            rows.append(f'<td class="num">{fmt_money(r.get("gross_credit",0.0))}</td>')
            rows.append(f'<td class="num">{fmt_money(r.get("trade_cost",0.0))}</td>')
            rows.append(f'<td class="num {pnl_class(net)}">{fmt_money(net)}</td>')
            rows.append(f"<td>{bar}</td>")
            rows.append("</tr>")
        rows.append("</tbody></table>")
        return '<div class="tablewrap">' + "".join(rows) + "</div>"

    daily_html = flow_table_with_bars(daily, date_col="trade_day", id_="flow-daily")
    weekly_html = flow_table_with_bars(weekly, date_col="trade_week", id_="flow-weekly")
    monthly_html = flow_table_with_bars(monthly, date_col="trade_month", id_="flow-monthly")

    close_summary_html = '<div class="tablewrap">' + table_html(
        close_summary,
        columns=["open_option_contracts", "missing_or_zero_ltp", "cash_to_pay", "cash_to_receive", "net_cash"],
        money_cols=["cash_to_pay", "cash_to_receive", "net_cash"],
        table_id="close-summary",
        pnl_cols=["net_cash"],
    ) + "</div>"

    if not close_details.empty and "close_cash" in close_details.columns:
        close_details = close_details.copy()
        close_details["abs_close_cash"] = close_details["close_cash"].abs()
        close_details = close_details.sort_values("abs_close_cash", ascending=False).drop(columns=["abs_close_cash"])

    close_detail_html = '<div class="tablewrap">' + table_html(
        close_details,
        columns=["tcode", "cont", "flow", "net_qty", "ltp", "close_action", "close_qty", "close_cash"],
        money_cols=["ltp", "close_cash"],
        qty_cols=["net_qty", "close_qty"],
        badge_cols={"flow": "pill", "close_action": "chip"},
        pnl_cols=["close_cash"],
        table_id="close-details",
    ) + "</div>"

    created_at = REPORT_TS.strftime("%d-%b-%Y %H:%M:%S")

    def _filters_controls_html(scope_id: str) -> str:
        return f"""
        <div class="filters">
          <input type="text" placeholder="Search tcode / contract…" data-role="search" oninput="applyFilters('{html.escape(scope_id)}')" />
          <select data-role="flow" onchange="applyFilters('{html.escape(scope_id)}')">
            <option value="all">All flows</option>
            <option value="long">Long</option>
            <option value="short">Short</option>
            <option value="flat">Flat</option>
          </select>
          <select data-role="status" onchange="applyFilters('{html.escape(scope_id)}')">
            <option value="all">All status</option>
            <option value="open">Open</option>
            <option value="closed">Closed</option>
          </select>
          <button class="pillbtn active" data-mode="all" onclick="setProfitMode('{html.escape(scope_id)}','all')">Show all</button>
          <button class="pillbtn" data-mode="profit" onclick="setProfitMode('{html.escape(scope_id)}','profit')">Profit only</button>
          <button class="pillbtn" data-mode="loss" onclick="setProfitMode('{html.escape(scope_id)}','loss')">Loss only</button>
          <button class="btn" onclick="resetFilters('{html.escape(scope_id)}')">Reset filters</button>
          <span class="rc" data-role="rowcount">0 rows</span>
        </div>
        """

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Trade Analysis Report</title>
  <style>{css}</style>
</head>
<body>
  <div class="wrap">
    <div class="hdr">
      <h1>Trade Analysis Report</h1>
      <div class="meta">
        <span>Generated on: {html.escape(created_at)}</span>
        <button class="btn" id="themeBtn" onclick="toggleTheme()">Light mode</button>
        <button class="btn" onclick="window.print()">Print / Save PDF</button>
      </div>
    </div>

    <div class="grid kpis">
      {kpi_cards}
    </div>

    <div class="tabs">
      <button class="tabbtn active" data-tab="tab-open" onclick="showTab('tab-open')">Open Position</button>
      <button class="tabbtn" data-tab="tab-closed" onclick="showTab('tab-closed')">Closed Position</button>
      <button class="tabbtn" data-tab="tab-flow" onclick="showTab('tab-flow')">Fund Flow</button>
    </div>

    <div id="tab-open" class="tab active">
      <div class="card">
        <h2>Open Insights</h2>
        <div class="sub">Quick signals on what is working, what is hurting, and what cash is needed if you close.</div>
        {open_insights}
      </div>

      <div class="card" style="margin-top:12px;">
        <h2>Summary of Open Position</h2>
        <div class="sub">Strategy-level totals grouped by <span style="font-family:var(--mono)">tcode</span>.</div>
        {open_summary_html}
      </div>

      <div class="card" style="margin-top:12px;">
        <h2>Contract of Open Position</h2>
        <div class="sub">Contract-level P&L and exposure. Click a row to drill into the trade timeline.</div>
        <div id="open-scope" data-profit-mode="all">
          {_filters_controls_html("open-scope")}
          {open_contract_html}
        </div>
      </div>
    </div>

    <div id="tab-closed" class="tab">
      <div class="card">
        <h2>Closed Insights</h2>
        <div class="sub">What worked, what didn’t, and overall hit-rate.</div>
        {closed_insights}
      </div>

      <div class="card" style="margin-top:12px;">
        <h2>Summary of Closed Position</h2>
        <div class="sub">Strategy-level results for fully closed strategies.</div>
        {closed_summary_html}
      </div>

      <div class="card" style="margin-top:12px;">
        <h2>Contract of Closed Position</h2>
        <div class="sub">Contract-level breakdown for each closed strategy. Click to see all trades.</div>
        <div id="closed-scope" data-profit-mode="all">
          {_filters_controls_html("closed-scope")}
          {closed_contract_html}
        </div>
      </div>
    </div>

    <div id="tab-flow" class="tab">
      <div class="card">
        <h2>Fund Flow Insights</h2>
        <div class="sub">Net credit over time and cash impact of closing open option positions now.</div>
        {fund_insights}
      </div>

      <div class="card" style="margin-top:12px;">
        <h2>Daily wise net credit</h2>
        <div class="sub">Net premium cash-flow per day (after costs). Newest first.</div>
        {daily_html}
      </div>
      <div class="card" style="margin-top:12px;">
        <h2>Weekly wise net credit</h2>
        <div class="sub">Net premium cash-flow by ISO week. Newest first.</div>
        {weekly_html}
      </div>
      <div class="card" style="margin-top:12px;">
        <h2>Monthly wise net credit</h2>
        <div class="sub">Net premium cash-flow by month. Newest first.</div>
        {monthly_html}
      </div>
      <div class="card" style="margin-top:12px;">
        <h2>Cash to receive/pay if I close all open option contracts now</h2>
        <div class="sub">Uses current LTP from the open position file to estimate close-out cash impact.</div>
        {close_summary_html}
        {close_detail_html}
      </div>
    </div>
  </div>

  <script>{js}</script>
</body>
</html>
"""

    with open(report_file, "w", encoding="utf-8") as f:
        f.write(doc)

    print(f"HTML report created: {report_file}")

    if os.name == "nt":
        try:
            os.startfile(str(report_file))  # type: ignore[attr-defined]
        except OSError as e:
            print(f"Could not open HTML report: {e}")

    return report_file


def main():
    global elapsed
    # ---------------------------------------------------------------------
    # Execute
    # ---------------------------------------------------------------------
    write_html_report()

    elapsed = datetime.now() - REPORT_TS
    print(f"Completed in {elapsed.total_seconds():.2f} seconds.")


if __name__ == "__main__":
    main()
