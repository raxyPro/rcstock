# rcstock – Data guide for AI (writing analysis programs)

Give this file to any AI model before asking it to write an analysis / scan / report / backtest on rcstock data.
It describes **what data exists, where, its keys, its rules and its traps**, so the model can write code without
re-discovering the data.

Last updated: 2026-11-21

---

## 0. Rules for the AI (read first)

1. **Read-only.** Analysis programs only `SELECT`. Never write to, alter or delete market tables
   (`price_*`, `indicator_*`, `candle_pattern`, `security*`, `index_*`, `tblfo`). If results must be stored,
   create your own new table (e.g. `an_<name>`) and say so.
2. **Confirm the schema first.** Before writing code, run the check in §7 (or ask the user to run it and paste the
   output). Columns marked *(verify)* below are from design notes, not yet checked against the live DB.
3. **Never print or copy secrets** (`.env`, `broker.config`, `broker_session.json`, `brokers-keys.txt`).
   Read DB settings from the existing `.env` files; do not hard-code passwords.
4. **No look-ahead.** When evaluating "as of" day D, use only rows with date ≤ D, and for weekly / monthly use the
   **last completed** bar (see §3.4).
5. Follow the user's rules exactly; do not add extra filters or conditions that were not asked for.
6. Dates in output as `YYYY-MM-DD`. Explain results in short plain language.

---

## 1. Two databases on the same MySQL / MariaDB server

| Database | What | Connection settings |
|---|---|---|
| `rcstock` | Cash market (stocks + indices) – daily / weekly / monthly bars, SMA, RSI, candle patterns, universe, scans | `market\.env` (`DB_HOST, DB_PORT, DB_NAME=rcstock, DB_USER=raxst, DB_PASS`) |
| `stockdata` | NSE bhavcopy: **`tblfo`** (F&O EOD), `tblcm` (cash EOD), `tblyahoo` (index spot), `tblcm_min` (intraday) | `trade\.env` / `web\.env` → `FO_DB_NAME=stockdata` |

- Both live on the same server, so one connection can join across them with `stockdata.tblfo` / `rcstock.security`.
- Production: XAMPP **MariaDB 10.4** on Windows. Use only SQL that works on 10.4 (window functions are OK;
  no `LATERAL`, no JSON_TABLE).
- Python: use `mysql-connector-python` with `use_pure=True` (the C driver crashes on the server).
  `pandas.read_sql` on a plain DBAPI connection is fine.
