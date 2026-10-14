"""
RELIANCE — Cash Secured Put Strategy Backtester
================================================
Fetches real Reliance price data from Yahoo Finance,
estimates put premiums via Black-Scholes, simulates
monthly CSP trades, and outputs a full Excel report.

INSTALL REQUIREMENTS:
    pip install yfinance pandas numpy scipy openpyxl

RUN:
    python reliance_csp_backtest.py

OUTPUT:
    Reliance_CSP_Backtest.xlsx  (in same folder)

CUSTOMISE:
    Edit the PARAMETERS section below to change OTM%,
    capital, stop loss, roll logic, or the stock itself.
"""

# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------

import sys
import calendar
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.stats import norm

# ─── INSTALL CHECK ────────────────────────────────────────────────────────────
try:
    import yfinance as yf
except ImportError:
    sys.exit("ERROR: Run  pip install yfinance  then retry.")

try:
    import openpyxl
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.chart import BarChart, LineChart, Reference
except ImportError:
    sys.exit("ERROR: Run  pip install openpyxl  then retry.")


# ═══════════════════════════════════════════════════════════════════════════════
# PARAMETERS  ← Edit these to customise your backtest
# ═══════════════════════════════════════════════════════════════════════════════
TICKER        = "DIXON.NS"   # NSE ticker (Yahoo Finance format)
START_DATE    = "2020-03-01"    # Backtest start
END_DATE      = "2025-03-31"    # Backtest end
LOT_SIZE      = 250             # Reliance lot size (shares per lot)
OTM_PCT       = 0.05            # Strike = spot × (1 - OTM_PCT), e.g. 0.05 = 5% OTM
STOP_LOSS_X   = 2.0             # Close trade if live put reaches X × premium collected
ROLL_TRIGGER  = 0.02            # Roll down if spot falls within 2% above strike
RISK_FREE     = 0.065           # Risk-free rate (10-yr G-Sec proxy)
IV_MULT       = 1.15            # Implied vol = historical vol × this (IV premium)
OUTPUT_FILE   = str(agent_env.OUTPUT_DIR / f"{TICKER}_CSP_Backtest.xlsx")
# ══════════════════════════════════════════════════════════════════════════════


# ─── PRICE DATA ───────────────────────────────────────────────────────────────
def fetch_prices(ticker, start, end):
    print(f"Fetching {ticker} from Yahoo Finance ({start} to {end})...")
    df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
    if df.empty:
        sys.exit(f"ERROR: No data returned for {ticker}. Check ticker or internet connection.")
    df = df[['Open', 'High', 'Low', 'Close', 'Volume']].copy()
    df.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
    df.index.name = 'Date'
    df = df.dropna(subset=['Close'])
    print(f"  {len(df)} trading days loaded | "
          f"{df.index[0].date()} to {df.index[-1].date()}")
    print(f"  Price range: ₹{df['Close'].min():.0f} — ₹{df['Close'].max():.0f}")
    return df


# ─── VOLATILITY & BLACK-SCHOLES ───────────────────────────────────────────────
def historical_vol(close_series, window=20):
    log_ret = np.log(close_series / close_series.shift(1))
    return log_ret.rolling(window).std() * np.sqrt(252)


def bs_put_price(S, K, T, r, sigma):
    """Black-Scholes European put price."""
    if T <= 0:
        return float(max(K - S, 0.0))
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    price = K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
    return float(price)


# ─── EXPIRY CALENDAR ──────────────────────────────────────────────────────────
def last_thursday(year, month):
    """NSE monthly expiry = last Thursday of the month."""
    d = date(year, month, calendar.monthrange(year, month)[1])
    while d.weekday() != 3:   # 3 = Thursday
        d -= timedelta(days=1)
    return d


