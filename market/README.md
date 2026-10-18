# rcstock market — data → dashboard system (stage 1: cash database)

Broker-independent daily price database for **Nifty 500 + Nifty 50 + all NSE sectoral indices**,
8 years of daily candles, **weekly and monthly bars**, **SMA + RSI(14)** and **19 candlestick patterns** on all three timeframes. Zerodha Kite is the first provider.

## One-time setup (Windows)
1. `python -m pip install -r requirements.txt`
2. In MySQL as root run `db\setup_user.sql` (first replace `CHANGE_ME` with raxst's password).
   Skip if database `rcstock` and user `raxst` already exist.
3. Copy `.env.example` to `.env` and fill `DB_PASS`, `KITE_API_KEY`, `KITE_API_SECRET`
   (from developers.kite.trade → your app; the paid Connect plan is needed for historical data).
4. `market init-db`
5. `market login` → log in to Zerodha, paste the redirect URL it asks for.
6. `market all` → loads index members, maps them to Kite, backfills 8 years, builds bars, indicators and patterns.
   First run ≈ 550 securities × 2 requests ≈ 7–10 minutes.
7. `market status` → check nothing is missing.

## Daily / weekly routine
| When | Command |
|---|---|
| Every trading day after 15:45 | `market login` then `market all` |
| Once a week (e.g. Saturday) | `market daily --full` (re-downloads all history — safety net) |

`all` = universe → map → daily → bars. `market bars` builds bars, indicators and patterns on its own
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
| `v_universe`, `v_daily_ind`, `v_weekly_ind`, `v_monthly_ind`, `v_candle_patterns` | dashboard-ready views (price + indicators + % vs each SMA) |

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
- **Universe**: Nifty 500, Nifty 50 or any sector - click a sector tile or use the drop-down.
- **Stock page**: click a symbol for a 1-year chart (close, 50/200 DMA, RSI) and daily / weekly / monthly trend.
- Sectors without an index price from Kite show the average move of their members.

`market web --port 9000` uses another port. The pages live in `web\` (`lib.php` has all the queries).

## Database reference for front-end work
`market dumpdb` writes `dumpdb.md`: every table and view with columns, keys, row counts, value lists,
sample rows, relationships and ready-to-use SQL recipes (gainers/losers, sector performance, patterns,
chart data). Re-run it after schema changes. Options: `--out file.md`, `--rows 5`.

## Adding another broker later
Write `providers/<broker>.py` implementing `list_instruments()` and `_get_daily_chunk()` (see `providers/base.py`),
register it in `get_provider()`, add a `<broker>_symbol` column to `indices.csv` if index names differ, then
`market map --provider <broker>`. Nothing else changes.

## Trying it without Kite
`PROVIDER=fake` and `OFFLINE=1` in `.env` generate test prices offline (`FAKE_BONUS=TCS:2026-10-14:2` simulates a 1:1 bonus).
