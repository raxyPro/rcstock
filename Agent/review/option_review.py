# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import agent_op_fetch as opf
import pandas as pd


def run_review(force_refresh=True, refresh_sec=300):
    df1 = opf.ICOpFetch(
        force_refresh=force_refresh,
        refresh_sec=refresh_sec,
    )

    tdef = {
        "Nifty17Feb_Income": [
            {"trade": "NIFTY|17-Feb-26|26600|Call|Sell|650"},
            {"trade": "NIFTY|17-Feb-26|24500|Put|Sell|650"},
        ],
        "Nifty17Feb_Income_Cover": [
            {"trade": "NIFTY|17-Feb-26|25900|Call|Buy|650"},
            {"trade": "NIFTY|17-Feb-26|25900|Put|Buy|650"},
        ],
        "NiftyLastDay_Income": [
            {"trade": "NIFTY|10-Feb-26|25900|Put|Sell|1235"},
            {"trade": "NIFTY|10-Feb-26|26000|Call|Sell|1300"},
        ],
        "NiftyLastDay_Income_Cover": [
            {"trade": "NIFTY|17-Feb-26|25950|Call|Buy|1300"},
            {"trade": "NIFTY|17-Feb-26|26000|Put|Buy|1235"},
        ],
    }

    df2 = df1.copy()

    df_remaining = df1.copy()
    for key, ltrade in tdef.items():
        trade_pl = {}
        for t in ltrade:
            trade = t["trade"]
            mask = df_remaining["cont"] == trade
            trade_pl[trade] = df_remaining.loc[mask, "pnl"].sum()
            df_remaining = df_remaining.loc[~mask]

        overall_pl = sum(trade_pl.values())
        print(f"\nStrategy: {key}", f"Overall P/L: {overall_pl:.2f}")
        for trade, pl in trade_pl.items():
            print(f"{trade} -> {pl:.2f}")

    df1 = df_remaining
    if len(df1) > 0:
        print(df1)
    else:
        print("\nAll positions analyzed")

    total_pl_all = pd.to_numeric(df2["pnl"], errors="coerce").sum() if "pnl" in df2.columns else 0.0
    total_pl_remaining = pd.to_numeric(df1["pnl"], errors="coerce").sum() if "pnl" in df1.columns else 0.0
    print(f"Total P/L (All): {total_pl_all:.2f}")
    print(f"Total P/L (Remaining): {total_pl_remaining:.2f}")

    return {
        "total_pl_all": float(total_pl_all),
        "total_pl_remaining": float(total_pl_remaining),
    }


if __name__ == "__main__":
    run_review()
