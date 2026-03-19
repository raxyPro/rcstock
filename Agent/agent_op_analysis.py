from datetime import datetime
t0 = datetime.now()
print("Report Generation Begins ....", t0)
import os
import pandas as pd

import srv_trade as st
import importlib

t1 = datetime.now()
print("Libraries Loaded ....", t1)

# --------------------------------------------------
# FILTER OPTION  →  set to: "open" | "closed" | "all"
# --------------------------------------------------
PRINT_FILTER = "open"   # ← change this value

# Strategies listed here always appear in the report regardless of PRINT_FILTER
FORCE_INCLUDE = {
    "NoCode-Open",
    "NoCode-Close",
}

# --------------------------------------------------
# file paths
# --------------------------------------------------
base_dir = r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading"

st.getOpenPosCSV(base_dir)


print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Open Position Done")

trade_file = os.path.join(base_dir, "trade_logs_copy.csv")
op_file   = os.path.join(base_dir, "open_pos.csv")
out_path   = os.path.join(base_dir, "Trade_Review_Report.txt")

def _file_age_str(fpath):
    mt = os.path.getmtime(fpath)
    age = datetime.now() - datetime.fromtimestamp(mt)
    return (f"{os.path.basename(fpath)}: "
            f"{age.days}d {age.seconds//3600}h {(age.seconds%3600)//60}m old  "
            f"(modified: {datetime.fromtimestamp(mt):%Y-%m-%d %H:%M:%S})")

print(_file_age_str(trade_file))
print(_file_age_str(op_file))

# --------------------------------------------------
# read strategy trade file
# --------------------------------------------------
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Reading trade file...")
df = pd.read_csv(trade_file)
df.columns = [c.strip().lower() for c in df.columns]

df["tcode"] = df["tcode"].astype(str).str.strip()
df["cont"]  = df["cont"].astype(str).str.strip()
df["act"]   = df["act"].astype(str).str.strip().str.title()
df["qty"]   = pd.to_numeric(df["qty"],   errors="coerce").fillna(0)
df["entp"]  = pd.to_numeric(df["entp"],  errors="coerce").fillna(0)
df["value"] = pd.to_numeric(df["value"], errors="coerce").fillna(0)
df["tdate"] = pd.to_datetime(df["tdate"], format="%d-%b-%y", errors="coerce")

df = df[df["act"].isin(["Buy", "Sell"])].copy()
df = df[df["tcode"].ne("")].copy()
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Trade file read: {len(df)} rows, {df['tcode'].nunique()} strategies")
print(f"  strategies in trade file: {sorted(df['tcode'].unique().tolist())}")

# --------------------------------------------------
# read LTP file
# --------------------------------------------------
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Reading Open Position file...")
ltp_df = pd.read_csv(op_file)
ltp_df.columns = [c.strip().lower() for c in ltp_df.columns]
# cont is already built by getOpenPos() — just normalise the string
ltp_df["cont"] = ltp_df["cont"].astype(str).str.strip()
ltp_df["ltp"]  = pd.to_numeric(ltp_df["ltp"], errors="coerce")

ltp_map = (
    ltp_df.dropna(subset=["ltp"])
          .groupby("cont", as_index=False)["ltp"]
          .last()
)

df = df.drop(columns=["ltp"], errors="ignore")
df = df.merge(ltp_map, on="cont", how="left")
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] LTP merged: {ltp_map['cont'].nunique()} LTP entries")


# --------------------------------------------------
# realized PL contract-wise
# --------------------------------------------------
rep = (
    df.groupby(["tcode", "cont", "act"])["value"]
      .sum()
      .unstack(fill_value=0)
      .reset_index()
)
rep.columns.name = None

if "Buy"  not in rep.columns: rep["Buy"]  = 0.0
if "Sell" not in rep.columns: rep["Sell"] = 0.0

rep["realized_pl"] = rep["Sell"] - rep["Buy"]

