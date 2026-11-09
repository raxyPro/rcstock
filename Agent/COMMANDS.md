# runag command reference

Run every job from the Agent folder (`C:\Users\Hp\Dropbox\AppDev\rcstock\Agent`):

```
runag list                 show all jobs
runag <job> [options]      run a job; any extra options are passed to the script
runag <job> --help         show that job's options
```

- The job name can also be typed as the script file name: `runag cash-fut-deals`, `runag cash_fut_deals`,
  `runag cash_fut_deals.py` and `runag deals\cash_fut_deals.py` all run the same job.
  An unknown name suggests the closest jobs.
- `runag 1` is the old alias for `runag eod`.
- Jobs that place live orders (`credit-spread`, `iron-condor`) ask you to type YES, or pass `--yes`.
- Every run is logged to `logs/run_agent.log` (time, job, return code, duration, arguments).
- Reports are written to `output/deals/` (deal scanners) and `output/backtest/` (backtests) as HTML + CSV,
  and the HTML opens in the browser unless you add `--no-open`.

---

## Daily routine

```
runag ic-token <apisession>          1. refresh ICICI Breeze login (once a day, needed by Breeze jobs)
python ..\libs\nse_fetch_missing.py 2. download missing NSE bhavcopies (last 10 days by default)
runag eod                            3. load them into MySQL and validate
runag cal-deals                      4. then any deal scanner / report
```

---

## ICICI Breeze login

| Command | What it does |
|---|---|
| `runag ic-token` | Opens the ICICI Breeze login page, then asks you to paste the `apisession` token |
| `runag ic-token 57353333` | Saves today's token to `libs/ic/ic.config` and checks the session works |
| `runag ic-token "<redirect URL>"` | A pasted URL containing `apisession=...` also works |
| `runag ic-token --ac icRay 1234` | The other account profile |

The token is valid for the day only. Breeze jobs (`fut-deals`, `ic-oc`, `live-feed`, `trade-sync`,
`bt-sma15` ...) stop with *"ICICI Breeze session has expired"* until it is refreshed.

---

## Market data (ingest)

| Job | What it does |
|---|---|
| `eod` | Load NSE CM/FO bhavcopy zips into `tblcm` / `tblfo`, then validate against the trading calendar |
| `trade-sync FROM TO` | Fetch ICICI + Dhan trade books into `ic_all_trade`, e.g. `runag trade-sync 2026-10-01 2026-10-14` |
| `dhan-eod` | Download Dhan daily candles, integrity report, upload to `tblcm` |
| `dhan-trades` | Pull the Dhan trade book to CSV |
| `ic-oc` | Fetch ICICI option chain (next 3 months) |
| `ic-intraday` | ICICI Breeze intraday candles for the Nifty 50 stocks + key indices into `stockdata.tblcm_min` (1, 5, 15, 30, 60, 240 min); delta with split/bonus check |
| `live-feed` | Live cash / option-chain feed from Breeze + Yahoo |
| `yahoo-sqlite` | Yahoo daily data to SQLite + price-move summary |
| `yahoo-db` | Yahoo data to MySQL |
| `bhav` | Save bhav / Yahoo history to disk |
| `fo-eod-calc` | F&O end-of-day calculations |
| `sort-downloads` | Sweep the Downloads folder, load FNO trade files, check bhav files |

**`runag eod`** — CM is checked from 01-Aug-2025, FO from 01-Jan-2026 (`FO_START` in `ingest/eod_nse.py`;
older FO is kept in archive files). One line per loaded day, then a validation summary:

```
NSE EOD ingest | CM from 01-Aug-2025, FO from 01-Jan-2026, to 20-Oct-2026
CM  1 day(s) to load
    20-Oct-2026     3,671 rows    1.4s
FO  up to date
Validation
  CM  complete   01-Aug-2025 .. 20-Oct-2026  (299 trading days)
  FO  complete   01-Jan-2026 .. 20-Oct-2026  (199 trading days)
```

Messages per day: `file not found - run python libs\nse_fetch_missing.py`, `skipped - listed in tblfiles but not in tblfo`,
`FAILED: <error>`, `(moved from Downloads)`. `set EOD_VERBOSE=1` before the run shows the old detailed log.