- Code locations: Windows `C:\Users\Hp\Dropbox\AppDev\rcstock\`. Cash analysis → `market\`;
  F&O analysis/backtests → `backtest\` or `trade\`; web reports → `market\web\reports\` (one file per report,
  registered in `_registry.php`).

---

## 2. Cash data (`rcstock`) – the master tables

### 2.1 `security` – one row per stock / index (confirmed)
| Column | Meaning |
|---|---|
| `security_id` | **Our own id – use it everywhere** (PK, INT) |
| `exchange` | `NSE` (or `BSE` for BSE-only stocks) |
| `symbol` | NSE symbol (e.g. `RELIANCE`) or index name (e.g. `NIFTY 50`, `NIFTY BANK`) |
| `sec_type` | `EQ` or `INDEX` |
| `isin`, `name`, `series` | |
| `industry` | NSE industry (from index constituent files) – use for sector grouping |
| `active` | 1 = active |

Broker ids live only in `security_map` – analysis code never needs them.

### 2.2 Universe
- `v_universe` (view): `security_id, symbol, sec_type, name, industry` = active index members + indices + active
  watchlist stocks. **Default universe for any analysis.**
- `index_master` (`index_id, code, name, category BROAD/SECTORAL/THEMATIC, security_id` = the index's own price series).
- `index_membership` (`index_id, security_id, valid_from, valid_to`; `valid_to IS NULL` = current member).
  Membership history only exists from the date loading started (no survivorship-free history before that).
- Universe codes used by the CLI / pages: `ALL`, `FNO`, `wl:<CODE>` (watchlist), index codes (`NIFTY500`, `NIFTYIT` …).

---

## 3. Price bars and indicators (`rcstock`)

All prices come from **Zerodha Kite**, **split / bonus adjusted**. When a corporate action is detected the stock's
whole history is re-downloaded (logged in `corp_action`), so stored history is always the adjusted series.
History: **8 years** (`HISTORY_YEARS=8`).

### 3.1 Bar tables

| Timeframe | Bar table | Date key | Notes |
|---|---|---|---|
| Daily | `price_daily` | `trade_date` | Only completed days (stored after 15:45) |
| Weekly | `price_weekly` | `week_start` = **Monday** of the week (Mon–Fri) | `is_partial` = 1 for the running week |
| Monthly | `price_monthly` | `month_start` = **1st** of the month | `is_partial` = 1 for the running month |

Columns (confirmed): `security_id, <date key>, open, high, low, close, volume`.
`price_daily` also has `provider_id, fetched_at`. `price_monthly` has `trade_days, last_trade_date, is_partial`;
`price_weekly` has the same set *(verify)*. Primary key = (`security_id`, date key).

### 3.2 Indicator tables (one row per bar, same keys)

| Timeframe | Table | SMA columns | RSI |
|---|---|---|---|
| Daily | `indicator_daily` | `sma20, sma50, sma100, sma200` | `rsi14` |
| Weekly | `indicator_weekly` | `sma20, sma50, sma100` | `rsi14` |
| Monthly | `indicator_monthly` | `sma20, sma50` | `rsi14` |

- `sma50` and `rsi14` confirmed; other SMA column names *(verify)*.
- SMA = simple average of `close`. **RSI(14) uses Wilder's smoothing** (same as TradingView / Kite charts).
- Value is `NULL` until enough bars exist (e.g. monthly `sma50` needs 50 months → only ~4 years of 8 have it).
- Indicators on a partial week / month are provisional (they move until the bar completes).
- Join pattern (confirmed, used by the 50 SMA cross report):

```sql
SELECT p.trade_date AS d, p.open, p.high, p.low, p.close, p.volume, i.sma50, i.rsi14
FROM price_daily p
LEFT JOIN indicator_daily i ON i.security_id = p.security_id AND i.trade_date = p.trade_date
WHERE p.security_id = ?
ORDER BY p.trade_date;
-- weekly:  price_weekly  / indicator_weekly  on week_start
-- monthly: price_monthly / indicator_monthly on month_start
```

### 3.3 Candle patterns – `candle_pattern`
One row per pattern found. Columns (names *(verify)*): `security_id`, `timeframe` (`D`/`W`/`M`), bar date,
`pattern`, bull/bear direction. Patterns (rules in `market\analytics\candles.py`):
DOJI, DRAGONFLY_DOJI, GRAVESTONE_DOJI, HAMMER, HANGING_MAN, INVERTED_HAMMER, SHOOTING_STAR,
BULL/BEAR_MARUBOZU, BULL/BEAR_ENGULFING, BULL/BEAR_HARAMI, PIERCING_LINE, DARK_CLOUD_COVER,
MORNING_STAR, EVENING_STAR, THREE_WHITE_SOLDIERS, THREE_BLACK_CROWS.
Reversal patterns require a prior trend (close before the pattern vs 5 bars earlier).

### 3.4 Multi-timeframe without look-ahead
For a daily bar on day D:
- **Last completed week** = the latest `price_weekly` row with `week_start` < Monday of D's week.
- **Last completed month** = the latest `price_monthly` row with `month_start` < 1st of D's month.
- Do **not** use the stored partial bar for past dates: it reflects data up to today, not up to D.
  If you need the running week/month as of D, rebuild it from `price_daily` rows ≤ D
  (that is what `market scans --date` does).

### 3.5 Other useful tables
| Table | What |
|---|---|
| `scan_result` | Stored scan hits per date (`YYYY-MM-DD`). Scans: 1 New highs, 2 50 SMA support, 3 RSI, 4 50 SMA alignment, 5 50 SMA cross, 6 Hammer |
| `sma_cross_run`, `sma_cross_trade` | Saved 50 SMA cross trade runs (Reports) |
| `corp_action` | Detected splits / bonuses (`security_id, detected_on, first_changed_date, factor, ca_type`) |
| `sync_state`, `job_log` | Load status – check `MAX(trade_date)` before trusting "latest" data |
| Journal tables | Notes + trades (`journal_lib.php`) – not price data |

---

## 4. F&O data – `stockdata.tblfo` (NSE F&O bhavcopy, EOD)

**Coverage: 1 Jan 2026 onward only.** Older F&O data is in separate files, not in the DB.
**Not adjusted** for corporate actions (raw exchange data): strikes and lot sizes change on splits / bonuses.

| Column | Meaning |
|---|---|
| `dt` | Trade date |
| `sym` | Underlying symbol (`NIFTY`, `BANKNIFTY`, `RELIANCE` …) |
| `opt` | `CE` / `PE` for options, **`XX` for futures** |
| `expdt` | Expiry date |
| `stk` | Strike (**0 for futures**) |
| `opn`, `hgh`, `low` | Open / high / low |
| `cls` | **NSE official close** (volume-weighted last 30 min) – used for daily P&L |
| `lst` | Last traded price (what broker apps show; can differ from `cls`) |
| `stlcls` | Settlement price |
| `oi`, `chg_oi` | Open interest, change in OI |
| `tvol` | Traded volume (contracts) |
| `cash` | Underlying price on that day (from bhavcopy) |
| `lot` | Lot size |

Index: (`dt`, `sym`). Always filter on `dt` and `sym` first.

**Rules / traps**
- **Monthly expiry** = an expiry that has a futures row (`opt='XX'`) for that `sym`. Weekly expiries (NIFTY) exist only
  as option rows.
- Current-month future on day D: `opt='XX' AND expdt >= D` → smallest `expdt`.
- ATM strike: strike nearest to the underlying (default: underlying **open** for entry-at-open logic; else `cash`
  or the future's price). Fallback: strike where CE ≈ PE.
- Underlying spot:
  - indices (NIFTY, BANKNIFTY …) → `stockdata.tblyahoo` (preferred over `tblcm` / F&O-derived prices)
  - stocks → `stockdata.tblcm WHERE series = 'EQ'`
  - or the adjusted series in `rcstock.price_daily` via `security.symbol = tblfo.sym` (adjusted ≠ raw: compare with care).
- `tblfodates` exists but is only partly filled – do not rely on it for the list of dates / expiries;
  use `SELECT DISTINCT dt / expdt FROM tblfo`.
- Rows with `tvol = 0` / `oi = 0` are illiquid; prices may be stale – apply liquidity filters when the analysis needs real fills.
- Costs: reuse `trade\backtest\costs.py` (Zerodha fee structure + slippage). P&L in rupees = points × `lot` × lots.

```sql
-- NIFTY option chain for one day and the nearest expiry
SELECT stk, opt, cls, oi, chg_oi, tvol
FROM stockdata.tblfo
WHERE dt = '2026-11-20' AND sym = 'NIFTY' AND opt IN ('CE','PE')
  AND expdt = (SELECT MIN(expdt) FROM stockdata.tblfo
               WHERE dt = '2026-11-20' AND sym = 'NIFTY' AND expdt >= '2026-11-20')