# --------------------------------------------------
# open position qty and mtm
# --------------------------------------------------
pos = (
    df.assign(
        qty_signed=lambda x: x.apply(
            lambda r: r["qty"] if r["act"] == "Buy" else -r["qty"], axis=1
        )
    )
    .groupby(["tcode", "cont"], as_index=False)
    .agg(
        net_qty=("qty_signed", "sum"),
        ltp=("ltp", "last"),
        start_date=("tdate", "min")
    )
)

rep = rep.merge(pos, on=["tcode", "cont"], how="left")

rep["mtm"]      = rep["net_qty"] * rep["ltp"]
rep["total_pl"] = rep["realized_pl"] + rep["mtm"].fillna(0)

# For futures, "value" in trade file is notional (qty × price), so realized_pl and mtm
# show notional entry cost / market value — not P&L.  total_pl is already correct,
# so reclassify: realized_pl=0, mtm=total_pl (= actual open P&L).
_is_fut = rep["cont"].str.startswith("FUT-")
rep.loc[_is_fut, "realized_pl"] = 0.0
rep.loc[_is_fut, "mtm"]         = rep.loc[_is_fut, "total_pl"]

rep["position_status"] = rep["net_qty"].apply(
    lambda x: "Closed" if pd.isna(x) or x == 0 else "Open"
)

# --------------------------------------------------
# strategy totals and start date
# --------------------------------------------------
strategy_total = (
    rep.groupby("tcode", as_index=False)["total_pl"]
       .sum()
       .rename(columns={"total_pl": "strategy_pl"})
)
strategy_start = (
    df.groupby("tcode", as_index=False)["tdate"]
      .min()
      .rename(columns={"tdate": "strategy_start"})
)

rep = rep.merge(strategy_total, on="tcode", how="left")
rep = rep.merge(strategy_start, on="tcode", how="left")
rep = rep.sort_values(["strategy_start", "tcode", "cont"]).reset_index(drop=True)
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Strategy report built: {rep['tcode'].nunique()} strategies")

# --------------------------------------------------
# helper: strategy-level status
# --------------------------------------------------
def strategy_status(g):
    """Returns 'CLOSED' if every leg has net_qty == 0, else 'OPEN'."""
    return "CLOSED" if (g["position_status"] == "Closed").all() else "OPEN"

# --------------------------------------------------
# apply filter to strategy groups
# --------------------------------------------------
filter_val = PRINT_FILTER.strip().lower()
if filter_val not in ("open", "closed", "all"):
    raise ValueError("PRINT_FILTER must be 'open', 'closed', or 'all'")

def include_strategy(g):
    tcode = g["tcode"].iloc[0]
    if tcode in FORCE_INCLUDE:
        return True
    status = strategy_status(g)
    if filter_val == "all":
        return True
    if filter_val == "open":
        return status == "OPEN"
    if filter_val == "closed":
        return status == "CLOSED"

# --------------------------------------------------
# shared formatter
# --------------------------------------------------
def format_group(g):
    show = g[
        ["cont", "Buy", "Sell", "realized_pl", "net_qty",
         "ltp", "mtm", "total_pl", "position_status"]
    ].copy()
    for c in ["Buy", "Sell", "realized_pl", "ltp", "mtm", "total_pl"]:
        show[c] = show[c].map(lambda x: "" if pd.isna(x) else f"{x:,.2f}")
    show["net_qty"] = show["net_qty"].map(lambda x: "" if pd.isna(x) else f"{x:,.0f}")
    return show

# --------------------------------------------------
# build open-position strike lookup for OC annotation
# open legs: tcode + "C"/"P" + strike
# --------------------------------------------------
open_strikes = set()   # elements: (sym_lower, strike_int, right_char)
for _, row in rep[rep["position_status"] == "Open"].iterrows():
    parts = row["cont"].split("-")
    if len(parts) >= 7:
        try:
            open_strikes.add((parts[1].lower(), int(parts[5]), parts[6].upper()))
        except ValueError:
            pass

# --------------------------------------------------
# option chain section writer  (screen + file)
# --------------------------------------------------
OC_NUM_COLS = ["ltp_call", "ltp_put", "oi_call", "oi_put", "chnge_oi_call", "chnge_oi_put"]