# ─── BACKTEST ENGINE ──────────────────────────────────────────────────────────
def run_backtest(df):
    df = df.copy()
    df['HV20'] = historical_vol(df['Close'], 20)
    df['IV']   = (df['HV20'] * IV_MULT).clip(0.15, 0.90).fillna(0.25)

    trades = []
    start_dt = pd.Timestamp(START_DATE)
    end_dt   = pd.Timestamp(END_DATE)

    cur = date(start_dt.year, start_dt.month, 1)
    end = date(end_dt.year,   end_dt.month,   1)
    cum_pl = 0.0

    print("\nRunning monthly simulation...")

    while cur <= end:
        expiry    = last_thursday(cur.year, cur.month)
        expiry_ts = pd.Timestamp(expiry)

        # Trading days this month
        month_mask = (df.index.year == cur.year) & (df.index.month == cur.month)
        month_days = df[month_mask]

        if len(month_days) < 3:
            cur = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
            continue

        # ── Entry (first trading day of month) ────────────────────────────
        entry_ts = month_days.index[0]
        S        = float(df.loc[entry_ts, 'Close'])
        iv       = float(df.loc[entry_ts, 'IV'])
        DTE      = (expiry - entry_ts.date()).days
        T        = DTE / 365.0

        # Strike: round to nearest 50
        K         = round(S * (1 - OTM_PCT) / 50) * 50
        prem      = round(bs_put_price(S, K, T, RISK_FREE, iv), 2)
        prem_rs   = round(prem * LOT_SIZE, 0)
        stop_pt   = round(prem * STOP_LOSS_X, 2)
        cash_req  = K * LOT_SIZE   # cash you must hold in account

        # ── Simulate day-by-day ───────────────────────────────────────────
        sim_days   = df[(df.index >= entry_ts) & (df.index <= expiry_ts)]
        status     = 'expired_otm'
        exit_ts    = expiry_ts
        pl_pts     = prem
        lowest_px  = S
        current_K  = K
        current_pr = prem
        rolled     = False

        for ts, row in sim_days.iterrows():
            px     = float(row['Close'])
            cur_iv = float(row['IV'])
            if px < lowest_px:
                lowest_px = px

            rem_T    = max((expiry - ts.date()).days / 365.0, 0.001)
            live_put = bs_put_price(px, current_K, rem_T, RISK_FREE, cur_iv)

            # Stop-loss: live put premium doubled
            if live_put >= current_pr * STOP_LOSS_X:
                status  = 'stop_loss'
                exit_ts = ts
                pl_pts  = current_pr - live_put
                break

            # Roll: spot dropped within ROLL_TRIGGER% of strike
            if (not rolled) and (px <= current_K * (1 + ROLL_TRIGGER)) and rem_T > 7 / 365:
                new_K    = round(px * 0.96 / 50) * 50
                roll_db  = live_put
                new_prem = bs_put_price(px, new_K, rem_T, RISK_FREE, cur_iv)
                # Only roll if we collect at least 40% of debit back
                if new_K < current_K and new_prem > roll_db * 0.40:
                    current_K  = new_K
                    current_pr = current_pr - roll_db + new_prem
                    rolled     = True
                    status     = 'rolled'

        # ── Expiry outcome ────────────────────────────────────────────────
        if status not in ('stop_loss',):
            last_valid = df[df.index <= expiry_ts]
            last_px    = float(last_valid['Close'].iloc[-1]) if len(last_valid) > 0 else S

            if last_px < current_K:
                status = 'assigned'
                pl_pts = current_pr - (current_K - last_px)
            else:
                pl_pts = current_pr
                if status != 'rolled':
                    status = 'expired_otm'
                else:
                    status = 'rolled_expired_otm'

        pl_rs   = round(pl_pts * LOT_SIZE, 0)
        cum_pl += pl_rs

        monthly_yield_pct = round(prem_rs / cash_req * 100, 2) if cash_req > 0 else 0

        trades.append({
            'Month':                   cur.strftime('%b %Y'),
            'Entry Date':              str(entry_ts.date()),
            'Expiry Date':             str(expiry),
            'Spot at Entry':           round(S, 2),
            'Strike (K)':              int(current_K),
            'OTM Buffer':              f"{(S - K) / S * 100:.1f}%",
            'IV Used':                 f"{iv * 100:.1f}%",
            'DTE':                     DTE,
            'Premium (pts)':           prem,
            'Premium (₹)':             int(prem_rs),
            'Cash Required (₹)':       int(cash_req),
            'Monthly Yield %':         f"{monthly_yield_pct:.2f}%",
            'Stop Level (pts)':        stop_pt,
            'Lowest Price in Month':   round(lowest_px, 2),
            'Status':                  status,
            'P&L (pts)':               round(pl_pts, 2),
            'P&L (₹)':                 int(pl_rs),
            'Cumulative P&L (₹)':      int(cum_pl),
        })

        cur = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)

    tdf = pd.DataFrame(trades)
    print(f"  {len(tdf)} months simulated")
    return tdf


