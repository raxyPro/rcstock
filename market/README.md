# rcstock market — data → dashboard system (stage 1: cash database)

Everything it does is listed in `FEATURES.md` (with a change log); every command is in `COMMANDS.md`.

Broker-independent daily price database for **Nifty 500 + Nifty 50, Midcap 50/100/150, Smallcap 50/100/250, Microcap 250 and all NSE sectoral indices**,
8 years of daily candles, **weekly and monthly bars**, **SMA + RSI(14)** and **19 candlestick patterns** on all three timeframes. Zerodha Kite is the first provider.

## One-time setup (Windows)
1. `python -m pip install -r requirements.txt`
2. In MySQL as root run `db\setup_user.sql` (first replace `CHANGE_ME` with raxst's password).
   Skip if database `rcstock` and user `raxst` already exist.
3. Copy `.env.example` to `.env` and fill `DB_PASS`. Zerodha uses the shared broker library in `..\libs`:
   its keys go in `libs\.env` (`ZERODHA_RAX_API_KEY`, `ZERODHA_RAX_API_SECRET`, from developers.kite.trade →
   your app; the paid Connect plan is needed for historical data). The `libs` folder must sit next to `market`
   (or set `RCSTOCK_LIBS`).
4. `market init-db`
5. In `rcstock\libs` run `login.bat zerodha-rax` → log in to Zerodha, paste the redirect URL it asks for
   (the only Zerodha login; market has no login command).
6. `market all` → loads index members, maps them to Kite, backfills 8 years, builds bars, indicators and patterns.
   First run ≈ 550 securities × 2 requests ≈ 7–10 minutes.
7. `market status` → check nothing is missing.

## Daily / weekly routine
| When | Command |
|---|---|
| Every trading day after 15:45 | `libs\login.bat zerodha-rax` then `market all` (one PC), or `market fetch` + export / import + `market bars` + `market scans` (download on the server, process offline - see COMMANDS.md) |
| Once a week (e.g. Saturday) | `market daily --full` (re-downloads all history — safety net) |

`all` = universe → master → map → daily → bars → scans. `market bars` builds bars, indicators and patterns on its own
(`--tf weekly` for one timeframe, `--full` to rewrite everything; normally only the last ~10 weeks are rewritten). Today's candle is only stored after 15:45.

## How splits / bonuses are handled
Kite returns history already adjusted for splits, bonus, rights and spin-offs, and rewrites past candles on the ex-date.
`daily` re-fetches the last 15 days for each stock and compares them with what is stored:
- all closes match (±0.5%) → just add the new days
- any mismatch → logged in `corp_action` (factor e.g. 0.5 for 1:1 bonus) and the stock's full 8-year history is re-downloaded
  so stored data always equals the provider's adjusted series.

## Index lists
`universe\indices.csv` lists every index: NSE constituent file, page URL and the Kite symbol.
- Members come from niftyindices.com. If NSE blocks the download, open the index page in a browser,
  download "Index Constituent", and save it in `data\index_csv\` with the `constituent_file` name
  (or as `<code>.csv`). Every successful download is also cached there as `<code>.csv`.
- Members that leave an index get `valid_to` set — never deleted — so membership history builds up from today.
- Indices with an empty `zerodha_symbol` are matched by name; anything not matched shows in `market status`
  → put the right Kite symbol in that column.
- Set `active` to 0 to drop an index.

## Watchlists, search and BSE stocks
The universe is the index members **plus every stock in a watchlist**, so anything you put in a list gets
prices, bars, indicators, patterns and scans like a Nifty stock.
- `market master` loads every NSE main-board, NSE SME and BSE stock (table `listing`) - this is what the
  dashboard search looks through, and where IPO lists get listing dates.
- **IPO lists** (`market watch ipo --years 3`, or New list on the Watchlists page) hold every NSE stock listed
  in the last N years and are recalculated each day; `--sme` adds NSE SME listings.
- **Your own lists**: `market watch add IDEAS TCS,BSE:WPIL`, or the Add box on the Watchlists page.
- **Search** (box at the top of every page, `/` to jump to it): a stock that isn't tracked yet is added to
  *My searches* and shows up after the next `market all` (or `market watch load`).
- **BSE**: one company is one stock. Companies on both exchanges use their NSE prices (matched by ISIN), so
  BSE adds only the BSE-only companies; those are priced from Kite's BSE feed and marked BSE on the pages.

## Indicators and candlestick patterns
| Timeframe | Bars | SMA | RSI |
|---|---|---|---|
| Daily | `price_daily` | 20, 50, 100, 200 | 14 (Wilder) |
| Weekly (Mon–Fri, keyed by Monday) | `price_weekly` | 20, 50, 100 | 14 |
| Monthly (keyed by the 1st) | `price_monthly` | 20, 50 | 14 |

RSI uses Wilder's smoothing (same as TradingView / Kite charts). The running week/month is flagged
`is_partial=1` — its indicators and patterns are provisional until the bar completes.

Patterns (`candle_pattern`, one row per pattern found; `timeframe` = D / W / M), exact rules in `analytics/candles.py`:
- single bar: DOJI, DRAGONFLY_DOJI, GRAVESTONE_DOJI, HAMMER, HANGING_MAN, INVERTED_HAMMER, SHOOTING_STAR, BULL/BEAR_MARUBOZU
- two bars: BULL/BEAR_ENGULFING, BULL/BEAR_HARAMI, PIERCING_LINE, DARK_CLOUD_COVER
- three bars: MORNING_STAR, EVENING_STAR, THREE_WHITE_SOLDIERS, THREE_BLACK_CROWS

Reversal patterns require the matching prior trend (close before the pattern vs 5 bars earlier).

## Tables (database `rcstock`)
| Table / view | What |
|---|---|
| `security` | our stock / index master (security_id, symbol, ISIN, industry) |
| `provider`, `security_map` | broker ids per security — the only broker-specific data |
| `price_daily` | daily OHLCV (adjusted) |
| `corp_action` | detected split / bonus / corrections |
| `index_master`, `index_membership` | indices and members with valid_from / valid_to |
| `price_weekly`, `price_monthly` | weekly / monthly bars with `is_partial` |
| `indicator_daily`, `indicator_weekly`, `indicator_monthly` | SMAs + RSI(14) per timeframe |
| `candle_pattern` | detected patterns (security, timeframe, bar_date, pattern, BULL/BEAR/NEUTRAL) |
| `build_state` | last bar built per security/timeframe (incremental rebuilds) |
| `sync_state`, `job_log` | per-security sync status, job history |
| `scan_definition`, `scan_result`, `scan_run` | deal scanners, hits per day (as of that day), scan runs |
| `listing` | every NSE / NSE SME / BSE stock with ISIN and NSE listing date (search, IPO lists) |
| `watchlist`, `watchlist_item` | watchlists and their stocks (removed_on NULL = in the list) |
| `fno_stock` | stocks with futures & options and their lot size |
| `stock_note` | your notes per stock |
| `journal_trade`, `journal_event` | your trades (planned / open / closed / cancelled) and every change to them |
| `tradeall` | your trades from ICICI Direct, Dhan and Zerodha, all segments, with charges (`market trades`) |
| `v_universe`, `v_daily_ind`, `v_weekly_ind`, `v_monthly_ind`, `v_candle_patterns`, `v_scan_results` | dashboard-ready views (price + indicators + % vs each SMA) |

Examples
```sql
-- stocks above their 50-month SMA this month
SELECT symbol, industry, close, sma50, pct_vs_sma50 FROM v_monthly_ind
WHERE sec_type='EQ' AND is_partial=1 AND pct_vs_sma50 > 0 ORDER BY pct_vs_sma50 DESC;

-- daily: above 200-DMA and RSI under 40 (pullback in an uptrend)
SELECT symbol, close, sma200, rsi14 FROM v_daily_ind
WHERE trade_date = (SELECT MAX(trade_date) FROM price_daily) AND close > sma200 AND rsi14 < 40;

-- bullish patterns on the latest weekly bar
SELECT symbol, industry, pattern FROM v_candle_patterns
WHERE timeframe='W' AND direction='BULL' AND bar_date = (SELECT MAX(bar_date) FROM candle_pattern WHERE timeframe='W');
```

## Dashboard (PHP)
`market web` starts the dashboard at http://localhost:8085 and opens your browser (Ctrl+C stops it).
Needs PHP 8.1+ on PATH with `extension=pdo_mysql` enabled in php.ini. It reads the database login from `market\.env`.

- **Market page**: pick any trading day (arrows step one session; the date box jumps anywhere) and a period
  (1D, 1W, 1M, 3M, 1Y). Shows breadth, sector tiles coloured by their move, and top gainers / losers with
  volume vs 20-day average, RSI, distance from the 200 DMA and the day's candle patterns.
- **Universe**: All stocks, Nifty 500, Nifty 50, any sector or any of your watchlists - click a sector tile or use the drop-down.
- **Watchlists page**: each list with 1D / 1M / 3M / 1Y change, change since listing (IPO lists) or since added,
  distance from the 52-week high, RSI daily / weekly / monthly, above or below the 50 SMA on each timeframe and
  recent scan hits; sort by any column, add and remove stocks, create lists.
- **Stock page**: click a symbol for a 1-year chart (close, 50/200 DMA, RSI) and daily / weekly / monthly trend.
- Sectors without an index price from Kite show the average move of their members.
- **Copy a symbol**: the copy icon next to any symbol puts it on the clipboard (a tick confirms it).
- **Charts in the same window**: the candle icon next to any symbol opens a candlestick chart over the page,
  with Daily / Weekly / Monthly tabs (or keys D, W, M), the 50 SMA (click SMA 20 / 100 / 200 to add or hide others;
  your choice is remembered), volume, RSI 14 and pattern arrows.
  Scroll to zoom, drag to pan, Esc to close. Charts follow the page date: weekly and monthly candles are
  built from data up to that day. The stock page shows the same chart. Charts use TradingView Lightweight
  Charts (Apache-2.0, bundled in `web\assets\vendor`, no internet needed).

`market web --port 9000` uses another port. The pages live in `web\` (`lib.php` has all the queries).

## Deal scanners
`market scans` evaluates six scanners for the latest trading day and stores the hits (`scan_result`);
`market all` runs it at the end. Any day can be scanned **as of** that day:
`market scans --date 2026-09-10`, a range `--from 2026-09-01 --to 2026-10-16`, or some priorities `--only 1,3`.
For a past day every weekly / monthly bar is rebuilt from data up to that day only, so the running week or
month looks exactly as it did then. One day takes about 30 s for the Nifty 500.

| Priority | Scan | Rule on the scan day |
|---|---|---|
| 1 | New highs: 3M, 6M, 12M, all-time | Day's high above the highest high of the previous 63 / 126 / 252 sessions, or of all stored history (data from 2018, needs 1 year of history) |
| 2 | 50 SMA support (D / W / M) | Low touches the 50 SMA (within 0.5%), body stays above it, lower shadow >= body |
| 3 | RSI: strong bullish / daily > 80 | **M>60 W>60 D<40**: monthly and weekly RSI > 60 on the last completed month / week and daily RSI < 40 on the scan day (pullback in a strong trend). **D>80**: daily RSI > 80 |
| 4 | 50 SMA alignment | Monthly and weekly close above their 50 SMA, daily close crosses above the daily 50 SMA |
| 5 | 50 SMA cross (D / W / M) | Close crosses from below to above the 50 SMA |
| 6 | Hammer (D / W / M) | Lower shadow >= 2x body, upper shadow <= 15% of the range, not a doji, after a 5-bar fall; either colour |

Each rule is one short function in `agents/scans.py`; change a threshold and re-run `market scans` for the days you want.
The dashboard's **Scans** page shows the results for any scanned day, per index or sector, with the stocks
that appear in more than one scan at the top. Stock pages list their scan hits over the last 30 sessions.

## Database reference for front-end work
`market dumpdb` writes `dumpdb.md`: every table and view with columns, keys, row counts, value lists,
sample rows, relationships and ready-to-use SQL recipes (gainers/losers, sector performance, patterns,
chart data). Re-run it after schema changes. Options: `--out file.md`, `--rows 5`.

## Your trades from all brokers
`market trades` copies trades from ICICI Direct, Dhan and Zerodha into `tradeall`
(e.g. `market trades dhan fno 2026-10-01 2026-10-22`). Keys come from environment variables -
`BREEZE_API_KEY` / `BREEZE_API_SECRET` / `BREEZE_SESSION_TOKEN`, `DHAN_CLIENT_ID` / `DHAN_ACCESS_TOKEN`,
Zerodha uses the `rcstock\libs` session from `libs\login.bat zerodha-rax`. Details and options in `COMMANDS.md`.

## Adding another broker later
Write `providers/<broker>.py` implementing `list_instruments()` and `_get_daily_chunk()` (see `providers/base.py`),
register it in `get_provider()`, add a `<broker>_symbol` column to `indices.csv` if index names differ, then
`market map --provider <broker>`. Nothing else changes.

## Trying it without Kite
`PROVIDER=fake` and `OFFLINE=1` in `.env` generate test prices offline (`FAKE_BONUS=TCS:2026-10-14:2` simulates a 1:1 bonus).