ORDER BY stk, opt;
```

---

## 5. Joining cash and F&O

```sql
-- F&O stocks with their daily RSI / 50 SMA on a date
SELECT s.symbol, p.close, i.rsi14, i.sma50
FROM rcstock.security s
JOIN rcstock.price_daily p     ON p.security_id = s.security_id AND p.trade_date = '2026-11-20'
LEFT JOIN rcstock.indicator_daily i ON i.security_id = s.security_id AND i.trade_date = p.trade_date
WHERE s.sec_type = 'EQ'
  AND s.symbol IN (SELECT DISTINCT sym FROM stockdata.tblfo WHERE dt = '2026-11-20' AND opt = 'XX');
```
- Match on `security.symbol = tblfo.sym` (NSE symbols). Index names differ (`NIFTY 50` in `security` vs `NIFTY`
  in `tblfo`) – map indices explicitly.
- Symbol changes: `security` follows the current symbol (ISIN-matched); `tblfo` keeps the symbol of each day.

---

## 6. Standard template for a new analysis program (Python)

```python
"""<name> – <one line what it finds>. Rule: <exact rule as given by user>."""
import os, mysql.connector, pandas as pd

def conn(db):
    # read host/user/password from market\.env (rcstock) or trade\.env (stockdata); never print them
    return mysql.connector.connect(host=..., user=..., password=..., database=db, use_pure=True)

def load_daily(cn, ids, start):
    sql = """SELECT p.security_id, p.trade_date, p.open, p.high, p.low, p.close, p.volume,
                    i.sma20, i.sma50, i.sma100, i.sma200, i.rsi14
             FROM price_daily p LEFT JOIN indicator_daily i
               ON i.security_id=p.security_id AND i.trade_date=p.trade_date
             WHERE p.trade_date >= %s AND p.security_id IN ({})""".format(",".join(["%s"]*len(ids)))
    return pd.read_sql(sql, cn, params=[start, *ids])

# 1. universe from v_universe  2. load in batches of ~50 stocks  3. apply the rule
# 4. output: CSV in market\output\<name>\ + a short summary (count, top rows)
```
- Load data in batches of stocks (8 years × 500+ stocks is large); read only the years the rule needs.
- DECIMAL columns come back as `Decimal` – convert with `astype(float)`.
- Add a `--date` (as-of) option and a `--universe` option (`ALL`, `FNO`, `wl:CODE`, index code) where it makes sense.
- When a market feature is added, also update `market\FEATURES.md` (feature + dated change log) and
  `COMMANDS.md` / `README.md` if commands change.

---

## 7. Schema check (run before coding)

```sql
SELECT table_schema, table_name, GROUP_CONCAT(column_name ORDER BY ordinal_position) AS cols
FROM information_schema.columns
WHERE (table_schema = 'rcstock'   AND table_name IN ('security','v_universe','price_daily','price_weekly',
        'price_monthly','indicator_daily','indicator_weekly','indicator_monthly','candle_pattern','scan_result'))
   OR (table_schema = 'stockdata' AND table_name IN ('tblfo','tblcm','tblyahoo'))
GROUP BY table_schema, table_name;

SELECT MIN(trade_date), MAX(trade_date) FROM rcstock.price_daily;
SELECT MIN(dt), MAX(dt), COUNT(DISTINCT sym) FROM stockdata.tblfo;
```
If any column differs from this guide, trust the live DB and tell the user so this guide can be corrected.
