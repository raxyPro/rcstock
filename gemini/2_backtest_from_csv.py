import pandas as pd
import numpy as np

# Strategy Parameters (10 Lots = 650 Qty)
QTY, DTE, EM_MULT, WING_PCT, SL_MULT, MAX_VIX, CHARGES = 650, 2, 1.50, 0.020, 1.00, 22.0, 650.0

df = pd.read_csv("nifty_vix_daily.csv", parse_dates=['Date'])
exp = pd.read_csv("nifty_all_expiries_2020_to_2026.csv", parse_dates=['Expiry_Date'])
date_idx = {d: i for i, d in enumerate(df['Date'])}

rows = []
for _, r in exp.iterrows():
    e_i = date_idx.get(r['Expiry_Date'])
    if e_i is None or e_i < DTE:
        continue

    entry, nxt, exp_bar = df.iloc[e_i - DTE], df.iloc[e_i - DTE + 1], df.iloc[e_i]
    win = df.iloc[e_i - DTE + 1 : e_i + 1]
    spot, vix = entry['Close'], entry['VIX']

    if vix > MAX_VIX:
        continue

    dist = EM_MULT * (vix / 100.0) * np.sqrt(DTE / 252.0)
    sc, sp = spot * (1 + dist * 1.08), spot * (1 - dist * 0.92)
    wing = spot * WING_PCT
    credit = 36.75 * (spot / 25131.0) * (vix / 16.18)
    sl = credit * SL_MULT

    gap_loss = min(wing, max(0.0, nxt['Open'] - sc) + max(0.0, sp - nxt['Open']))
    exp_loss = min(wing, max(0.0, exp_bar['Close'] - sc) + max(0.0, sp - exp_bar['Close']))
    breach = (win['High'].max() > sc * 1.002) or (win['Low'].min() < sp * 0.998)

    if gap_loss > (credit + sl):
        pnl_pts = credit - gap_loss
    elif exp_loss > 0 or breach:
        pnl_pts = -sl
    else:
        pnl_pts = credit

    rows.append({'Expiry_Date': r['Expiry_Date'], 'Type': r['Expiry_Type'], 'PnL': round(pnl_pts * QTY - CHARGES, 2)})

bt = pd.DataFrame(rows)
bt['Cum_PnL'] = bt['PnL'].cumsum()
bt['DD'] = bt['Cum_PnL'] - bt['Cum_PnL'].cummax()

for label, sub in [("ALL", bt), ("WEEKLY", bt[bt['Type'] == 'Weekly']), ("MONTHLY", bt[bt['Type'] == 'Monthly'])]:
    w, l = sub[sub['PnL'] > 0]['PnL'], sub[sub['PnL'] <= 0]['PnL']
    wr = len(w) / len(sub) * 100
    rr = w.mean() / abs(l.mean())
    print(f"{label:7s} | Trades: {len(sub):3d} | Win: {wr:5.1f}% | AvgW: +₹{w.mean():,.0f} | AvgL: -₹{abs(l.mean()):,.0f} | R:R 1:{rr:.2f} | Net: +₹{sub['PnL'].sum():,.0f}")

print(f"Max Drawdown: -₹{abs(bt['DD'].min()):,.0f}")
bt.to_csv("backtest_results.csv", index=False)