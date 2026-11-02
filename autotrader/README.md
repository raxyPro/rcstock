# autotrade — Breeze (ICICI Direct) auto-trading agent

Three separate parts, one strategy definition:

| Part | Where | Run with |
|---|---|---|
| **1. Strategy** | `strategies/` - intraday option strategies (`Strategy`) and candle strategies (`BarStrategy`) | (used by 2 and 3) |
| **2. Backtest** | `backtest/` - replays history through the strategy | `python run_backtest.py` |
| **3. Autotrade** | `core/`, `broker/` - sim / paper / live trading | `python run.py` |

The backtest and the live agent run the *same* `Strategy` and `Engine` classes. Only the
broker (historical candles vs. Breeze) and the clock (simulated vs. real) are swapped,
so a strategy that backtests is exactly the strategy that trades.

Strategy 1: **Nifty ATM short straddle**
- Sells the ATM call and the ATM put (1 lot each, nearest weekly expiry) at 09:20.
- Closes everything at 14:00.
- Closes earlier if the combined loss reaches 50% of the premium collected.

## Strategy files (start here)

Each strategy is one file in `strategies/defs/`. You write the strategy once, then:

```
python trader.py list                                   # all strategy files
python trader.py show      short_nifty_straddle         # check a file and print what it will do
python trader.py backtest  short_nifty_straddle         # backtest -> backtests/<run>/report.html
python trader.py autotrade short_nifty_straddle         # trade it (mode from the file, default paper)
python trader.py autotrade short_nifty_straddle --mode live
```

Python users can call the same two functions: `from trader import backtest, autotrade`.

| File | Strategy |
|---|---|
| `short_nifty_straddle.toml` | sell ATM Nifty straddle 10:00, out 14:00 or 40% stop-loss, nearest weekly expiry |
| `long_nifty_straddle.toml` | buy ATM Nifty straddle at the open, out at the close, 40% stop / 60% target |
| `nifty_ma_cross_15m.toml` | 15m SMA 20/50 cross on Nifty, long and short, executed in Nifty futures |
| `example_weekly_short_straddle.toml` | positional example: weekly open to weekly close, hedged |

To make a new strategy, copy a file, edit it and run `trader.py show` on it. The sections are:

- **`[strategy]`:**
  - `name` and `description`
  - `type`: `short straddle`, `long straddle` or `ma cross`
  - `instrument`: a list, for example `["NIFTY", "BANKNIFTY"]`
  - `style`: `intraday` or `positional`
- **`[entry]`:** `when` is one of `daily 10:00`, `daily open`, `weekly open` or `weekly 10:00`. `late_minutes` sets how late it may still enter.
- **`[exit]`:**
  - `when`: `daily 14:00`, `daily close`, `weekly close` or `expiry close`
  - `stop_loss_pct`, `sl_mode` (`combined` or `per_leg`), `target_pct` and `max_loss_rs`
- **`[position]`:** `lots`, `expiry` (`nearest`, `next` or `after_exit`), `hedge_distance` and an optional `lot_size`.
- **`[signal]`:** ma cross only. `timeframe`, `fast`, `slow`, `ma_type` and `allow_short`.
- **`[backtest]`:**
  - `months` (or `from` / `to`), `slippage_pct`, `cost_profile` and `fill`
  - an optional `csv` file for your own data
  - an optional `[backtest.sweep]` that tries several values in one run
- **`[live]`:** `mode` (`sim`, `paper` or `live`), `poll_seconds`, and `holidays` (an optional list of NSE holidays).