# ─── METRICS ─────────────────────────────────────────────────────────────────
def compute_metrics(tdf):
    pl   = tdf['P&L (₹)'].astype(float)
    prem = tdf['Premium (₹)'].astype(float)
    cash = tdf['Cash Required (₹)'].astype(float)

    wins = pl[pl > 0]
    loss = pl[pl <= 0]
    asgn = tdf[tdf['Status'] == 'assigned']
    stop = tdf[tdf['Status'] == 'stop_loss']

    avg_cash = cash.mean()
    ann_ret  = (pl.sum() / avg_cash / 5) * 100 if avg_cash > 0 else 0
    tot_ret  = (pl.sum() / avg_cash) * 100      if avg_cash > 0 else 0

    monthly_ret = pl / cash
    sharpe = (monthly_ret.mean() / monthly_ret.std() * np.sqrt(12)
              if monthly_ret.std() > 0 else 0)

    cum    = pl.cumsum()
    max_dd = float((cum - cum.cummax()).min())

    pf = abs(wins.sum() / loss.sum()) if loss.sum() != 0 else float('inf')

    return {
        'Total Months Traded':          int(len(pl)),
        'Winning Months':               int(len(wins)),
        'Losing Months':                int(len(loss)),
        'Times Assigned (stock bought)':int(len(asgn)),
        'Stop Loss Hit':                int(len(stop)),
        'Win Rate':                     f"{len(wins)/len(pl)*100:.1f}%",
        'Total Premium Collected (₹)':  f"₹{prem.sum():,.0f}",
        'Net P&L — 5 Years (₹)':        f"₹{pl.sum():,.0f}",
        'Average Winning Month (₹)':    f"₹{wins.mean():,.0f}" if len(wins) else '₹0',
        'Average Losing Month (₹)':     f"₹{loss.mean():,.0f}" if len(loss) else '₹0',
        'Best Month (₹)':               f"₹{pl.max():,.0f}",
        'Worst Month (₹)':              f"₹{pl.min():,.0f}",
        'Profit Factor':                f"{pf:.2f}x",
        'Sharpe Ratio (annualised)':    f"{sharpe:.2f}",
        'Max Drawdown (₹)':             f"₹{max_dd:,.0f}",
        'Avg Cash Required / Month':    f"₹{avg_cash:,.0f}",
        'Annualised Return on Capital': f"{ann_ret:.1f}%",
        'Total Return (5 years)':       f"{tot_ret:.1f}%",
    }


