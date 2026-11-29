# `bk_ss.py` — Monthly Short Strangle Backtester (`stockdata.tblfo`)

## Overview
Backtests writing an **OTM Short Strangle** (selling both an OTM Call and an OTM Put at $\pm X\%$ away from spot) at the start of each NSE monthly expiry cycle and holding until expiry settlement.

* Uses **actual historical EOD option prices (`cls` / `stlcls`), listed strikes (`stk`), and lot sizes (`lot`)** directly from `stockdata.tblfo`.
* Generates a cycle-by-cycle portfolio summary (win rate, average premium collected, settlement breach loss, net Rupee P&L, cumulative returns) as well as a complete stock-level trade log.

---

## Prerequisites & Database Dependencies
* **Database:** `stockdata` (credentials loaded from `C:\Users\Hp\Dropbox\AppDev\rcstock\trade\.env` or `web\.env`).
* **Table:** `tblfo`.

---

## Top-Level Configurable Constants
Edit these variables directly at the top of `bk_ss.py` or override them via CLI flags:

| Constant | Default Value | Description |
| :--- | :--- | :--- |
| `DEFAULT_OTM_PCT` | `10.0` | Target OTM strike distance percentage ($\pm 10\%$). |
| `DEFAULT_EXPIRY_LIST` | `[]` | Specific expiry dates e.g. `["2026-11-23"]`, or `[]` to scan the date range. |
| `DEFAULT_START_DATE` | `"2026-01-01"` | Start date when `DEFAULT_EXPIRY_LIST` is empty. |
| `DEFAULT_END_DATE` | `"2026-11-23"` | End date when `DEFAULT_EXPIRY_LIST` is empty. |
| `DEFAULT_UNIVERSE` | `"nifty50"` | Target universe (`"nifty50"` or `"fo"`). |
| `DEFAULT_MIN_OI` | `50.0` | Minimum Open Interest required on the entry option strike. |
| `DEFAULT_SLIPPAGE_PCT` | `0.10` | Round-trip brokerage, STT, and slippage as % of spot. |

---

## CLI Parameters
| Flag | Default | Description |
| :--- | :--- | :--- |
| `--pct` | `10.0` | Target OTM strike distance % for both Call and Put legs. |
| `--exp` | `[]` | One or more specific expiry dates (`YYYY-MM-DD`). Overrides `--start` and `--end`. |
| `--universe` | `nifty50` | Target stock universe: `nifty50` or `fo` (entire F&O universe). |
| `--start` | `2026-01-01` | Backtest start date (`YYYY-MM-DD`). |
| `--end` | `2026-11-23` | Backtest end date (`YYYY-MM-DD`). |
| `--min-oi` | `50.0` | Minimum Open Interest filter on entry strike. |
| `--slippage-pct` | `0.10` | Transaction cost & slippage % of spot. |

---

## Usage Examples
```powershell
# Run Nifty 50 at +/- 10% OTM across Jan–Nov 2026
python bk_ss.py

# Run entire F&O universe at +/- 12% OTM
python bk_ss.py --universe fo --pct 12

# Run for specific expiry dates only
python bk_ss.py --exp 2026-10-27 2026-11-23 --pct 10 --universe nifty50
```

---

## Output Files
* `output\strangle_cycles_tblfo_<universe>_<pct>pct_<span_tag>.csv` — Cycle-by-cycle summary table.
* `output\strangle_trades_tblfo_<universe>_<pct>pct_<span_tag>.csv` — Detailed per-stock trade log.