import yfinance as yf
import pandas as pd

# 1. Download Nifty 50 & India VIX daily data
nifty = yf.download("^NSEI", start="2020-01-01", progress=False)
vix = yf.download("^INDIAVIX", start="2020-01-01", progress=False)

for d in (nifty, vix):
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)

df = nifty[['Open', 'High', 'Low', 'Close']].join(vix[['Close']].rename(columns={'Close': 'VIX'}))
df['VIX'] = df['VIX'].ffill().fillna(15.0)
df = df.dropna().reset_index().rename(columns={'index': 'Date'})
df['Date'] = pd.to_datetime(df['Date'])
df.to_csv("nifty_vix_daily.csv", index=False)

# 2. Extract holiday-adjusted weekly & monthly expiries (Thu pre-Sep 2025, Tue post-Sep 2025)
pre = df[df['Date'] <= "2025-08-31"]
post = df[df['Date'] > "2025-08-31"]

exp_dates = pd.concat([
    pre.groupby(pre['Date'].dt.to_period('W-THU'))['Date'].max(),
    post.groupby(post['Date'].dt.to_period('W-TUE'))['Date'].max()
]).reset_index(drop=True)

exp = pd.DataFrame({'Expiry_Date': exp_dates})
exp['Expiry_Type'] = 'Weekly'
exp.loc[exp.groupby(exp['Expiry_Date'].dt.to_period('M')).tail(1).index, 'Expiry_Type'] = 'Monthly'
exp.to_csv("nifty_all_expiries_2020_to_2026.csv", index=False)

print(f"Saved {len(df)} trading days and {len(exp)} expiries to CSV.")