# rcstock market: features

What the system does today. Commands are in `COMMANDS.md`, setup in `README.md`.
Updated with every enhancement - the change log is at the end.

## 1. Data

**Broker-independent design**
- Our own `security_id` everywhere; broker ids live only in `security_map`. Changing broker = a new provider
  file + a new `market map`, nothing else.
- Providers: Zerodha Kite Connect (live) through the shared broker library `rcstock\libs\srvZerodha.py`
  (keys, login and session in libs; log in with `libs\login.bat zerodha-rax`, market has no login command), `fake` (offline test data,
  can simulate a bonus).

**Universe** (what gets loaded, analysed and scanned)
- Index members from niftyindices.com: Nifty 50, Nifty 500, Midcap 50 / 100 / 150, Smallcap 50 / 100 / 250,
  Microcap 250 and all NSE sectoral and thematic indices (43 indices, list in `universe\indices.csv`).
- Plus every stock in an active watchlist (see 4), and the indices' own price series.
- Member lists refreshed weekly (`UNIVERSE_REFRESH_DAYS`), cached in `data\index_csv\`; a hand-saved file works
  too. If NSE blocks downloads (e.g. VPN on) the saved lists are used.
- Members that leave an index keep their history (`valid_from` / `valid_to`).

**Every listed stock** (`market master`, table `listing`)
- NSE main board, NSE SME (Emerge) and BSE lists, refreshed daily, with ISIN and NSE listing date.
- One company = one stock: dual-listed companies use their NSE prices (matched by ISIN); BSE-only companies are
  priced from Kite's BSE feed. A BSE-only stock that later lists on NSE switches over automatically.
- If bseindia.com refuses, Kite's BSE instrument list is used instead.

**F&O stocks** (`market master`, table `fno_stock`)
- Every stock with futures & options on NSE and its lot size, from Kite's F&O contract list (NSE's
  `fo_mktlots.csv` as fallback), refreshed daily. Index underlyings (NIFTY, BANKNIFTY ...) are left out.

**Prices**
- 8 years of daily candles (`HISTORY_YEARS`), split and bonus adjusted.
- Daily update re-checks the last 15 days; a price change > 0.5% means a split / bonus / correction: logged in
  `corp_action` and that stock's full history is re-downloaded.
- Today's candle is stored only after 15:45; a weekly `market daily --full` re-downloads everything as a safety net.

## 2. Analytics

| Timeframe | Bars | SMA | RSI |
|---|---|---|---|
| Daily | `price_daily` | 20, 50, 100, 200 | 14 (Wilder) |
| Weekly (keyed by Monday) | `price_weekly` | 20, 50, 100 | 14 |
| Monthly (keyed by the 1st) | `price_monthly` | 20, 50 | 14 |

- The running week / month is flagged `is_partial`.
- 19 candlestick patterns on all three timeframes (doji family, hammer / hanging man, shooting star, marubozu,
  engulfing, harami, piercing / dark cloud, morning / evening star, three soldiers / crows), reversal patterns
  only after the matching trend.
- Incremental builds: only the last ~10 weeks are rewritten each day; a stock whose history was re-downloaded is
  rebuilt in full.

## 3. Deal scanners (`market scans`)

Evaluated **as of** any day - weekly / monthly bars are rebuilt from data up to that day only - and stored per
day, so past days can be scanned and compared (`--date`, `--from` / `--to`, `--only`).

| Priority | Scan | Rule |
|---|---|---|
| 1 | New highs | 3-month, 6-month, 12-month and all-time high |
| 2 | 50 SMA support | Low touches the 50 SMA, body above it, lower shadow >= body (daily, weekly, monthly) |
| 3 | RSI | **Strong bullish**: monthly and weekly RSI > 60 (last completed bars) and daily RSI < 40. **Daily RSI > 80** |
| 4 | 50 SMA alignment | Monthly and weekly close above the 50 SMA, daily close crosses above it |
| 5 | 50 SMA cross | Close crosses above the 50 SMA (daily, weekly, monthly) |
| 6 | Hammer | Lower shadow >= 2x body, upper shadow <= 15% of the range, not a doji, after a fall (close 1 bar ago < close 6 bars ago); either colour; daily, running weekly, running monthly |

## 4. Watchlists and search

- **Manual lists**: add / remove stocks from the dashboard or `market watch add IDEAS TCS,BSE:WPIL,505872`.
- **IPO lists**: every NSE stock listed in the last N years (`market watch ipo --years 3`, `--sme` adds SME
  listings), recalculated daily; stocks older than N years drop out.
- **My searches**: a stock found with the search box that isn't tracked yet is added automatically.
- **From the stock page**: add the stock to any of your lists or create a **new watchlist** on the spot, with a
  **remark** (why it is on the list); remarks can be added or edited later for every list the stock is in, and
  show under the stock on the Watchlists page.
- Every stock in a watchlist becomes part of the universe: prices, bars, indicators, patterns and scans.
- `market watch load` loads new stocks right away instead of waiting for the next daily run.

## 5. Dashboard (`market web`, PHP)

- **Market page**: pick any trading day (arrows step one session) and a period (1D, 1W, 1M, 3M, 1Y); breadth
  (advancing / declining, % above 50 / 200 DMA, pattern counts), market-cap and sector tiles coloured by the move,
  top gainers / losers with volume vs 20-day average, RSI, distance from the 200 DMA and candle patterns.
- **Universe menu** on Market, Scans and Reports: **All stocks** (every tracked stock: index members, watchlist
  stocks and BSE-only stocks), **F&O stocks**, any index, sector or watchlist.
- **Scans page**: any scanned day, stocks in more than one scan at the top, one table per priority with the
  variant matched and why. "In more than one scan" and priority 6 (long lower shadow) are folded to one line by
  default; click to show / hide, remembered in your browser (list in `FOLDED_PRIORITIES` in `scans.php`).
- **Watchlists page**: per list - 1D / 1M / 3M / 1Y change, since listing (IPO lists) or since added, distance
  from the 52-week high, RSI daily / weekly / monthly, above / below the 50 SMA per timeframe, recent scan hits;
  sort by any column, add / remove stocks, create and delete lists.
- **Stock page**: price and period changes (against the last close on or before each base day), chart with the
  main-board listing marked for stocks that traded earlier on NSE SME, trend by timeframe, recent patterns, scan hits, index and
  watchlist membership (add / remove), exchange and listing date.
- **Search** (`/` key): any NSE or BSE stock by symbol, name or BSE scrip code.
- **One-click copy** of any symbol; **candlestick chart** in a popup or on the stock page: Daily / Weekly /
  Monthly (keys D, W, M), 50 SMA by default with 20 / 100 / 200 one click away (remembered), volume and RSI 14
  (no candlestick-pattern markers on the candles); follows the page's as-of date.
- **Screener ↗** link in the chart popup and on the stock page: opens the stock's screener.in page in a new tab
  (NSE symbol; BSE scrip code for BSE-only stocks).

## 6. Reports (module: `web\reports\`)

A **Reports** page in the dashboard; every report is its own file in `web\reports\`, registered in
`web\reports\_registry.php`. Each report has a CSV download.

**Monthly performance** (`reports\monthly.php`) - long-straddle shortlist
- One row per stock, one heat-coloured cell per calendar month: the move from the previous month's close,
  either **close to close** or **biggest swing** (the month's high or low, whichever is further away).
- Summary per stock: completed months that moved ≥ the big-move threshold (5–20%, default 10%) with how many
  up / down, average move, biggest up and down month, and **next-month history**: the average move in the coming
  calendar month across all stored years and how often it was big.
- Universe menu (default *F&O stocks*) plus an *F&O stocks only* filter; 6 / 12 / 24 / 36 months; any end month;
  lot size shown; sort by any summary column. The running month is shown dashed and left out of the summary.

**Trades** (`reports\trades.php`)
- Every trade created in the journal, newest first: created date and time, stock, status (open / planned /
  closed / cancelled, with stop-loss / target-hit flags), entry, quantity, invested, stop loss, target, last price
  or exit, P&L (₹ and %), R, days held, why in and why out.
- Totals: trades by status, total / open / booked P&L, win rate, average win and loss, average days held.
- Filters: status, date range on created / entry / exit date, stock; CSV download.

**ATH candidates** (`reports\ath.php`)
- Stocks whose close is within 10% (choose 5 / 10 / 15 / 20%) of their all-time high (highest high stored up to the date).
- Columns: stock, close, % gain of each of the last 5 calendar months (the current month so far, dashed), 5-month gain,
  the all-time high and its date, and the distance from it. Closest to the high first; sort by 5-month gain or stock.
- Any universe (default all stocks) and any date; CSV download.

**Indices** (`reports\indices.php`)
- Every tracked index: the indices.csv ones (with member lists) and the price-only ones (see Universe): close,
  1D / 1W / 1M / 3M / 1Y return, distance from the 50 and 200 day SMA, RSI 14, distance from the 52-week high / low.
- Show all / NSE / BSE / with member lists / price only; any date; sort by any column; CSV; click for the chart page.

**50 SMA distance** (`reports\sma_dist.php`)
- Distance of the close from its 50 SMA in % ((close - SMA) / SMA), now and its peaks: highest above and lowest below,
  each with its date - daily over 3 months, weekly over 6 months, monthly over 24 months.
- Weekly / monthly use the running week / month as of the date (SMA = 49 completed closes + the close on the date).
- Any universe and date; sort by any "Now" column (click again to reverse); CSV download.

**50 SMA cross trades** (`reports\sma50.php`, calculation in `reports\sma50_lib.php`) - how to catch the big run
- Pick one stock (type-ahead of tracked stocks, or **50 SMA trades** on a stock page). Rule: buy on the close that
  crosses above the 50 SMA, sell on the first close back below it; done on the daily, weekly and monthly charts.
- Per timeframe: the **top trade** (dates, prices, length, best point, deepest dip, entry conditions), win rate,
  average trade, average win / loss, average and longest hold, all trades compounded vs buy & hold.
- **How the big winners started**: the top quarter of trades vs the rest, compared on the cross bar: RSI 14,
  % above the SMA, SMA rising, volume vs 20 bars, weekly / monthly close above its own 50 SMA (last completed bar,
  no look-ahead), earlier crosses in 20 bars (choppiness). Plain-language pointers where they differ.
- Every trade listed (newest or best first); the open trade is marked **running** and valued at the last close.
- Results are **saved by data date** (tables `sma_cross_run`, `sma_cross_trade`): opening a stock shows the saved
  result, calculating only when there is none for the latest prices. **Refresh** recalculates; a menu shows earlier
  saved dates. CSV download of all trades.

## 7. Notes and trade journal (module: `web\journal_lib.php`, `journal_act.php`, `journal.php`)

**Stock notes** - on every stock page: write dated notes (thesis, levels, results, news), edit or delete them.

**Trades** - the **Trade** button on a stock page (or **New trade** on the Journal page):
- amount to invest (default ₹1,00,000), buy date (default the next trading day), buy price (default: the **open** of that day, or of the next
  trading day), stop loss, target and why you are entering. Quantity = whole shares the amount buys.
- a future date waits as **planned** and opens at that day's open once its prices are loaded.
- stop loss must be below and target above the entry price.

**Journal page** (daily management):
- summary: open trades, invested, value now, open P&L, alerts; closed trades, booked P&L, win rate, average win
  and loss, average days held.
- open trades: entry, quantity, last close, P&L (₹ and %), R (profit in units of the initial risk), distance to
  stop loss and target, high / low since entry, days held; rows turn red / green and are flagged when a day's low
  touched the stop loss or a day's high touched the target (with the date).
- **Manage**: move the stop loss / target (logged with a note), add a daily note, **close** the trade with exit
  date, price (close of that day, the stop loss, the target or your own) and the reason; full history of every
  trade; cancel a planned trade; delete a mistaken one.
- closed trades with P&L, R, days held and both reasons.
- Long trades only; P&L ignores brokerage and taxes.

## 8. Operations

- **Daily run on one PC**: `libs\login.bat zerodha-rax` then `market all`.
- **Download on the server, process offline**: `market fetch` (download only) →
  `python tools\export_csv.py --since last` → copy the folder → `python tools\import_csv.py <folder>` →
  `market bars`, `market scans`.
- **CSV export / import** of the downloaded data only (Zerodha prices + stock / index lists + watchlists); the
  import creates missing tables, refuses to load into its own source, and never wipes history with a top-up.
- **Health and reference**: `market status` (what is loaded / missing / failed), `market dumpdb` (every table,
  column, sample rows and SQL recipes in `dumpdb.md`), `python tools\dbcheck.py` (step-by-step database
  troubleshooting with a saved report).
- **Database compatibility**: MySQL 8 and MariaDB 10.4+ (XAMPP); pure-Python MySQL driver by default
  (`DB_USE_PURE`), automatic collation fallback for MariaDB.
- Secrets only in `.env` (git-ignored).

## 9. Trades from all brokers (`market trades`)

- One table, `tradeall`, for trades from **ICICI Direct, Dhan and Zerodha**, all segments (equity, F&O; currency
  and commodity where the broker provides them).
- Sync by broker, segment and date range; positional or `--broker / --segment / --from / --to`.
- Re-sync is safe: new trades are inserted; existing trades only get their brokerage / tax columns refreshed,
  and a blank value never overwrites a stored one.
- Normalised columns across brokers: segment, exchange, underlying, EQ / FUT / CE / PE, expiry, strike, side,
  qty, price, value, product, charges split (brokerage, STT, exchange, SEBI, GST, stamp) and total; the raw
  broker row is kept in `raw_json`.
- Keys from environment variables (or `.env`). Zerodha history through the Console tradebook CSV (`--file`),
  since Kite's API only returns today's trades; Zerodha charges from Kite's contract-note calculator.
- One broker failing doesn't stop the others; every run is logged in `job_log`.

## Change log

**2026-11-21**
- **Price-only indices**: `market master` (so also `market fetch`) adds every NSE equity index on Kite that is not in
  indices.csv (about 88: India VIX, Nifty Next 50, Fin Nifty, Nifty 100 / 200, Midcap Select, factor and thematic
  indices ...) plus BSE SENSEX and BANKEX. Bond, Bharat Bond, leveraged / inverse, USD, dividend-point and ETF-NAV
  indices are skipped (rules in `agents\index_extra.py`). Prices, weekly / monthly bars, SMAs and RSI like any
  index; table `index_price`; part of the universe. Index mapping now matches within the index's own exchange.
- Report: **Indices** - all tracked indices with returns, SMA distance, RSI and 52-week high / low distance.
- `market master` now always runs the index step, even when the NSE / BSE stock lists cannot be refreshed.

**2026-11-11**
- Report: **50 SMA distance** - close vs 50 SMA now plus highest above / lowest below: daily 3 months,
  weekly 6 months, monthly 24 months, with dates.

**2026-11-02**
- Charts: candlestick-pattern markers (red / green arrows, grey dots) removed from the candles; patterns are
  still listed in the info line above the chart for the bar under the mouse.
- Scan priority 6 **Long lower shadow** replaced by **Hammer** (daily, weekly, monthly): Lower shadow >= 2x body, upper shadow <= 15% of the range, not a doji, after a fall (close 1 bar ago < close 6 bars ago); either colour; daily, running weekly, running monthly. Same rule
  as the HAMMER candle pattern on the charts. Old long-lower-shadow hits are deleted by the next `market scans`.

**2026-10-31 (report)**
- Report: **ATH candidates** - stocks within 10% of their all-time high with the last 5 monthly gains, the
  all-time high and the distance from it.

**2026-10-31 (scan)**
- Scan priority 7 (near all-time high) added and then removed again; the **ATH candidates** report replaces it.
  `market scans` deletes the stored hits of removed scans.

**2026-10-31**
- Zerodha now goes through the shared broker library `rcstock\libs\srvZerodha.py`; market's own Kite code,
  `KITE_*` keys, `.kite_token.json` and the `market login` command are removed. Log in only from the libs folder
  (`login.bat zerodha-rax`); that one Kite login serves market, `market trades` and the libs tools. Instrument lists are cached daily in `libs\.cache`.
  New settings `ZERODHA_PROFILE` (default `zerodha-rax`) and `RCSTOCK_LIBS` (default `..\libs`).

**2026-10-27**
- Report: **50 SMA cross trades** for one stock (daily / weekly / monthly), top trade, winners-vs-rest entry
  conditions, saved results by date with Refresh; link from the stock page.
- Charts: no more jumping / flicker when the mouse moves over a chart. The price line above the chart (date,
  O H L C, SMA, RSI, patterns) has a fixed height so it never pushes the chart, and it updates at most once per frame.

**2026-10-25**
- Report: **Trades** - every trade created in the journal with totals, filters and CSV.
- Journal: cancelled trades no longer show days held; open trades entered at a price for a day not loaded yet show
  no valuation until that day's prices arrive.

**2026-10-24**
- Scans page: "In more than one scan" and Long lower shadow folded by default, one click to show (remembered).
- Screener ↗ link (screener.in) in the chart popup and on the stock page.
- Trade form defaults: ₹1,00,000, the next trading day, cursor in "Why I am entering".
- Stock page watchlists: create a new watchlist while adding, a remark per stock and list, edit remarks;
  remarks shown on the Watchlists page.
- **Stock notes** and a **trade journal**: Trade button on the stock page, Journal page to manage open trades daily
  (P&L, stop-loss / target alerts, adjust, close with reason, history), closed-trade statistics.
- Phone layout: page menu wraps, no sideways scrolling on any page.
- Charts taller and closer to TradingView: the chart grows with the screen height (popup nearly full-screen),
  candles fill the price area, volume is a thin strip, RSI pane smaller.
- Thinly traded stocks (e.g. ex-SME stocks such as SHIVAUM): 1D / 1W / 1M / 3M / 1Y changes on the stock and
  Watchlists pages now compare with the last close on or before the base day instead of showing "–".
- Stocks with prices from before their NSE main-board listing (migrated from NSE SME): the stock page says
  "main board since ...; prices from ..." and the chart marks the main-board listing.

**2026-10-23**
- New **Reports** module (dashboard page, one file per report in `web\reports\`).
- Report: **Monthly performance** heatmap for long-straddle candidates, with F&O filter and CSV download.
- F&O stock list (`fno_stock`, with lot sizes) refreshed by `market master`; **F&O stocks** in the Universe menu;
  included in the CSV export.

**2026-10-22**
- `market trades`: sync trades from ICICI Direct, Dhan and Zerodha into the new `tradeall` table
  (`market init-db` creates it; the sync also creates it on first use). Zerodha Console tradebook import.

**2026-10-20**
- Universe menu: new **All stocks** choice at the top (Market and Scans pages).
- RSI scan (priority 3) changed to *strong bullish* (monthly > 60, weekly > 60, daily < 40) and a new
  *daily RSI > 80* variant.
- `market fetch` (download only) and `export_csv.py --since last` for the server → offline routine.
- `tools\dbcheck.py` database troubleshooter; pure-Python driver by default after the MySQL C extension crashed
  Python on Windows Server with XAMPP MariaDB; collation fallback for MariaDB 10.4.
- `tools\export_csv.py` / `tools\import_csv.py`: move the downloaded data to another database as CSV.
- Watchlists page: fixed a slow query that timed out on large IPO lists.

**2026-10-19**
- Watchlists (manual, IPO, My searches), dashboard search, Watchlists page, watchlists in the Universe menu.
- `market master`: NSE, NSE SME and BSE stock lists; BSE-only stocks supported.
- Added Nifty Midcap 50 / 100 / 150, Smallcap 50 / 100 / 250 and Microcap 250; market-cap tiles on the Market page.
- Index lists: weekly refresh with saved copies, polite downloading, stop after NSE refuses (VPN).

**2026-10-18**
- First build: database, Zerodha provider, 8-year backfill, daily update with split / bonus detection, weekly /
  monthly bars, SMA / RSI, candlestick patterns, six deal scanners (as of any day), PHP dashboard with Market,
  Scans and stock pages, one-click copy and candlestick charts, `market status`, `market dumpdb`, `COMMANDS.md`.
