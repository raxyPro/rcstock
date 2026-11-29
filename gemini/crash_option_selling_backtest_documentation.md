# `crash_call_sell_tblfo.py` — Post-Crash OTM Option Selling Backtester

## Overview
Scans the entire NSE F&O universe in `stockdata.tblfo` for any stock that drops **more than $7\%$ in a single trading day**, then simulates selling an OTM Call (`CE`) or OTM Put (`PE`) **$10\%$ away from the crash-day closing price** and holding until monthly expiry.

* Measures how often the crashed stock rebounds $\ge 17\%$ (both intra-expiry high and at expiry close).
* Computes exact Rupee premiums collected, strike breach count, and net P&L per lot using actual EOD option chain prices from `tblfo`.

---

## Prerequisites & Database Dependencies
* **Database:** `stockdata` (credentials loaded from `C:\Users\Hp\Dropbox\AppDev\rcstock\trade\.env` or `web\.env`).
* **Table:** `tblfo`.

---

## Top-Level Configurable Constants
| Constant | Default Value | Description |
| :--- | :--- | :--- |
| `DEFAULT_DROP_PCT` | `7.0` | Minimum single-day percentage drop to trigger entry. |
| `DEFAULT_OTM_PCT` | `10.0` | OTM strike distance percentage away from crash-day close. |
| `DEFAULT_SIDE` | `"CE"` | Option type to sell: `"CE"` (Call) or `"PE"` (Put). |
| `DEFAULT_START_DATE` | `"2026-01-01"` | Backtest start date (`YYYY-MM-DD`). |
| `DEFAULT_END_DATE` | `"2026-11-23"` | Backtest end date (`YYYY-MM-DD`). |
| `DEFAULT_MIN_DTE` | `3` | Minimum Days-to-Expiry required to sell the current monthly contract. |
| `DEFAULT_MIN_OI` | `0.0` | Minimum Open Interest filter on the entry option strike. |
| `DEFAULT_SLIPPAGE_PCT` | `0.05` | Transaction cost & slippage % of spot. |

---

## CLI Parameters
| Flag | Default | Description |
| :--- | :--- | :--- |
| `--drop` | `7.0` | Single-day percentage drop threshold to trigger entry. |
| `--pct` | `10.0` | OTM strike distance % away from crash-day close. |
| `--side` | `CE` | Option type to sell: `CE` (Call) or `PE` (Put). |
| `--start` | `2026-01-01` | Backtest start date (`YYYY-MM-DD`). |
| `--end` | `2026-11-23` | Backtest end date (`YYYY-MM-DD`). |
| `--min-dte` | `3` | Minimum Days-to-Expiry required to enter current expiry. |
| `--min-oi` | `0.0` | Minimum Open Interest filter on entry strike. |
| `--slippage-pct` | `0.05` | Brokerage/STT/slippage % of spot. |

---

## Usage Examples
```powershell
# Sell +10% OTM Call after any >7% single-day drop (Jan–Nov 2026)
python crash_call_sell_tblfo.py

# Test selling -10% OTM Put instead of Call after a >7% drop
python crash_call_sell_tblfo.py --side PE

# Test a stricter >8% drop trigger with +12% OTM Call
python crash_call_sell_tblfo.py --drop 8.0 --pct 12.0 --side CE
```

---

## Output Files
* `output\crash_<drop>pct_sell_<side>_<pct>pct_<start>_to_<end>.csv` — Complete log of every crash trigger, option strike, rebound percentage, and net P&L.