# ─── EXCEL REPORT ─────────────────────────────────────────────────────────────
def build_excel(price_df, tdf, metrics_dict, output_path):
    print(f"\nBuilding Excel report → {output_path}")
    wb = Workbook()

    # ── Colour palette ────────────────────────────────────────────────────────
    NAVY   = "1B3A6B"; BLUE  = "2E75B6"; LBLUE  = "D6E4F7"
    TEAL   = "1A5C6E"; LTEAL = "D5EEF3"
    GREEN  = "1A5C35"; LGREEN = "DCF0E4"
    RED    = "7B1818"; LRED   = "F9E0E0"
    AMBER  = "6B4A00"; LAMBER = "FFF2CC"
    GREY   = "F4F4F4"; MGREY  = "CCCCCC"; WHITE = "FFFFFF"

    STATUS_STYLE = {
        'expired_otm':          (LGREEN, GREEN),
        'rolled_expired_otm':   (LTEAL,  TEAL),
        'rolled':               (LAMBER, AMBER),
        'assigned':             (LRED,   RED),
        'stop_loss':            (LRED,   RED),
    }

    def thin_border():
        s = Side(style='thin', color=MGREY)
        return Border(left=s, right=s, top=s, bottom=s)

    def C(ws, r, c, val, bg=WHITE, fg='000000', bold=False,
          align='left', nf=None, sz=10, wrap=False):
        cell = ws.cell(row=r, column=c, value=val)
        cell.font      = Font(name='Arial', bold=bold, color=fg, size=sz)
        cell.fill      = PatternFill('solid', fgColor=bg)
        cell.alignment = Alignment(horizontal=align, vertical='center', wrap_text=wrap)
        cell.border    = thin_border()
        if nf:
            cell.number_format = nf
        return cell

    def HDR(ws, r, c, val, bg=NAVY, fg=WHITE, sz=10, wrap=False):
        return C(ws, r, c, val, bg=bg, fg=fg, bold=True, align='center', sz=sz, wrap=wrap)

    def TITLE(ws, r, c1, c2, val, bg=NAVY, fg=WHITE, sz=13):
        ws.merge_cells(start_row=r, start_column=c1, end_row=r, end_column=c2)
        cell = ws.cell(row=r, column=c1, value=val)
        cell.font      = Font(name='Arial', bold=True, color=fg, size=sz)
        cell.fill      = PatternFill('solid', fgColor=bg)
        cell.alignment = Alignment(horizontal='center', vertical='center')

    # ══════ SHEET 1: SUMMARY DASHBOARD ════════════════════════════════════════
    ws1 = wb.active
    ws1.title = "Summary Dashboard"
    ws1.sheet_view.showGridLines = False
    ws1.row_dimensions[1].height = 44
    ws1.row_dimensions[2].height = 22

    TITLE(ws1, 1, 1, 12,
          f"RELIANCE — Cash Secured Put Backtest  |  {START_DATE[:7]} to {END_DATE[:7]}  "
          f"|  {OTM_PCT*100:.0f}% OTM  |  Lot {LOT_SIZE}",
          bg=NAVY, sz=13)
    TITLE(ws1, 2, 1, 12,
          f"Black-Scholes premium estimation  |  "
          f"Stop loss {STOP_LOSS_X}× premium  |  "
          f"Auto-roll within {ROLL_TRIGGER*100:.0f}% of strike",
          bg=BLUE, sz=10)

    # Metric cards
    TITLE(ws1, 4, 1, 12, "PERFORMANCE METRICS", bg=TEAL, sz=11)
    met_list = list(metrics_dict.items())
    for i, (k, v) in enumerate(met_list):
        row = 5 + (i % 9)
        col = 1 if i < 9 else 7
        # Colour logic
        neg_keys = {'Losing', 'Drawdown', 'Worst', 'Stop Loss', 'Assigned'}
        pos_keys = {'Win', 'Premium', 'Return', 'Net P&L', 'Best', 'Profit', 'Sharpe'}
        val_bg = LBLUE; val_fg = BLUE
        if any(k2 in k for k2 in neg_keys):
            val_bg, val_fg = LRED, RED
        elif any(k2 in k for k2 in pos_keys):
            val_bg, val_fg = LGREEN, GREEN
        HDR(ws1, row, col,     k, bg=NAVY,   fg=WHITE,   sz=9)
        HDR(ws1, row, col + 1, v, bg=val_bg, fg=val_fg,  sz=10)
        ws1.column_dimensions[get_column_letter(col)].width     = 32
        ws1.column_dimensions[get_column_letter(col + 1)].width = 22

    # Monthly PL table (for charts)
    cr = 16
    TITLE(ws1, cr - 1, 1, 12, "MONTHLY P&L  (used for charts below)", bg=TEAL, sz=11)
    for ci, h in enumerate(['Month', 'P&L (₹)', 'Cumulative P&L (₹)', 'Status'], 1):
        HDR(ws1, cr, ci, h, bg=TEAL)
    cum = 0
    for ri, (_, row) in enumerate(tdf.iterrows(), cr + 1):
        pl  = float(row['P&L (₹)'])
        cum += pl
        st  = row['Status']
        stbg, stfg = STATUS_STYLE.get(st, (GREY, '000000'))
        C(ws1, ri, 1, row['Month'],         bg=GREY,   align='center')
        C(ws1, ri, 2, pl,                   bg=LGREEN if pl >= 0 else LRED,
          fg=GREEN if pl >= 0 else RED,      bold=True, nf='#,##0;(#,##0);"-"', align='right')
        C(ws1, ri, 3, cum,                  bg=LGREEN if cum >= 0 else LRED,
          fg=GREEN if cum >= 0 else RED,     nf='#,##0;(#,##0);"-"', align='right')
        C(ws1, ri, 4, st,                   bg=stbg, fg=stfg, bold=True, align='center')

    nrow = cr + len(tdf) + 1

    # Bar chart
    bar = BarChart()
    bar.type = "col"; bar.title = "Monthly P&L (₹)"
    bar.y_axis.title = "₹"; bar.width = 30; bar.height = 14
    bar.add_data(Reference(ws1, min_col=2, max_col=2, min_row=cr, max_row=nrow),
                 titles_from_data=True)
    bar.set_categories(Reference(ws1, min_col=1, min_row=cr + 1, max_row=nrow))
    bar.series[0].graphicalProperties.solidFill = "2E75B6"
    ws1.add_chart(bar, f"A{nrow + 2}")

    # Cumulative line chart
    line = LineChart()
    line.title = "Cumulative P&L (₹)"; line.y_axis.title = "₹"
    line.width = 30; line.height = 14
    line.add_data(Reference(ws1, min_col=3, max_col=3, min_row=cr, max_row=nrow),
                  titles_from_data=True)
    line.set_categories(Reference(ws1, min_col=1, min_row=cr + 1, max_row=nrow))
    line.series[0].graphicalProperties.line.solidFill = "1A5C35"
    line.series[0].graphicalProperties.line.width = 25000
    ws1.add_chart(line, f"J{nrow + 2}")

    # ══════ SHEET 2: TRADE LOG ════════════════════════════════════════════════
    ws2 = wb.create_sheet("Trade Log")
    ws2.sheet_view.showGridLines = False
    cols = list(tdf.columns)
    TITLE(ws2, 1, 1, len(cols), "COMPLETE TRADE LOG — Every Month", bg=NAVY, sz=13)
    ws2.row_dimensions[1].height = 30
    ws2.row_dimensions[2].height = 36

    for ci, h in enumerate(cols, 1):
        HDR(ws2, 2, ci, h, bg=TEAL, wrap=True)

    NUM_FMT = {
        'Spot at Entry':         '#,##0.00',
        'Strike (K)':            '#,##0',
        'Premium (pts)':         '#,##0.00',
        'Premium (₹)':           '#,##0',
        'Cash Required (₹)':     '#,##0',
        'Stop Level (pts)':      '#,##0.00',
        'Lowest Price in Month': '#,##0.00',
        'P&L (pts)':             '#,##0.00',
        'P&L (₹)':               '#,##0;(#,##0);"-"',
        'Cumulative P&L (₹)':    '#,##0;(#,##0);"-"',
    }

    for ri, (_, row) in enumerate(tdf.iterrows(), 3):
        row_bg = GREY if ri % 2 == 0 else WHITE
        st = row['Status']
        for ci, col in enumerate(cols, 1):
            val  = row[col]
            bg   = row_bg
            fg   = '000000'
            bold = False
            aln  = 'center'
            nf   = NUM_FMT.get(col)

            if col == 'Status':
                bg, fg = STATUS_STYLE.get(st, (row_bg, '000000'))
                bold = True
            elif col in ('P&L (₹)', 'Cumulative P&L (₹)'):
                v    = float(val)
                bg   = LGREEN if v >= 0 else LRED
                fg   = GREEN  if v >= 0 else RED
                bold = True
                aln  = 'right'
            elif col in ('Spot at Entry', 'Strike (K)', 'Premium (pts)',
                         'Premium (₹)', 'Cash Required (₹)', 'Stop Level (pts)',
                         'Lowest Price in Month', 'P&L (pts)'):
                aln = 'right'

            C(ws2, ri, ci, val, bg=bg, fg=fg, bold=bold, align=aln, nf=nf)

    col_widths = [12, 13, 13, 10, 9, 9, 7, 5, 13, 12, 16, 14,
                  14, 16, 22, 10, 14, 18]
    for ci, w in enumerate(col_widths[:len(cols)], 1):
        ws2.column_dimensions[get_column_letter(ci)].width = w
    ws2.freeze_panes = 'A3'

    # ══════ SHEET 3: YEAR-BY-YEAR ═════════════════════════════════════════════
    ws3 = wb.create_sheet("Year Analysis")
    ws3.sheet_view.showGridLines = False
    TITLE(ws3, 1, 1, 9, "YEAR-BY-YEAR PERFORMANCE", bg=NAVY, sz=13)

    yh = ['Year', 'Trades', 'Wins', 'Win Rate', 'Total Premium (₹)',
          'Net P&L (₹)', 'Avg Monthly (₹)', 'Best Month (₹)', 'Worst Month (₹)']
    for ci, h in enumerate(yh, 1):
        HDR(ws3, 2, ci, h, bg=TEAL)

    years = sorted(set(tdf['Month'].str[-4:]))
    for ri, yr in enumerate(years, 3):
        ydf  = tdf[tdf['Month'].str.endswith(yr)]
        pl   = ydf['P&L (₹)'].astype(float)
        wins = pl[pl > 0]
        wr   = f"{len(wins)/len(pl)*100:.0f}%" if len(pl) > 0 else '0%'
        row_bg = LGREEN if pl.sum() >= 0 else LRED
        row_fg = GREEN  if pl.sum() >= 0 else RED

        C(ws3, ri, 1, yr,                          bg=GREY,    bold=True, align='center')
        C(ws3, ri, 2, len(ydf),                    bg=GREY,    align='center')
        C(ws3, ri, 3, len(wins),                   bg=GREY,    align='center')
        C(ws3, ri, 4, wr,                          bg=LAMBER,  fg=AMBER, bold=True, align='center')
        C(ws3, ri, 5, int(ydf['Premium (₹)'].astype(float).sum()),
                                                   bg=LBLUE,   fg=BLUE,  nf='#,##0', align='right')
        C(ws3, ri, 6, int(pl.sum()),               bg=row_bg,  fg=row_fg,bold=True, nf='#,##0;(#,##0)', align='right')
        C(ws3, ri, 7, int(pl.mean()) if len(pl) else 0,
                                                   bg=GREY,    nf='#,##0;(#,##0)', align='right')
        C(ws3, ri, 8, int(pl.max()) if len(pl) else 0,
                                                   bg=LGREEN,  fg=GREEN, nf='#,##0', align='right')
        C(ws3, ri, 9, int(pl.min()) if len(pl) else 0,
                                                   bg=LRED,    fg=RED,   nf='#,##0;(#,##0)', align='right')

    for ci, w in enumerate([8, 8, 6, 10, 20, 16, 18, 18, 18], 1):
        ws3.column_dimensions[get_column_letter(ci)].width = w

    # Year bar chart
    yr_bar = BarChart()
    yr_bar.type = "col"; yr_bar.title = "Annual Net P&L (₹)"
    yr_bar.y_axis.title = "₹"; yr_bar.width = 22; yr_bar.height = 14
    yr_bar.add_data(Reference(ws3, min_col=6, max_col=6, min_row=2, max_row=2 + len(years)),
                    titles_from_data=True)
    yr_bar.set_categories(Reference(ws3, min_col=1, min_row=3, max_row=2 + len(years)))
    yr_bar.series[0].graphicalProperties.solidFill = "2E75B6"
    ws3.add_chart(yr_bar, f"A{len(years) + 5}")

    # ══════ SHEET 4: PRICE DATA ═══════════════════════════════════════════════
    ws4 = wb.create_sheet("Price Data")
    ws4.sheet_view.showGridLines = False
    TITLE(ws4, 1, 1, 7, f"RELIANCE — Daily Price Data ({START_DATE} to {END_DATE})", bg=NAVY, sz=13)

    price_df_out = price_df.copy().reset_index()
    price_df_out['HV20'] = historical_vol(price_df_out['Close'], 20)

    for ci, h in enumerate(['Date', 'Open', 'High', 'Low', 'Close', 'Volume', 'HV20 (ann)'], 1):
        HDR(ws4, 2, ci, h, bg=TEAL)

    for ri, (_, row) in enumerate(price_df_out.iterrows(), 3):
        bg = GREY if ri % 2 == 0 else WHITE
        C(ws4, ri, 1, str(row['Date'])[:10],  bg=bg, align='center')
        for ci, col in enumerate(['Open', 'High', 'Low', 'Close'], 2):
            C(ws4, ri, ci, round(float(row[col]), 2), bg=bg, nf='#,##0.00', align='right')
        C(ws4, ri, 6, int(row['Volume']),      bg=bg, nf='#,##0', align='right')
        hv = row.get('HV20', float('nan'))
        hv_str = f"{float(hv)*100:.1f}%" if not pd.isna(hv) else '-'
        C(ws4, ri, 7, hv_str,                  bg=bg, align='center')

    for ci, w in enumerate([14, 12, 12, 12, 12, 14, 12], 1):
        ws4.column_dimensions[get_column_letter(ci)].width = w
    ws4.freeze_panes = 'A3'

    # ══════ SHEET 5: PARAMETERS ═══════════════════════════════════════════════
    ws5 = wb.create_sheet("Parameters & Notes")
    ws5.sheet_view.showGridLines = False
    TITLE(ws5, 1, 1, 4, "BACKTEST PARAMETERS, ASSUMPTIONS & DISCLAIMERS", bg=NAVY, sz=13)

    param_rows = [
        ("── STRATEGY ──",         None),
        ("Stock",                  f"{TICKER} (Reliance Industries)"),
        ("Backtest Period",        f"{START_DATE}  to  {END_DATE}"),
        ("Strategy",               "Cash Secured Put — one trade per month"),
        ("Expiry",                 "Last Thursday of each month (NSE standard)"),
        ("── PARAMETERS ──",       None),
        ("OTM %",                  f"{OTM_PCT*100:.0f}% below spot at entry"),
        ("Lot Size",               f"{LOT_SIZE} shares per lot"),
        ("Stop Loss",              f"Close if live put reaches {STOP_LOSS_X}× premium collected"),
        ("Roll Trigger",           f"Roll down if spot within {ROLL_TRIGGER*100:.0f}% of strike"),
        ("Roll Action",            "New strike = spot × 0.96, rounded to nearest 50"),
        ("Risk-Free Rate",         f"{RISK_FREE*100:.1f}%  (10-yr G-Sec proxy)"),
        ("IV Assumption",          f"20-day historical vol × {IV_MULT} (IV premium over HV)"),
        ("IV Clip Range",          "Min 15%, Max 90%"),
        ("── WHAT EACH STATUS MEANS ──", None),
        ("expired_otm",            "Put expired worthless — full premium kept ✅"),
        ("rolled_expired_otm",     "Trade was rolled, then expired OTM — premium kept ✅"),
        ("rolled",                 "Trade was rolled down mid-month 🔄"),
        ("assigned",               "Put was exercised — stock bought at strike price ⚠️"),
        ("stop_loss",              "Live put hit 2× premium — trade closed early ❌"),
        ("── IMPORTANT DISCLAIMERS ──", None),
        ("Option Premiums",        "ESTIMATED via Black-Scholes. NOT actual market quotes."),
        ("Slippage",               "NOT modelled. Add ₹500–₹1,500 per trade for realism."),
        ("Transaction Costs",      "NOT included. Estimate ₹300–₹500 per round trip."),
        ("Tax",                    "NOT included. Options income taxed as business income in India."),
        ("Assignment Handling",    "On assignment: stock bought at strike. Covered call logic NOT included."),
        ("Past Performance",       "This is a simulation. Past results DO NOT guarantee future returns."),
        ("Use of Results",         "This is an educational tool. NOT financial advice."),
    ]

    for ri, (k, v) in enumerate(param_rows, 3):
        if v is None:
            TITLE(ws5, ri, 1, 4, k, bg=BLUE, fg=WHITE, sz=10)
        else:
            C(ws5, ri, 1, k,  bg=GREY, bold=True, align='left')
            ws5.merge_cells(start_row=ri, start_column=2, end_row=ri, end_column=4)
            C(ws5, ri, 2, v,  bg=WHITE, align='left', wrap=True)

    ws5.column_dimensions['A'].width = 28
    ws5.column_dimensions['B'].width = 70

    wb.save(output_path)
    print(f"  Saved successfully.")