def write_oc_section(dest):
    """Write formatted option chain section to dest (print or file.write)."""
    dest("\n" + "=" * 150)
    dest(f"OPTION CHAIN — {OC_SYM}   expiries: {', '.join(OC_EXPDT)}")
    dest("  Cols: ltp_call | oi_call | Δoi_call || STK || ltp_put | oi_put | Δoi_put | pos")
    dest("  pos: ★C = open call position   ★P = open put position")
    dest("=" * 150)

    sym_key = OC_SYM.lower()

    for expdt_val, grp in oc_df.groupby("expdt", sort=False):
        spot = grp["spot_price"].dropna().iloc[0] if grp["spot_price"].notna().any() else None
        spot_str = f"{spot:,.2f}" if spot else "N/A"
        dest(f"\n  EXPIRY: {expdt_val}   SPOT: {spot_str}")
        dest("  " + "-" * 146)
        dest(
            f"  {'ltp_call':>10} {'oi_call':>10} {'Δoi_call':>10}  "
            f"{'STK':>7}  "
            f"{'ltp_put':>10} {'oi_put':>10} {'Δoi_put':>10}  "
            f"{'pos'}"
        )
        dest("  " + "-" * 146)

        for _, r in grp.sort_values("stk").iterrows():
            stk = int(r["stk"]) if pd.notna(r["stk"]) else 0

            anc = " ◄ ATM" if r.get("remark") == "anchor" else ""

            pos_flag = ""
            if (sym_key, stk, "C") in open_strikes: pos_flag += "★C "
            if (sym_key, stk, "P") in open_strikes: pos_flag += "★P "

            def fmt(v, w=10):
                return f"{v:>{w},.0f}" if pd.notna(v) else f"{'':>{w}}"

            dest(
                f"  {fmt(r.get('ltp_call'))} {fmt(r.get('oi_call'))} {fmt(r.get('chnge_oi_call'))}"
                f"  {stk:>7,}  "
                f"{fmt(r.get('ltp_put'))} {fmt(r.get('oi_put'))} {fmt(r.get('chnge_oi_put'))}"
                f"  {pos_flag}{anc}"
            )

    dest("\n" + "=" * 150)

# --------------------------------------------------
# strategy summary
# --------------------------------------------------
def _remark(pl):
    if pl > 500:   return "Profitable"
    if pl < -500:  return "In Loss"
    return "Stagnant"

strat_sum = (
    rep.groupby("tcode", sort=False)
       .apply(lambda g: pd.Series({
           "start_date"  : g["strategy_start"].iloc[0],
           "status"      : strategy_status(g),
           "max_risk"    : -(g["Buy"].sum()),        # total premium paid (debit side)
           "max_pl"      : g["Sell"].sum(),           # total premium received (credit side)
           "current_pl"  : g["strategy_pl"].iloc[0],
           "remark"      : _remark(g["strategy_pl"].iloc[0]),
       }))
       .reset_index()
)

# filter to match PRINT_FILTER
_all_statuses = {
    tc: ("OPEN" if (rep[rep["tcode"]==tc]["position_status"] != "Closed").any() else "CLOSED")
    for tc in rep["tcode"].unique()
}
_excluded = [tc for tc in _all_statuses
             if not include_strategy(rep[rep["tcode"]==tc])]
if _excluded:
    print(f"  [filter={filter_val.upper()}] excluded strategies: {_excluded}")
strat_sum = strat_sum[strat_sum["tcode"].apply(
    lambda tc: include_strategy(rep[rep["tcode"] == tc])
)]

print(f"\n{'='*130}")
print(f"STRATEGY SUMMARY — filter: {filter_val.upper()}   ({len(strat_sum)} strategies)")
print(f"{'='*130}")
print(f"  {'Strategy':<18} {'Start':<13} {'Status':<8} "
      f"{'MaxRisk':>12} {'MaxPL':>12} {'CurrentPL':>12}  Remark")
print(f"  {'-'*18} {'-'*13} {'-'*8} {'-'*12} {'-'*12} {'-'*12}  {'-'*12}")
for _, r in strat_sum.iterrows():
    print(
        f"  {r['tcode']:<18} {r['start_date']:%d-%b-%Y}    {r['status']:<8} "
        f"{r['max_risk']:>12,.0f} {r['max_pl']:>12,.0f} {r['current_pl']:>12,.0f}  {r['remark']}"
    )
