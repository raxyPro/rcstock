# market commands

Run every command from the `rcstock\market` folder (or anywhere, if `market.bat` is on your PATH):

```
market <command> [options]
```

`market --help` prints the short version of this list.

## Daily routine

Downloading needs Zerodha; everything after it can run on any copy of the database.

**On the server (production database), every trading day after 15:45**
```
..\libs\login.bat zerodha-rax
market fetch
python tools\export_csv.py --since last
```
Zerodha login is done only in `rcstock\libs` (`login.bat zerodha-rax`); market has no login command.
`fetch` = index lists → NSE/BSE stock lists and IPO lists → Kite mapping → new prices (plus split/bonus re-downloads).
The export writes only what changed since the previous export into `exports\rcstock_<date>_<time>\`.

**On the offline / laptop copy**
```
python tools\import_csv.py <that export folder>
market bars
market scans
market web
```
Copy the export folder across (Dropbox, USB) first; with no folder given, the import takes the newest one in
`exports\`. If the laptop reaches the server's MariaDB directly, skip export / import and point its `.env` at the
server instead.

**Everything on one PC:** `libs\login.bat zerodha-rax` then `market all` (= fetch + bars + scans).

| When | Run |
|---|---|
| Once a week (e.g. Saturday) | `market daily --full` on the server, then export / import as usual |
| First time on a new copy | `python tools\export_csv.py` (full) on the server, `python tools\import_csv.py <folder> --replace`, then `market bars`, `market scans` |
| Check a database connection | `python tools\dbcheck.py` |

---|---|
| Every trading day after 15:45 | `libs\login.bat zerodha-rax` then `market all` |
| Once a week (e.g. Saturday) | `market daily --full` |
| To look at the results | `market web` |

---

## Setup

### `market init-db`
Creates or upgrades all tables and views in the `rcstock` database. It is safe to run any time; it never
deletes prices. Run it once at the start and again after an update that adds tables (it also upgrades old
layouts; if views were created by another MySQL user it prints the exact `DROP VIEW` line to run as root).

### Zerodha login (in `rcstock\libs`, not in market)
Log in once a day from the libs folder: `cd rcstock\libs` then `login.bat zerodha-rax`. It opens the Kite login
page; after logging in, paste the address you land on (it contains `request_token=...`). The session is saved in
`libs\broker_session.json` and lasts until about 6 AM the next day. Market has no login command; every market
command that talks to Kite fails with "log in from the libs folder: login.bat zerodha-rax" when it has expired.

Market has no Zerodha code or keys of its own: the Kite calls go through `libs\srvZerodha.py`, the API key and
secret are in `libs\.env` (`ZERODHA_RAX_API_KEY`, `ZERODHA_RAX_API_SECRET`) and the profile is in
`libs\broker.config`. Kite's instrument lists are cached once a day in `libs\.cache`.

---

## Loading data

### `market universe`
Downloads the member lists of every active index in `universe\indices.csv` (Nifty 500, Nifty 50 and the
sectoral indices) from niftyindices.com and updates the stock list. Stocks that leave an index get an end
date; they are never deleted. If NSE blocks the download, save the CSV by hand in `data\index_csv\`.

Lists change only twice a year, so a saved copy younger than 7 days (`UNIVERSE_REFRESH_DAYS`) is used
without downloading. If niftyindices.com refuses a download (403), the run stops asking and uses the
saved copies for the rest.

| Option | Effect |
|---|---|
| `--index NIFTYIT,NIFTYBANK` | only these index codes |
| `--force` | download now even if the saved copy is recent |

### `market master`
Loads the list of every listed stock, so the dashboard search can find any of them and IPO watchlists
know each stock's listing date:

| List | Source | Gives |
|---|---|---|
| NSE main board | NSE `EQUITY_L.csv` | symbol, name, series, ISIN, date of listing |
| NSE SME (Emerge) | NSE `SME_EQUITY_L.csv` | same |
| BSE | BSE scrip list (if bseindia.com refuses: Kite's BSE instrument list) | scrip id, scrip code, ISIN, industry |
| Price-only indices | Kite's NSE / BSE index list | every NSE equity index not in `universe\indices.csv` (India VIX, Nifty Next 50, Fin Nifty ...) + SENSEX and BANKEX; bond, leveraged / inverse, USD and NAV indices skipped. Their prices are downloaded by the next `market daily` (full history the first time) |

A company on both exchanges is kept once, as its NSE stock (matched by ISIN). The lists are downloaded once a
day (`MASTER_REFRESH_DAYS`) and saved in `data\master\`; if a download fails the saved copy is used, and a file
you save there by hand with the same name works too. Afterwards every IPO watchlist is recalculated.

It also refreshes the **F&O stock list** (table `fno_stock`: every stock with futures and options, and its lot
size) from Kite's F&O contracts; without a Kite login it uses NSE's `fo_mktlots.csv` (downloaded, or saved by hand
in `data\master\`). This feeds the *F&O stocks* universe and the F&O filter in Reports.

`market all` and `market fetch` run it after `universe`.

| Option | Effect |
|---|---|
| `--force` | download now even if today's copy exists |

### `market watch`
Watchlists. Every stock in a watchlist is part of the universe: `market all` loads its prices, builds its bars,
indicators and patterns, and scans it like an index member. Symbols can be NSE symbols (`TCS`), BSE scrip
ids (`BSE:WPIL`) or BSE scrip codes (`505872`).

| Command | Effect |
|---|---|
| `market watch` | list all watchlists with stock counts and how many still wait for prices |
| `market watch show IPO3Y` | the stocks in one list |
| `market watch new IDEAS "Multibagger ideas"` | create a list you fill yourself |
| `market watch add IDEAS TCS,BSE:WPIL,505872` | add stocks (creates the list if needed) |
| `market watch remove IDEAS TCS` | take stocks out |
| `market watch drop IDEAS` | delete a list (loaded prices stay in the database) |
| `market watch ipo --years 3` | create `IPO3Y`: every NSE main-board stock listed in the last 3 years; it is refilled by every `market master`, and stocks older than 3 years drop out |
| `market watch ipo --years 3 --sme` | the same including NSE SME listings (code `SMEIPO3Y`) |
| `market watch load` | load what new stocks need right away: map, backfill the ones without prices, build bars (needs the Zerodha login: `libs\login.bat zerodha-rax`) |

The dashboard search adds any stock it doesn't track yet to the list `SEARCHED` ("My searches").

### `market map`
Matches every stock and index to its Kite instrument (BSE-only stocks to Kite's BSE instrument). Prints anything it cannot match, with the closest
Kite names for indices, and saves Kite's full list to `data\instruments_zerodha.csv`. Fix unmatched
indices in the `zerodha_symbol` column of `indices.csv` (`-` = Kite has no price for that index).

### `market backfill`
Loads 8 years of daily candles (`HISTORY_YEARS` in `.env`) for every stock and index that has no data yet.
If it stops halfway, run it again; it continues with what is missing. About 7–10 minutes for the first load.

| Option | Effect |
|---|---|
| `--full` | re-download the full history for everyone, not only the missing ones |
| `--symbols TCS,INFY` | only these symbols |
| `--limit 20` | only the first 20 (for testing) |

### `market daily`
The daily update. For each stock it re-fetches the last 15 days and compares them with what is stored:
- everything matches: adds the new days
- prices changed (split, bonus or correction): records it in `corp_action` and re-downloads that stock's
  full history

Stocks never loaded are backfilled automatically. Today's candle is only stored after 15:45.

| Option | Effect |
|---|---|
| `--full` | weekly safety net: re-download the full history for everyone (~7 min) |
| `--symbols TCS,INFY` | only these symbols |
| `--limit 20` | only the first 20 (for testing) |

---

## Bars, indicators and patterns

### `market bars`
Builds weekly and monthly bars from the daily prices, the indicators and the candlestick patterns:

| Timeframe | SMA | RSI |
|---|---|---|
| Daily | 20, 50, 100, 200 | 14 |
| Weekly | 20, 50, 100 | 14 |
| Monthly | 20, 50 | 14 |

Normally only the last ~10 weeks are rewritten (fast). A stock whose history was re-downloaded after a
split or bonus is rebuilt in full automatically.

| Option | Effect |
|---|---|
| `--tf daily` / `--tf weekly,monthly` | only these timeframes |
| `--full` | rewrite everything for every stock |

### `market weekly` / `market monthly`
Same as `market bars --tf weekly` / `--tf monthly`.

---

## Scanners

### `market scans`
Runs the six deal scanners and stores the hits for the day. Weekly and monthly bars are rebuilt from data
up to that day only, so a past scan shows what you would have seen that evening.

| Priority | Scan |
|---|---|
| 1 | New high: 3 months, 6 months, 12 months, all-time |
| 2 | 50 SMA support (daily, weekly, monthly) |
| 3 | RSI: strong bullish = monthly and weekly RSI > 60 (last completed month / week) and daily RSI < 40; and daily RSI > 80 |
| 4 | 50 SMA alignment: monthly and weekly above 50 SMA, daily crosses above it |
| 5 | 50 SMA cross (daily, weekly, monthly) |
| 6 | Hammer: lower shadow >= 2x body, upper <= 15% of range, after a 5-bar fall; any colour (daily, running weekly, running monthly) |

| Option | Effect |
|---|---|
| *(none)* | latest trading day |
| `--date 2026-09-10` | one past day |
| `--from 2026-09-01 --to 2026-10-16` | every trading day in the range (~30 s per day) |
| `--only 1,3` | only these priorities |

Rules live in `agents\scans.py`; after changing one, re-run the days you want.

---

## The normal daily run

### `market fetch`
Download only: `universe` → `master` → `map` → `daily`. No bars, indicators or scans - use it on the machine
that talks to Zerodha when the processing happens on another copy (see the daily routine).

### `market all`
Runs `universe` → `master` → `map` → `daily` → `bars` → `scans` in that order. If the stock list can't be
refreshed the run carries on with the saved one. Run it after `libs\login.bat zerodha-rax` on every
trading day after 15:45. Takes a few minutes.

| Option | Effect |
|---|---|
| `--full` | full re-download and full rebuild (slow; use `daily --full` instead for the weekly check) |

---

## Checking and viewing

### `market status`
Health report: index member counts, anything not matched to Kite, how many stocks are loaded and up to
which date, errors, bar / indicator / pattern counts, recent corporate actions and the last jobs.

### `market web`
Starts the dashboard at http://localhost:8085 and opens your browser. Ctrl+C stops it. Needs PHP 8.1+ on
PATH with `extension=pdo_mysql` enabled in php.ini.

| Option | Effect |
|---|---|
| `--port 9000` | use another port |

Pages: **Market** (gainers / losers, breadth, sectors for any day), **Scans** (scan hits for any scanned
day), **Watchlists**, **Journal** (your trades: open, planned, closed; manage stop loss / target, close with a
reason), **Reports** (see below) and the **stock page** (with your notes and the **Trade** button). The search box at the top (press `/`) finds any NSE or BSE stock;
one that isn't tracked yet is added to My searches. The Universe menu on Market and Scans offers All stocks,
F&O stocks, every index and your watchlists. Every symbol has a copy button and a chart button (candlesticks with
Daily / Weekly / Monthly, the 50 SMA by default and the other SMAs one click away).

### Reports (dashboard)
The **Reports** page lists the reports; each one is a file in `web\reports\` (`_registry.php` lists them).

| Report | What it shows |
|---|---|
| Monthly performance | Heatmap of every stock's monthly move (close to close, or biggest swing from the previous close), the number of months that moved ≥ the big-move threshold either way, average move, biggest up / down month and how much the coming calendar month has moved in past years. For long-straddle shortlists; *F&O stocks* universe or *F&O stocks only* filter, 6–36 months, any end month, CSV download. |
| Trades | Every trade created in the journal with totals, filters and CSV. |
| ATH candidates | Stocks closing within 10% (5–20%) of their all-time high: close, each of the last 5 months' % gain, 5-month gain, the all-time high with its date, and the distance from it. Any universe and date, CSV download. |
| Indices | Every tracked index (incl. price-only ones: India VIX, Nifty Next 50, Fin Nifty, Sensex, Bankex ...): returns 1D-1Y, distance from the 50 / 200 SMA, RSI, distance from the 52-week high / low. Filter NSE / BSE / members / price only, sortable, CSV. |
| 50 SMA distance | Close vs 50 SMA in % now, with the highest above and lowest below (with dates): daily over 3 months, weekly over 6 months, monthly over 24 months (running week / month). Any universe and date, sortable, CSV. |
| 50 SMA cross trades | Pick a stock: every trade from a 50 SMA bullish cross to the next bearish cross on daily, weekly and monthly charts, the top trade, and how the big winners looked at the cross. Saved by data date; **Refresh** recalculates (run `market init-db` once to add its tables, or the page creates them). |

### `market dumpdb`
Writes `dumpdb.md`: every table and view with columns, keys, row counts, value lists, sample rows and
ready-to-use SQL, for building other front ends. Re-run it after schema changes.

| Option | Effect |
|---|---|
| `--out C:\path\file.md` | write somewhere else |
| `--rows 5` | sample rows per table (default 3) |

---

## Trades from all brokers

### `market trades`
Copies your trades from **ICICI Direct**, **Dhan** and **Zerodha** into one table, `tradeall`, in the `rcstock`
database. New trades are inserted. A trade that is already there keeps everything as it is except the brokerage /
tax columns, which are refreshed (a blank value from the broker never wipes a stored one), so it is safe to re-run
any range as often as you like.

```
market trades                                                  all brokers, all segments, last 7 days
market trades --broker dhan --segment fno --from 2026-10-01 --to 2026-10-22
market trades dhan fno 2026-10-01 2026-10-22                   same, positional (any order of broker / segment)
market trades icicidirect equity 01-Oct-26                     from 1 Oct to today
market trades --segment equity --from 2026-04-01               every broker, cash trades only
market trades zerodha --file tradebook-AB1234-FO.csv           Zerodha history from the Console tradebook
```

| Option | Values | Default |
|---|---|---|
| `--broker` | `icicidirect` (or `icici`, `breeze`), `dhan`, `zerodha` (or `kite`), `all` | `all` |
| `--segment` | `equity` (or `eq`, `cash`), `fno` (or `fo`), `currency`, `commodity`, `all` | `all` |
| `--from`, `--to` | `2026-10-01`, `01-10-2026` or `01-Oct-26` | last 7 days to today |
| `--file` | Zerodha Console tradebook CSV (Reports → Tradebook → download) | - |

Keys are read from environment variables; a real environment variable wins over the same name in `.env`:

| Broker | Variables | Notes |
|---|---|---|
| ICICI Direct | `BREEZE_API_KEY`, `BREEZE_API_SECRET`, `BREEZE_SESSION_TOKEN` | session token is valid for one day: log in at api.icicidirect.com/apiuser/login and copy the `apisession` value |
| Dhan | `DHAN_CLIENT_ID`, `DHAN_ACCESS_TOKEN` | access token from web.dhan.co → Profile → DhanHQ Trading APIs |
| Zerodha | none here | uses the `rcstock\libs` Zerodha profile (`ZERODHA_PROFILE`, default `zerodha-rax`) and its session from `libs\login.bat zerodha-rax` |

Setting them for one Command Prompt window: `set DHAN_ACCESS_TOKEN=...` then run `market trades`.

What each broker gives:

| Broker | Rows | History | Charges |
|---|---|---|---|
| ICICI Direct | one per order and day (no trade id) | any range (fetched 30 days at a time) | brokerage + taxes as one amount (`taxes_total`) |
| Dhan | one per fill | any range | brokerage, STT, exchange, SEBI, GST, stamp duty |
| Zerodha | one per fill | **API: today only.** Earlier days: `--file` with the Console tradebook | API: from Kite's contract-note calculator, split over the order's fills; CSV: none |

ICICI supports equity and F&O here; currency / commodity are skipped. ICICI stores its own stock codes
(`RELIND`, `CNXBAN`), Dhan and Zerodha the exchange symbols - `symbol` is always the underlying for F&O.

Output: one line per broker - trades fetched, new, already there, and how many of those had different charges.
If one broker fails (expired token, missing key) the others still run; the run is logged in `job_log`
as `trades` (OK / PARTIAL / ERROR) and the command ends with code 1.

```
Trade sync 01-Oct-2026 .. 22-Oct-2026 | brokers: ICICI, DHAN, ZERODHA | segments: EQUITY, FNO, CURRENCY, COMMODITY

  Broker    Fetched    New  Existing  Charges chg  Segments / message
  ICICI           3      3        0            0  EQUITY 1, FNO 2  (0.6s)
  DHAN            0      0        0            0  FAILED: access refused (401) - DHAN_ACCESS_TOKEN expired or wrong ...
  ZERODHA         2      2        0            0  EQUITY 1, FNO 1  (0.4s)
