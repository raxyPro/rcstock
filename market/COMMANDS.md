# market commands

Run every command from the `rcstock\market` folder (or anywhere, if `market.bat` is on your PATH):

```
market <command> [options]
```

`market --help` prints the short version of this list.

## Daily routine

| When | Run |
|---|---|
| Every trading day after 15:45 | `market login` then `market all` |
| Once a week (e.g. Saturday) | `market daily --full` |
| To look at the results | `market web` |

---

## Setup

### `market init-db`
Creates or upgrades all tables and views in the `rcstock` database. It is safe to run any time; it never
deletes prices. Run it once at the start and again after an update that adds tables (it also upgrades old
layouts; if views were created by another MySQL user it prints the exact `DROP VIEW` line to run as root).

### `market login`
Daily Zerodha login. Opens the Kite login page; after logging in, paste the address you land on
(it contains `request_token=...`). The session is saved in `.kite_token.json` and lasts until about
6 AM the next day. Every command that talks to Kite fails with "run: market login" when it has expired.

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

### `market map`
Matches every stock and index to its Kite instrument. Prints anything it cannot match, with the closest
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
| 3 | RSI grandfather-father-son: monthly and weekly RSI > 60 (last completed month / week), daily RSI crossed up through 40 in the last 5 sessions and still above 40 |
| 4 | 50 SMA alignment: monthly and weekly above 50 SMA, daily crosses above it |
| 5 | 50 SMA cross (daily, weekly, monthly) |
| 6 | Long lower shadow (daily, weekly, monthly) |

| Option | Effect |
|---|---|
| *(none)* | latest trading day |
| `--date 2026-09-10` | one past day |
| `--from 2026-09-01 --to 2026-10-16` | every trading day in the range (~30 s per day) |
| `--only 1,3` | only these priorities |

Rules live in `agents\scans.py`; after changing one, re-run the days you want.

---

## The normal daily run

### `market all`
Runs `universe` → `map` → `daily` → `bars` → `scans` in that order. Run it after `market login` on every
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
day) and the **stock page**. Every symbol has a copy button and a chart button (candlesticks with
Daily / Weekly / Monthly, the 50 SMA by default and the other SMAs one click away).

### `market dumpdb`
Writes `dumpdb.md`: every table and view with columns, keys, row counts, value lists, sample rows and
ready-to-use SQL, for building other front ends. Re-run it after schema changes.

| Option | Effect |
|---|---|
| `--out C:\path\file.md` | write somewhere else |
| `--rows 5` | sample rows per table (default 3) |

---

## Options that work on several commands

| Option | Used by | Effect |
|---|---|---|
| `--provider fake` | all | use the offline test data generator instead of Zerodha |
| `--symbols A,B` | `backfill`, `daily`, `all` | only these symbols |
| `--limit N` | `backfill`, `daily`, `all` | only the first N securities |
| `--full` | `backfill`, `daily`, `bars`, `all` | redo everything instead of only what changed |

## Settings in `.env`

| Setting | Meaning |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASS` | MySQL login (database `rcstock`, user `raxst`) |
| `KITE_API_KEY`, `KITE_API_SECRET` | from your Kite Connect app |
| `PROVIDER` | `zerodha` (default) or `fake` |
| `HISTORY_YEARS` | years of daily history to load (default 8) |
| `DELTA_LOOKBACK_DAYS` | days re-checked by `market daily` (default 15) |
| `CA_TOLERANCE` | price mismatch that counts as a split / bonus (default 0.005 = 0.5%) |
| `OFFLINE` | `1` = never download index lists, use the CSVs in `data\index_csv\` |
| `UNIVERSE_REFRESH_DAYS` | re-download index member lists after this many days (default 7) |
