import os
import time
from datetime import datetime
import srv_trade as st
import agent_config as ac
import pandas as pd


st.setBreezeKey("54660466")
day_op_path = ac.temp_dir + "day_op.csv"

# Refresh only if file missing or last fetch >= 5 minutes ago
need_refresh = not os.path.exists(day_op_path)
if not need_refresh:
    age_sec = time.time() - os.path.getmtime(day_op_path)
    need_refresh = age_sec >= 1 * 60

if need_refresh:
    print("live data fetched")
    df = st.getop()
    df.to_csv(day_op_path, index=False)
else:
    print("reading from cache")
    df = pd.read_csv(day_op_path)

# Show last live fetch timestamp (based on local cache mtime)
if os.path.exists(day_op_path):
    last_fetch_ts = os.path.getmtime(day_op_path)
    last_fetch_dt = datetime.fromtimestamp(last_fetch_ts)
    print(f"last live fetch: {last_fetch_dt:%d-%b-%Y %I:%M:%S %p}")

# Default short schema
keep = [
    "segment",
    "stock_code",
    "expiry_date",
    "strike_price",
    "right",
    "action",
    "quantity",
    "average_price",
    "ltp",
    "pnl"
]
rename = {
    "segment": "seg",
    "stock_code": "symbol",
    "expiry_date": "exp",
    "strike_price": "strike",
    "right": "side",
    "action": "action",
    "quantity": "qty",
    "average_price": "avg",
    "ltp": "ltp",
    "pnl": "pnl"
    }

available = [c for c in keep if c in df.columns]
df1 = df.loc[:, available].rename(columns=rename)

# Normalize exp to 2-digit year to match trade strings (e.g., 10-Feb-26)
if "exp" in df1.columns:
    df1["exp"] = pd.to_datetime(df1["exp"], errors="coerce").dt.strftime("%d-%b-%y")

# Build contract identifier field
cont_cols = ["symbol", "exp", "strike", "side", "action", "qty"]
missing_cont = [c for c in cont_cols if c not in df1.columns]
if missing_cont:
    print(f"cont skipped; missing columns: {missing_cont}")
else:
    df1["cont"] = (
        df1[cont_cols]
        .astype(str)
        .apply(lambda s: s.str.strip())
        .agg("|".join, axis=1)
    )
    df1["cont"] = df1["cont"].str.strip()

# Blank trade strategy structure (fill contracts per strategy)
tdef = {
    # "Straddle": [
    #     {"sym": "NIFTY", "exp": "10-Feb-2026", "strike": 25200, "side": "Call", "action": "Sell", "qty": 1300},
    #     {"sym": "NIFTY", "exp": "10-Feb-2026", "strike": 25200, "side": "Put",  "action": "Sell", "qty": 1300},
    # ],
    "NiftyLongStraddle": [
        {"trade": "NIFTY|10-Feb-26|25800|Call|Buy|650"},
        {"trade": "NIFTY|10-Feb-26|25800|Put|Buy|650"},
    ],
    "NiftyIncome10NextWeek": [
        {"trade": "NIFTY|17-Feb-26|26600|Call|Sell|650"},
        {"trade": "NIFTY|17-Feb-26|24500|Put|Sell|650"},
    ],
    "NiftyIncome20NextWeek": [
        {"trade": "NIFTY|17-Feb-26|26500|Call|Sell|1950"},
        {"trade": "NIFTY|17-Feb-26|25200|Put|Sell|1950"},
    ],
}

df2=df1.copy()


# Compute P/L per row if not provided
if "pnl" not in df1.columns or df1["pnl"].isna().all():
    for col in ["avg", "ltp", "qty"]:
        if col in df1.columns:
            df1[col] = pd.to_numeric(df1[col], errors="coerce")

    def _row_pnl(r):
        if pd.isna(r.get("avg")) or pd.isna(r.get("ltp")) or pd.isna(r.get("qty")):
            return float("nan")
        if str(r.get("action")).strip().lower() == "sell":
            return (r["avg"] - r["ltp"]) * r["qty"]
        return (r["ltp"] - r["avg"]) * r["qty"]

    df1["pnl"] = df1.apply(_row_pnl, axis=1)

# Review all strategies in tdef
df_remaining = df1.copy()
for key, ltrade in tdef.items():
    print(f"\nStrategy: {key}")
    #print(ltrade)

    trade_pl = {}
    for t in ltrade:
        trade = t["trade"]
        mask = df_remaining["cont"] == trade
        trade_pl[trade] = df_remaining.loc[mask, "pnl"].sum()
        # Remove processed rows
        df_remaining = df_remaining.loc[~mask]

    overall_pl = sum(trade_pl.values())
    print(f"Overall P/L: {overall_pl:.2f}")
    print("Trade P/L:")
    for trade, pl in trade_pl.items():
        print(f"{trade} -> {pl:.2f}")
    

df1 = df_remaining
if len(df1) >0 :
    print(df1)
else:
    print("all positions analyzed")