print(f"{'='*130}")
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Summary done\n")

# --------------------------------------------------
# write text report  (no screen dump — summary above is sufficient)
# --------------------------------------------------
with open(out_path, "w", encoding="utf-8") as f:
    f.write(f"Strategy Report generated : {datetime.now():%Y-%m-%d %H:%M:%S}\n")
    f.write(f"Filter                    : {filter_val.upper()}\n")
    f.write("=" * 130 + "\n\n")

    for tcode, g in rep.groupby("tcode", sort=False):
        if not include_strategy(g):
            continue

        start_date   = g["strategy_start"].iloc[0]
        total_pl     = g["strategy_pl"].iloc[0]
        status_label = strategy_status(g)
        has_mixed    = g["position_status"].nunique() > 1

        f.write(f"STRATEGY  : {tcode}    STATUS: {status_label}\n")
        f.write(f"START DATE: {start_date:%d-%b-%Y}\n")
        f.write(f"TOTAL PL  : {total_pl:,.2f}\n")

        if has_mixed:
            still_open = g.loc[g["position_status"] == "Open", "cont"].tolist()
            f.write(
                f"*** REMARK: Strategy has {len(still_open)} unclosed leg(s) — "
                f"{', '.join(still_open)}\n"
            )

        f.write("-" * 130 + "\n")
        f.write(format_group(g).to_string(index=False, justify="left"))
        f.write("\n\n")

    f.write("=" * 130 + "\n")
    f.write("End of report\n")

print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Contract-wise PL written to file")

# --------------------------------------------------
# unaccounted positions: in open_pos but not in any strategy
# --------------------------------------------------
known_conts = set(df["cont"].unique())
unaccounted = ltp_df[~ltp_df["cont"].isin(known_conts)].copy()

def print_unaccounted(dest):
    if unaccounted.empty:
        dest("  (none)")
        return
    cols = ["cont", "act", "qty", "avg", "ltp", "pl"]
    show = unaccounted[[c for c in cols if c in unaccounted.columns]].copy()
    for c in ["avg", "ltp", "pl"]:
        if c in show.columns:
            show[c] = show[c].map(lambda x: "" if pd.isna(x) else f"{x:,.2f}")
    dest(show.to_string(index=False, justify="left"))

# file
_unc_count = len(unaccounted)
print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Unaccounted positions: {_unc_count} — written to report")
with open(out_path, "a", encoding="utf-8") as f:
    f.write("\n" + "=" * 130 + "\n")
    f.write("UNACCOUNTED POSITIONS (in open_pos.csv but not linked to any strategy)\n")
    f.write("=" * 130 + "\n")
    lines = []
    print_unaccounted(lines.append)
    f.write("\n".join(lines) + "\n")

# --------------------------------------------------
# option chain section — screen
# --------------------------------------------------
OC_=False
if OC_:
# --------------------------------------------------
# fetch option chain (NIFTY, all expiries)
# --------------------------------------------------
    print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Loading Option Chain...")
    OC_SYM   = "NIFTY"
    OC_EXPDT = ['30-Mar-2026','28-Apr-2026','26-May-2026','30-Jun-2026','29-Sep-2026','29-Dec-2026']
    oc_df = st.getOCLive(OC_SYM, OC_EXPDT)
    oc_df["timestamp"] = datetime.now()
    oc_file = os.path.join(base_dir, f"{OC_SYM}_mar_apr_may_jun_sep_dec.csv")
    oc_df.to_csv(oc_file, index=False)
    print(f"OC loaded: {oc_file} ({len(oc_df)} rows)", datetime.now())

    write_oc_section(print)

    # option chain section — file (append)
    with open(out_path, "a", encoding="utf-8") as f:
        oc_lines = []
        write_oc_section(oc_lines.append)
        f.write("\n".join(oc_lines) + "\n")

print(f"[{(datetime.now()-t0).total_seconds():.1f}s] All done")
print(f"\nReport saved to:\n{out_path}")