**After the NSE files, two more steps run:**
1. **Universe:** `market universe` refreshes the Nifty 50 and Nifty 500 member lists (`market\data\index_csv\`). A saved list younger than 7 days is reused, so on most days this only reads files.
2. **Yahoo:** `tblyahoo` is brought up to date for:
   - the **key indices**: NIFTY, BANKNIFTY, FINNIFTY, NIFTY500, INDIAVIX and the sector indices (`KEY_INDICES` in `ingest/eod_nse.py`)
   - **every current member** of the index lists in `YAHOO_INDEX_LISTS`, default `NIFTY50,NIFTY500` (it can be set in `Agent\.env`)
   - `EXTRA_SYMBOLS`

**How the Yahoo step works:**
- **Joining and leaving:** a stock that joins an index gets its full history the first time. One that leaves keeps its old rows and is no longer updated.
- **Batches:** downloads are grouped by each symbol's last stored day, 100 tickers per request.
- **Last day re-read:** the last stored day is fetched again, so a candle saved during market hours is corrected.
- **Names:** `BAJAJ-AUTO` is stored as `BAJAJ_AUTO`, as before.

```
Universe  NIFTY50 50 (list of 27-Oct-2026), NIFTY500 500 (list of 27-Oct-2026)  (2.1s)
Yahoo  514 symbols -> tblyahoo
     511 symbols  +1 day(s)  to 29-Oct-2026   NIFTY, BANKNIFTY, FINNIFTY, ... (+505)
       2 symbols  +2 day(s)  to 29-Oct-2026   TCS, M5
  513 updated, 0 already up to date, 1 failed  (8.4s)
```

`no data from Yahoo: X` lists the symbols Yahoo returned nothing for, usually a renamed ticker or one Yahoo does not carry.

Switches: `runag eod --yahoo-only` runs just the universe and Yahoo steps, `runag eod --no-yahoo` runs just the NSE files, and `--no-universe` skips the list refresh.

**`python libs\nse_fetch_missing.py [START END]`** (in `rcstock\libs` since 2-Nov-2026; not a runag job; `python nse_fetch_missing.py` in the Agent folder still works) — downloads NSE CM + FO UDiFF bhavcopies into
`OneDrive\Data\nseFiles\<year>\`. Default range: last 10 days. Example: `python libs\nse_fetch_missing.py 2026-10-15 2026-10-20`.
A 404 means a holiday or the file is not published yet.

**Special sessions (Diwali Muhurat Sunday, Budget-day Saturday ...):** both `runag eod` and `nse_fetch_missing.py`
first ask Yahoo whether NIFTY (^NSEI) traded on each of the last 10 days (5-minute candles with real price movement,
so Yahoo's holiday filler rows don't count). Any such day missing from the calendar is fetched / loaded / validated
like a normal trading day. If Yahoo can't be reached they print a note and use the normal calendar.
Helper: `libs\srv_tradedays.py` (`python libs\srv_tradedays.py` lists the days NIFTY traded).

---


**`runag ic-intraday`** - intraday candles from ICICI Breeze into `stockdata.tblcm_min` (needs `libs\login.bat ic-rax` the same day).

```
runag ic-intraday                        Nifty 50 stocks + indices: delta (first run = full history)
runag ic-intraday --sym RELIANCE,NIFTY   only these NSE codes
runag ic-intraday --full                 re-download the full history (with --sym: only those)
runag ic-intraday --max-calls 2000       stop after this many Breeze calls; the next run continues
runag ic-intraday --no-index             stocks only
```

- **Symbols:** the Nifty 50 stocks, read from `market\data\index_csv\NIFTY50.csv` (kept current by `market universe`),
  plus NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, NIFTYNXT50, SENSEX. Any NSE code works with `--sym`.
- **Table:** one row per candle with `src` (`ic` = ICICI; later `zd` Zerodha, `dh` Dhan), `nsecode`, `iccode`, `exch`,
  `tf` (candle minutes: 1 5 15 30 60 240), `ts` (candle start), `opn hgh low cls vol`. Key: src + nsecode + tf + ts.
- **History** (settings at the top of `ingest\ic_intraday.py`): 1-minute 3 months; 5, 15, 30, 60, 240 minutes 6 months.
  1- and 5-minute are downloaded; 15/30/60/240 are built from 5-minute, anchored at 09:15 (240 = 09:15-13:15, 13:15-15:30).
- **Delta:** each run re-fetches from the last stored day, so a part-day from a run during market hours is completed.
- **Split / bonus check:** Breeze daily candles for the last 2 days; a close move over 15% up or down vs the
  previous day deletes that symbol's candles and downloads its full history again.
- **Breeze limits:** ~5,000 calls a day. The first load is ~60 calls per symbol (~3,400 for the 56 symbols, about one
  day); it stops at `--max-calls` (default 4800) or when Breeze refuses, and the next run continues. Daily delta ~3 calls per symbol.
- ICICI codes are looked up once and cached in `Agent\data\ic_codes.csv`; fix a wrong one with `IC_CODE_OVERRIDES`
  at the top of the script.

## Deal scanners (`deals/`)

All read `tblfo` (and `tblcm` where noted) for the **latest trading day** and the **next futures expiries**,
unless you pass a date or expiry. Expiries can be `YYYY-MM-DD` or a month name (`OCT`, `November`).
Common options: `--date YYYY-MM-DD`, `--sym NIFTY,RELIANCE`, `--top N`, `--no-open`.

| Job | What it finds |
|---|---|
| `cal-deals` | Calendar spreads (same strike): NIFTY weekly + monthly first, then all symbols monthly |
| `sym-deals` | Calendar spreads for one symbol, with 5-day cash trend and futures term structure |
| `diagonal-deals` | ATM same-strike spreads across all symbols, gated on OI/volume/premium/debit; also saves to `rctemp.fo_deals_spread` |
| `cash-fut-deals` | Buy cash + sell future (basis / cash-carry) deals |
| `opt-deals` | Option SELL deals (highest premium per day, n% OTM) and BUY deals (cheapest near spot) |
| `fut-opt-deals` | Future hedged with a bought option: BUY fut + PE, SELL fut + CE, ranked by cheapest hedge |
| `straddle-deals` | Long straddles (buy ATM CE + PE): top 10 cheapest, top 10 costliest, index straddles, and the ATM straddle for every F&O stock |
| `fut-deals` | Not a ranking: downloads ICICI live option chains to `temp/ic/` |

### cal-deals
```
runag cal-deals                              NIFTY weekly + monthly calendars, then all symbols (monthly)
runag cal-deals --date 2026-10-16
runag cal-deals --cexp OCT --nexp NOV        expiries for the all-symbols part
runag cal-deals --sym NIFTY,RELIANCE --top 20
runag cal-deals --max-money 2 --min-oi 500 --min-near 0.05
runag cal-deals --index-only                 just the NIFTY section
runag cal-deals --index NIFTY,BANKNIFTY      index section for these (BANKNIFTY: monthly only)
runag cal-deals --index none                 skip the index section
runag cal-deals --index-money 1.5            index strikes within ±1.5% of spot (default 2)
```
Report, in this order:
1. **NIFTY calendars**, calls and puts for each pair:
   - **Weekly:** sell this week's expiry, buy next week's.
   - **Weekly → monthly:** sell this week's expiry, buy the monthly. Shown only when this week is not the monthly expiry.
   - **Monthly:** sell this month's expiry, buy next month's.
2. **All symbols, monthly:** top call and put calendars, plus the best per symbol.

Options:
- `--cexp` / `--nexp`: near and far expiry (all-symbols part)
- `--min-oi`: minimum OI on each leg (100)
- `--max-money`: strike within ±% of spot (3)
- `--index-money`: strike window for the index section (2)
- `--min-near`: minimum near premium (0.05)

Files: `cal_deals_<date>.html`, `cal_deals_<date>.csv` (all symbols) and `cal_deals_index_<date>.csv` (NIFTY rows, with `pair`, `near_exp` and `far_exp` columns).

### sym-deals
```
runag sym-deals HAL
runag sym-deals HAL --date 2026-10-16
runag sym-deals NIFTY --cexp NOV --nexp DEC
runag sym-deals RELIANCE --strikes 8
runag sym-deals HAL 2026-10-16 OCT NOV        (positional form: SYMBOL DATE CEXP NEXP)
```
Options: `--strikes` strikes nearest spot per side (5), `--days` cash-trend lookback (5). Default symbol NIFTY.

### diagonal-deals
```
runag diagonal-deals
runag diagonal-deals --as-of 2026-10-16
runag diagonal-deals --short-expiry OCT --long-expiry NOV
runag diagonal-deals --sym NIFTY
runag diagonal-deals --min-oi 1000 --min-vol 200 --min-prem 20 --max-debit 75     (index / large cap)
runag diagonal-deals --min-oi 200 --min-vol 25 --min-prem 5 --max-debit 90        (stocks, relaxed)
runag diagonal-deals --no-db
```
Defaults: `--min-oi 500`, `--min-vol 50`, `--min-prem 5`, `--max-debit 90` (% of short premium).
Report shows top CE/PE spreads, rejection reasons and all included spreads. `--no-db` skips the table write.

### cash-fut-deals
```
runag cash-fut-deals
runag cash-fut-deals --expdt NOV
runag cash-fut-deals --date 2026-10-16 --min-ann 8
runag cash-fut-deals --sym RELIANCE,TCS
```
Defaults: nearest expiry at least `--min-days 3` away, `--min-oi 100`, `--min-spread 0.25` (% of spot),
`--min-ann 0` (annualised %), `--top 20`.

### opt-deals
```
runag opt-deals                                  sell >= 5% OTM, buy within 2% of spot
runag opt-deals --expdt NOV --sell 20 --buy 5    (--sell / --buy = --sell-pct / --buy-pct)
runag opt-deals --sell-rank lot                  rank sells by Rs per day per lot
runag opt-deals --buy-rank lot                   rank buys by cost per lot
runag opt-deals --sym NIFTY,BANKNIFTY --min-oi 1000
```
SELL: per symbol the richest strike at least n% OTM (CE above / PE below spot), ranked by premium per day
(% of spot by default). BUY: per symbol the cheapest strike within n% of spot, ranked by premium % of spot.
Other options: `--min-oi` (100), `--min-vol` (1), `--min-prem` (0.5), `--min-days` (3).

### fut-opt-deals
```
runag fut-opt-deals
runag fut-opt-deals --expdt NOV
runag fut-opt-deals --rank premium        rank by smallest option premium instead of smallest max loss
runag fut-opt-deals --allow-itm           also consider in-the-money hedges
runag fut-opt-deals --range 2 --min-oi 500 --top 20
```
BUY = buy future + buy PE, max loss/unit = future − strike + PE. SELL = sell future + buy CE,
max loss/unit = strike − future + CE. By default PE strikes are at/below and CE at/above the future.
Columns include hedge cost %, max loss per lot, breakeven, move to profit % and the comparison with
just buying the same-strike option.

### straddle-deals
```
runag straddle-deals                         nearest expiry at least 3 days away
runag straddle-deals --expdt NOV             another expiry
runag straddle-deals --rank iv               cheapest by approx implied volatility
runag straddle-deals --rank lot              cheapest by cost per lot
runag straddle-deals --with-index --top 20   rank indices together with stocks
runag straddle-deals --min-oi 500 --min-vol 50
```
Per symbol the ATM strike is the one nearest spot that has both a CE and a PE. Report: top N cheapest and
top N costliest stock straddles (default by cost as % of spot, only legs with OI >= `--min-oi` and volume >= `--min-vol`),
index straddles in their own table, then the ATM straddle for every F&O stock (with a Liquid column).
Columns: CE, PE, straddle, cost % of spot, cost per lot, lower / upper breakeven, move down / up % to
break even, approx IV % (straddle / (0.8 × spot × √(days/365))), decay per day per lot, min OI / volume.

### fut-deals (ICICI option-chain download)
```
runag fut-deals                         Bank Nifty + stock list (default)
runag fut-deals --nifty                 Nifty futures + option chains (3 months + 2 quarterlies)
runag fut-deals --open-pos              ICICI open positions CSV
runag fut-deals --stocks --syms RELIND,TCS
runag fut-deals --all --months 2
```
Needs a fresh Breeze token (`runag ic-token`). Symbols are ICICI codes (RELIND, HDFBAN, CNXBAN ...).

---

## Backtests (`backtest/`)

| Job | What it does |
|---|---|
| `bt-sma15` | Nifty candle / SMA crossover, long and short, any timeframe, Breeze data, HTML report |
| `bt-straddle` | Nifty straddle backtest grid |
| `bt-nifty` | Nifty straddle backtest (nse_fo.db) |
| `bt-sma50` | 50-SMA strategy backtest |
| `bt-m100` | M100 history backtest |
| `bt-sip` | SIP backtest (see `--help`) |
| `bt-csp` | Cash-secured put backtest to Excel |

### bt-sma15
Bullish cross (candle closes above the SMA after closing at/below it) → close any short and go long
at that candle's close; bearish cross → close any long and go short. The last open position is marked
to the final close. Data: NIFTY 50 index from ICICI Breeze (needs `runag ic-token` the first time each day;
candles are cached in `output/backtest/` and reused).

```
runag bt-sma15                                 15m candles, SMA50, from 01-Jul-2026 to today, qty 65
runag bt-sma15 --tf 1h                         timeframe: 5m 15m 30m 1h 4h 1d
runag bt-sma15 --start 2026-08-01              start date (also --end)
runag bt-sma15 01-Aug-26 30-Sep-26 --tf 1h     dates without the flag; 2026-08-01, 01-08-2026, 01-Aug-26 all work
runag bt-sma15 --sma 20 --qty 130
runag bt-sma15 --rsi                           long only if RSI(14) > 50, short only if RSI(14) < 50
runag bt-sma15 --rsi 9 --rsi-level 55
runag bt-sma15 --cost 40                       Rs per order deducted (brokerage + taxes)
runag bt-sma15 --refresh                       download candles again instead of using the cache
```

With `--rsi`, a cross still closes the opposite position; if RSI blocks the new entry the strategy stays flat
until the next cross. Intraday candles are built from 5-minute data anchored at 09:15 (1h = 09:15-10:15 ...,
4h = 09:15-13:15 and 13:15-15:30). Prices are the index, not futures (no rollover or futures premium).

Report (`output/backtest/nifty_sma_<tf>_sma<n>[_rsi<n>]_<start>_<end>.html`): net P&L, points, win rate,
average win/loss, max drawdown, long vs short P&L, cumulative P&L chart, **monthly table with long-only,
short-only and total trades and P&L**, and every trade. The console prints the same summary and monthly table.

---

## Scanners & reports (`scanners/`, `review/`)

| Job | What it does |
|---|---|
| `oc-report` | Option chain CSV with OI ranks |
| `smart-money` | Nifty smart-money option-chain report |
| `eod-screens` | ATH, monthly gains, 20-SMA crossover screens |
| `one-stock` | Cash / futures / option-chain analysis for one symbol |
| `ic-spreads` | Live option chain to spread ideas |
| `fo-trade-check` | Check a trade against the latest F&O close |
| `nifty-report` | Nifty JSON to HTML report |
| `trade-review` | Trade + position P&L HTML report |
| `option-review` | Option strategy P&L review (needs agent_op_fetch) |

---

## Trading (places live orders)

| Job | What it does |
|---|---|
| `day-agent` | Scheduled day tasks (arg `dd:mm:yyyy:hh:mm` to simulate a time) |
| `credit-spread` | Opening-range credit spread bot **[PLACES ORDERS]** — asks for YES or `--yes` |
| `iron-condor` | Place an iron condor from a JSON definition **[PLACES ORDERS]** — asks for YES or `--yes` |

---

## Web apps & tools

| Job | What it does |
|---|---|
| `web-oc` | Option chain / EOD viewer (Flask) |
| `web-bt` | Backtest results viewer (Flask) |
| `web-runner` | Day-task file viewer (Flask) |
| `ic-token` | Refresh the daily ICICI Breeze session token (see top) |
| `zip-apps` | Zip each Flask app folder (see `--help`) |
