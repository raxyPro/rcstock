import pandas as pd
import numpy as np
from math import log, sqrt, exp, erf

# Strategy Parameters (10 Lots = 650 Qty | ATM Calendar Spread)
QTY, DTE, MAX_VIX, SL_MULT, CHARGES = 650, 2, 22.0, 0.50, 650.0

def bs_call(S, K, T, sigma, r=0.065):
    if T <= 0:
        return max(0.0, S - K)
    d1 = (log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * sqrt(T))
    d2 = d1 - sigma * sqrt(T)
    nd1 = 0.5 * (1.0 + erf(d1 / sqrt(2.0)))
    nd2 = 0.5 * (1.0 + erf(d2 / sqrt(2.0)))
    return S * nd1 - K * exp(-r * T) * nd2

df = pd.read_csv("nifty_vix_daily.csv", parse_dates=['Date'])
exp_df = pd.read_csv("nifty_all_expiries_2020_to_2026.csv", parse_dates=['Expiry_Date'])
date_idx = {d: i for i, d in enumerate(df['Date'])}

rows = []
for k in range(len(exp_df) - 1):
    cur_exp, nxt_exp = exp_df.iloc[k]['Expiry_Date'], exp_df.iloc[k + 1]['Expiry_Date']
    e_i, n_i = date_idx.get(cur_exp), date_idx.get(nxt_exp)
    if e_i is None or n_i is None or e_i < DTE:
        continue

    entry = df.iloc[e_i - DTE]
    exp_bar = df.iloc[e_i]
    spot, vix = entry['Close'], entry['VIX']
    if vix > MAX_VIX:
        continue

    strike = round(spot / 50.0) * 50.0
    sigma = vix / 100.0
    t_short_in = DTE / 252.0
    t_long_in = (n_i - (e_i - DTE)) / 252.0
    t_long_out = (n_i - e_i) / 252.0

    # Entry Net Debit = Buy Next-Week ATM - Sell This-Week ATM
    entry_debit = bs_call(spot, strike, t_long_in, sigma) - bs_call(spot, strike, t_short_in, sigma)

    # Exit Value at This-Week Expiry = Remaining Next-Week Value - Short Intrinsic
    sigma_out = (exp_bar['VIX'] / 100.0)
    exit_spread = bs_call(exp_bar['Close'], strike, t_long_out, sigma_out) - max(0.0, exp_bar['Close'] - strike)

    raw_pnl_pts = exit_spread - entry_debit
    pnl_pts = max(-entry_debit * SL_MULT, raw_pnl_pts)

    rows.append({
        'Expiry_Date': cur_exp,
        'Type': exp_df.iloc[k]['Expiry_Type'],
        'Strike': strike,
        'Debit_Pts': round(entry_debit, 2),
        'PnL': round(pnl_pts * QTY - CHARGES, 2)
    })

bt = pd.DataFrame(rows)
bt['Cum_PnL'] = bt['PnL'].cumsum()
bt['DD'] = bt['Cum_PnL'] - bt['Cum_PnL'].cummax()

for label, sub in [("ALL", bt), ("WEEKLY", bt[bt['Type'] == 'Weekly']), ("MONTHLY", bt[bt['Type'] == 'Monthly'])]:
    w, l = sub[sub['PnL'] > 0]['PnL'], sub[sub['PnL'] <= 0]['PnL']
    wr = len(w) / len(sub) * 100
    rr = w.mean() / abs(l.mean())
    print(f"{label:7s} | Trades: {len(sub):3d} | Win: {wr:5.1f}% | AvgW: +₹{w.mean():,.0f} | AvgL: -₹{abs(l.mean()):,.0f} | R:R 1:{rr:.2f} | Net: +₹{sub['PnL'].sum():,.0f}")

print(f"Max Drawdown: -₹{abs(bt['DD'].min()):,.0f}")
bt.to_csv("calendar_spread_results.csv", index=False)