# autotrade — Breeze (ICICI Direct) auto-trading agent

Strategy 1: **Nifty ATM short straddle**
- Sells the ATM call and the ATM put (1 lot each, nearest weekly expiry) at 09:20.
- Closes everything at 14:00.
- Closes earlier if the combined loss reaches 50% of the premium collected.

## Layout

```
autotrade/
  run.py                  entry point (sim / paper / live)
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

## Adding a strategy

1. Subclass `strategies.base.Strategy` and implement:
   - `plan_entry()`: returns a list of `LegPlan`.
   - `check_exit()`: returns an `ExitSignal` or `None`.
2. Register it in `strategies/__init__.py`.
3. Run it with `--strategy <name>`.

The engine handles orders, state, risk caps and the journal.