# ─── PRINT SUMMARY ────────────────────────────────────────────────────────────
def print_summary(metrics_dict, tdf):
    pl = tdf['P&L (₹)'].astype(float)
    print("\n" + "═"*60)
    print("  RELIANCE CSP BACKTEST RESULTS")
    print("═"*60)
    for k, v in metrics_dict.items():
        print(f"  {k:<40} {v}")
    print("═"*60)

    print("\n  STATUS BREAKDOWN:")
    for status, grp in tdf.groupby('Status'):
        pl_sub = grp['P&L (₹)'].astype(float)
        print(f"  {status:<25} {len(grp):>3} months  |  "
              f"Avg P&L ₹{pl_sub.mean():>8,.0f}")

    print("\n  YEAR-BY-YEAR:")
    print(f"  {'Year':<8} {'Trades':>7} {'Win%':>7} {'Net P&L':>14}")
    for yr in sorted(set(tdf['Month'].str[-4:])):
        ydf  = tdf[tdf['Month'].str.endswith(yr)]
        pl_y = ydf['P&L (₹)'].astype(float)
        wins = (pl_y > 0).sum()
        wr   = wins / len(pl_y) * 100
        print(f"  {yr:<8} {len(ydf):>7} {wr:>6.0f}%  ₹{pl_y.sum():>12,.0f}")
    print("═"*60)


# ─── MAIN ─────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    price_df   = fetch_prices(TICKER, START_DATE, END_DATE)
    trades_df  = run_backtest(price_df)
    met        = compute_metrics(trades_df)
    print_summary(met, trades_df)
    build_excel(price_df, trades_df, met, OUTPUT_FILE)
    print(f"\n✅  Done!  Open  {OUTPUT_FILE}  to see the full report.")
