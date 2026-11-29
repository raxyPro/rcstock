# `expiry_movers.py` — Expiry-to-Expiry Top Gainers & Losers

## Overview
Queries your `rcstock` MySQL database (`security` and `price_daily` tables) to rank stocks by their percentage price movement between two consecutive NSE monthly expiry dates.

* Automatically filters for active NSE F&O underlying equity scrips.
* Identifies the **Nifty 50** subset and prints the **Top 5 Gainers** and **Top 5 Losers** for both **Nifty 50** and **All NSE F&O** in the terminal.
* Exports the full ranked performance tables to two separate CSV files inside `C:\Users\Hp\Dropbox\AppDev\rcstock\gemini\output`.

---

## Prerequisites & Database Dependencies
* **Database:** `rcstock` (credentials loaded from `C:\Users\Hp\Dropbox\AppDev\rcstock\market\.env`).
* **Tables:** `security`, `price_daily`.
* **Optional Config:** `C:\Users\Hp\Dropbox\AppDev\rcstock\gemini\symbols_config.json` (uses `nse50` list if available, otherwise falls back to the built-in Nifty 50 list).

---

## Top-Level Configurable Constants
| Constant | Default Value | Description |
| :--- | :--- | :--- |
| `DEFAULT_START_DATE` | `"2026-10-27"` | Previous monthly expiry date (`YYYY-MM-DD`). |
| `DEFAULT_END_DATE` | `"2026-11-23"` | Current monthly expiry date (`YYYY-MM-DD`). |
| `OUT_DIR` | `...\gemini\output` | Directory where CSV reports are saved. |

---

## CLI Parameters
| Flag | Default | Description |
| :--- | :--- | :--- |
| `--start` | `2026-10-27` | Previous monthly expiry date (`YYYY-MM-DD`). Snaps to nearest prior trading day in DB if needed. |
| `--end` | `2026-11-23` | Current monthly expiry date (`YYYY-MM-DD`). Snaps to nearest prior trading day in DB if needed. |
| `--top` | `5` | Number of top gainers and losers to display on the console. |

---

## Usage Examples
```powershell
# Run with default dates (Oct 27, 2026 -> Nov 23, 2026) and display Top 5
python expiry_movers.py

# Run for a custom expiry cycle and display Top 10
python expiry_movers.py --start 2026-09-29 --end 2026-10-27 --top 10
```

---

## Output Files
* `output\nifty50_expiry_movers_<start>_to_<end>.csv` — Full ranked Nifty 50 expiry performance.
* `output\fo_expiry_movers_<start>_to_<end>.csv` — Full ranked NSE F&O expiry performance.