**Rules:**
- **Market times:** `open` means market open + 15 min (09:30), and `close` means market close − 15 min (15:15).
- **Intraday:** entry and exit must both be `daily`.
- **Positional:** exits `weekly close` or `expiry close` and is carried overnight. Run `autotrade` each trading day, for example from Task Scheduler. The saved state lets it pick up the open position.
- **Expiry:** found by checking the real option chain, so holiday-shifted and monthly-only expiries (BANKNIFTY) are handled.
- **Lot sizes:** set in `strategies/spec.py` (NIFTY 65, BANKNIFTY 30, FINNIFTY 60). **Verify them on NSE**, or set `lot_size` in the file.
- **MA cross:** signals come from Nifty **index** candles, both in the backtest and live. Live orders go to the nearest-month **future**:
  - On expiry day, new trades open in the next month's contract.
  - A position held in an expiring contract is rolled to the next month at 15:00 on expiry day.
  - The position and the last candle are saved in a state file, so a restart resumes them.
- **Live use of the MA cross:** keep the window open all session. It warms up from Breeze history at start.

## Layout

```
autotrader/
  trader.py               strategy files: backtest() / autotrade()  <- main entry point
  strategies/defs/*.toml  the strategy files
  strategies/spec.py      strategy-file loader + validation, instrument table
  strategies/option_straddle.py  short/long straddle, intraday/positional, from a file
  core/bar_live.py        live/paper engine for candle strategies (futures execution)
  run.py                  original settings.py-driven straddle (still works)
  run_backtest.py         backtest entry point (last N months, --set / --sweep)
  backtest/
    data.py               Breeze 1-min history (disk-cached) + synthetic test data
    hist_broker.py        broker that quotes/fills from history at the simulated time
    runner.py             runs each day through the live Engine + Strategy
    costs.py              brokerage / STT / exchange / GST / stamp estimate
    report.py             metrics, CSVs, sweep table
    bars.py               15m/60m/1d candles: Breeze (cached), your CSV, synthetic
    bar_engine.py         candle backtest engine (next-open fills, charges, buy & hold)
    bar_report.py         candle-strategy metrics and outputs
    html_report.py        self-contained report.html / index.html
  settings.py             every tunable: times, SL, lots, risk caps
  broker/
    base.py               Broker interface + Contract/Fill
    breeze_broker.py      ICICI Breeze implementation
    paper_broker.py       real quotes, simulated fills
    sim_market.py         offline fake market for testing
  strategies/
    short_straddle.py     the strategy (entry plan + exit rules)
  core/
    engine.py             lifecycle, order handling, risk checks, journal
    position.py           position model + crash-safe daily state file
    clock.py              real clock / simulated clock
  state/<mode>/           one JSON per day (what is open right now)
  logs/                   daily log + trades.csv journal
```

## Setup

```
pip install breeze-connect
```

The Breeze session token changes every day. Each morning, log in at:

`https://api.icicidirect.com/apiuser/login?api_key=<YOUR_API_KEY>`

and copy the `apisession` value from the redirect URL. Then set the environment variables in the same Command Prompt:

```
set BREEZE_API_KEY=xxxx
set BREEZE_API_SECRET=xxxx
set BREEZE_SESSION_TOKEN=xxxx
```

## Running

| Command | What happens |
|---|---|
| `python run.py --mode sim` | Offline fake day. Runs in seconds. No Breeze needed. |
| `python run.py --mode sim --drift 3` | Fake trending day. Shows the stop-loss firing. |
| `python run.py --mode paper` | Real Breeze quotes, simulated fills. **No orders are sent.** |
| `python run.py --mode live` | Real orders. Prints the setup and asks you to type `LIVE`. |

Start it any time before 09:20 and leave it running. It waits for the entry time.

If you start it more than 30 minutes after 09:20, it skips the day. You can change that window with `LATE_ENTRY_MINUTES`.

## Exit rules (in priority order, checked every 5 s)

1. **Kill switch.** Create a file named `STOP` next to `run.py`. The agent closes everything and exits. Delete the file before the next run.
2. **Max loss cap.** If MTM loss reaches `MAX_LOSS_RS`, everything is closed. This is a rupee backstop on top of the % stop.
3. **Stale quotes.** If quotes fail for 120 s while a position is open, everything is closed.
4. **Time exit** at `EXIT_TIME` (14:00).
5. **Stop-loss**, depending on `SL_MODE`:
   - `combined` (default): close both legs when total loss ≥ `SL_PCT`% of net credit.
   - `per_leg`: close a leg when its premium is `SL_PCT`% above its entry. The other leg stays open until its own stop or 14:00.