```

Useful queries:
```sql
-- all trades in a month, every broker
SELECT broker, trade_date, symbol, instrument, expiry, strike, side, qty, price, total_charges
FROM tradeall WHERE trade_date BETWEEN '2026-10-01' AND '2026-10-31' ORDER BY trade_date, trade_time;

-- charges per broker and segment
SELECT broker, segment, COUNT(*) trades, SUM(trade_value) turnover, SUM(total_charges) charges
FROM tradeall GROUP BY broker, segment;
```

---

## Moving the downloaded data to another database (CSV)

Only the data that comes from outside is moved; bars, indicators, patterns and scans are rebuilt from it.
Two standalone scripts in `tools\`:

| Script | Does |
|---|---|
| `python tools\export_csv.py` | full export: one CSV per table + `manifest.json` in `exports\rcstock_YYYYMMDD_HHMM\` (login from `.env`) |
| `python tools\export_csv.py --since last` | daily top-up: prices fetched since the previous export (new days and histories re-downloaded after a split), small tables in full |
| `python tools\export_csv.py --since 2026-10-20` | the same from a given day |
| `python tools\export_csv.py --out D:\xfer` | write the export somewhere else |
| `python tools\import_csv.py` | load the newest export into the database set in `MYSQL = {...}` at the top of the script (empty password = asked) |
| `python tools\import_csv.py <folder> --replace` | first load / full refresh: empty the tables, then load |

Tables exported: Zerodha data (`price_daily`, `security_map`, `sync_state`, `corp_action`, `provider`) and what
the prices hang on (`security`, `index_master`, `index_membership`, `listing`, `watchlist`, `watchlist_item`).
Missing tables are created from `db\schema.sql`. The import refuses to load into the database the export came
from, and refuses a merge into a database whose stock ids don't match (load it once with `--replace`).

Then, in a market folder whose `.env` has `DB_NAME` set to that database: `market bars` and `market scans`.

## Options that work on several commands

| Option | Used by | Effect |
|---|---|---|
| `--provider fake` | all | use the offline test data generator instead of Zerodha |
| `--symbols A,B` | `backfill`, `daily`, `all` | only these symbols |
| `--limit N` | `backfill`, `daily`, `all` | only the first N securities |
| `--full` | `backfill`, `daily`, `bars`, `all` | redo everything instead of only what changed |
| `--force` | `universe`, `master`, `all` | download lists now instead of using a recent saved copy |

## Settings in `.env`

| Setting | Meaning |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASS` | MySQL login (database `rcstock`, user `raxst`) |
| `ZERODHA_PROFILE` | Zerodha profile in `libs\broker.config` (default `zerodha-rax`); Kite keys live in `libs\.env` |
| `RCSTOCK_LIBS` | the `rcstock\libs` folder, only if it is not next to `market` (default `..\libs`) |
| `BREEZE_API_KEY`, `BREEZE_API_SECRET`, `BREEZE_SESSION_TOKEN` | ICICI Direct keys for `market trades` (token changes daily) |
| `DHAN_CLIENT_ID`, `DHAN_ACCESS_TOKEN` | Dhan keys for `market trades` |
| `PROVIDER` | `zerodha` (default) or `fake` |
| `HISTORY_YEARS` | years of daily history to load (default 8) |
| `DELTA_LOOKBACK_DAYS` | days re-checked by `market daily` (default 15) |
| `CA_TOLERANCE` | price mismatch that counts as a split / bonus (default 0.005 = 0.5%) |
| `OFFLINE` | `1` = never download index or stock lists, use the files in `data\index_csv\` and `data\master\` |
| `UNIVERSE_REFRESH_DAYS` | re-download index member lists after this many days (default 7) |
| `MASTER_REFRESH_DAYS` | re-download the NSE / BSE stock lists after this many days (default 1) |