## Safety behaviour

- **Hedges go in first.** With `HEDGE_WINGS = True`, the wings are bought before anything is sold. On exit, shorts are closed before the wings are sold.
- **All-or-nothing entry.** If any leg is rejected (for example on margin), the legs that did fill are closed immediately.
- **Restart-safe.** State is saved after every fill. If the script crashes or the PC restarts, rerun it. It picks up the open position and keeps monitoring. It never enters twice in one day.
- **Exits don't give up.** A failed exit is retried 5 times and logged as CRITICAL. After that it is retried again on every poll.
- **Order type.** Market orders are converted by the Breeze SDK into aggressive limit orders. An order not filled within 30 s is cancelled and treated as failed.

## Before going live

1. **Lot size.** Check `LOT_SIZE` against the current NSE Nifty lot size.
2. **SEBI retail algo rules.** API orders now need a static IP registered with your broker, among other requirements. Confirm your ICICI API setup is compliant first.
3. **Paper first.** Run `--mode paper` for several days. Compare the logged entry and exit prices against what the market actually did.
4. **Slippage.** The stop is checked by polling every 5 s, so in a fast move the exit can come well past 50%. `MAX_LOSS_RS` is the backstop.

## Scheduling (Windows Task Scheduler)

Create a daily weekday task at 09:00 that runs a `.bat` file like this:

```
cd /d C:\Users\Hp\Dropbox\AppDev\rcstock\Agent\autotrade
set BREEZE_API_KEY=...
set BREEZE_API_SECRET=...
set BREEZE_SESSION_TOKEN=...   (must be refreshed daily)
python run.py --mode paper
```

## Backtesting

```
python run_backtest.py --months 6                       # last 6 months, settings.py parameters
python run_backtest.py --months 3 --set SL_PCT=40 --set EXIT_TIME=15:00
python run_backtest.py --months 6 --sweep SL_PCT=30,50,70 --sweep SL_MODE=combined,per_leg
python run_backtest.py --from 2026-04-01 --to 2026-09-30
python run_backtest.py --months 2 --source synthetic    # offline check, no Breeze needed
```

- **Parameters:** any setting in `settings.py` can be overridden with `--set KEY=VALUE`. `--sweep KEY=V1,V2` tries every combination and ranks them.
- **Data:** 1-minute candles from Breeze `get_historical_data_v2`. Each day needs 3 calls: spot, ATM CE and ATM PE. Six months is about 375 calls, within ICICI's 5,000 a day.
- **Cache:** downloaded data is kept in `%LOCALAPPDATA%\autotrade\history`, so reruns and sweeps cost no API calls.
- **Running out of budget:** if a run stops on the API budget or a data error, it says so and writes a partial report. Run the same command again later and it continues from the cache.
- **Run in a quiet window:** backtests use the same API allowance as live trading, so don't run one while the agent is trading.
- **Output** goes to `backtests/<timestamp>_<strategy>/`:
  - `summary.txt`: net P&L after charges, win rate, profit factor, max drawdown, losing streak, worst intraday MTM, exit reasons and monthly P&L
  - `trades.csv`: one row per day
  - `fills.csv`: every simulated fill
  - `sweep.csv`: when sweeping
  - `backtest.log`: the full engine log

**What it assumes:**
- **Exit checks:** exits are checked once per 1-minute candle, at its close. Live polls every 10 s, so live stops can trigger a little earlier or later.
- **No look-ahead:** at time t only candles that have already closed are used.
- **Slippage:** fills are at the candle close, plus or minus `PAPER_SLIPPAGE_PCT` (default 0.5%).
- **Lot size:** the current `LOT_SIZE` is used for every day. Results read as "1 lot today", not historical lot sizes.
- **Charges:** estimated from `BACKTEST_CHARGES`. Check them against a contract note.
- **Expiry weekday:** follows `EXPIRY_SCHEDULE` (Thursday, then Tuesday from 1 Sep 2025). Holiday-shifted expiries are detected from the data.
- **Holidays:** a weekday with no spot data is treated as a holiday and skipped.

## HTML reports

Every backtest run writes **`report.html`** in its output folder. It opens in any browser, works offline and has no dependencies. It contains:
- **Summary tiles:** P&L, win rate, profit factor, drawdown and more.
- **Equity curve:** for candle strategies, with buy & hold of the same quantity for comparison. Hover to read values.
- **Monthly net P&L bars**
- **Every trade:** a sortable table you can search or filter to winners or losers. Straddle runs also list every fill.

Sweeps and multi-timeframe runs also write **`index.html`** in the run folder: a sortable comparison of all runs with an `open` link to each run's full report. Its path is printed at the end of every run.

## Candle strategies (SMA crossover)

Candle-based strategies trade on completed 15m / 60m / daily candles and can hold positions
across days. They live in `strategies/` as `BarStrategy` subclasses and run on
`backtest/bar_engine.py`, which is separate from the intraday option engine.

`sma_cross`: buy `QTY` on a bullish 20/50 cross and exit on the bearish cross. Long-only by default.

```
python run_backtest.py --strategy sma_cross --months 12 --timeframe 1d
python run_backtest.py --strategy sma_cross --months 12 --timeframe 15m,60m,1d        # side-by-side
python run_backtest.py --strategy sma_cross --months 24 --timeframe 60m --sweep FAST=10,20 --sweep SLOW=50,100
python run_backtest.py --strategy sma_cross --months 12 --set MA_TYPE=ema --set ALLOW_SHORT=true
python run_backtest.py --strategy sma_cross --timeframe 1d --csv my_nifty_daily.csv     # your own data
```

| Parameter | Default | Meaning |
|---|---|---|
| `TIMEFRAME` | `1d` | `15m`, `60m` or `1d` (also `5m`, `30m`) |
| `FAST` / `SLOW` | 20 / 50 | moving-average lengths, in candles |
| `MA_TYPE` | `sma` | `sma` or `ema` |
| `QTY` | 65 | 1 Nifty lot |
| `ALLOW_SHORT` | false | true = go short on a bearish cross instead of going flat |
| `ENTER_ON_START` | false | true = take the existing trend on day one instead of waiting for a cross |
| `FILL` | `next_open` | signal on the candle close, fill at the next candle's open (`close` = fill at the signal close) |
| `SLIPPAGE_PCT` | 0.01 | per fill |
| `COST_PROFILE` | `futures` | `futures`, `equity_delivery`, `equity_intraday` or `none` |
| `SQUARE_OFF_EOD` | false | intraday timeframes: close at the day's last candle |

- **Prices:** backtests use **Nifty index** prices × `QTY` with futures-style charges, so a trade reads as 1 Nifty futures lot. Futures basis and the monthly rollover are not modelled.
- **Candles:** 15m and 60m candles are built from Breeze 5-minute data on NSE session boundaries (09:15, 10:15 … 15:15). Daily candles use Breeze's 1-day data.
- **Warm-up:** extra candles before the start date are downloaded automatically, so the averages are valid from day one.
- **Cost:** about one API call per 10 days of intraday data, and one per year of daily data. Downloads are cached, and the 15m and 60m timeframes share the same 5-minute download.
- **Output:**
  - `summary.txt`: P&L after charges, win rate, profit factor, max drawdown, time in market, and **buy & hold with the same quantity** for comparison
  - `trades.csv`
  - `equity.csv`
  - `sweep.csv`: when comparing settings

## Adding a strategy

1. Subclass `strategies.base.Strategy` and implement:
   - `plan_entry()`: returns a list of `LegPlan`.
   - `check_exit()`: returns an `ExitSignal` or `None`.
2. Register it in `strategies/__init__.py`.
3. Backtest it with `python run_backtest.py --strategy <name>`, then trade it with `python run.py --strategy <name>`.

The engine handles orders, state, risk caps and the journal.
