> **New: database mode.** `dealer/dbdealer.py` runs the trades you define in the **Trader** app (`trader/`),
> stored in the rcstock database instead of `trades.toml`. See `trader/README.md`. This file describes the
> older `trades.toml` dealer, which still works as before.

# Dealer - your trade list, executed and supervised

```
python dealer\dealer.py                 # mode from trades.toml (paper by default)
python dealer\dealer.py --mode live     # real orders - asks you to type LIVE
python dealer\dealer.py --mode sim      # offline simulated day, runs in seconds
```

Set the three `BREEZE_` variables first, the same as for `run.py`.

## What it does every cycle (`poll_seconds`)

1. **Re-reads `trades.toml`.** Edit it while the dealer runs and changes apply on the next cycle.
   - A **typo** is reported on the status page, and the last good version keeps running.
2. **Works through each trade:**
   - **Entry:** waits for `start_time` and the `entry_above` / `entry_below` conditions, then enters with a market or limit order.
   - **Open position:** watches the stop-loss and target, and closes intraday trades at `square_off`.
3. **Compares its book with ICICI** every `reconcile_seconds` (live only). Each trade shows one of these:
   - `matched`: ICICI shows the expected quantity.
   - `MISMATCH`: for example after you sold part of it by hand.
   - `closed_outside`: ICICI no longer shows the position (two checks in a row). The dealer stops managing it.
   - With `adopt = true`, a position you already hold is **taken over**. No order is placed, and the dealer starts managing the stop-loss and target.
4. **Writes `dealer_status.json`** for the status page, and appends to `dealer_events.log`.

## Daily timeline

| Time | What happens |
|---|---|
| before 09:15 | waits |
| 09:15–15:30 | trades, manages, reconciles |
| `square_off` (15:15) | intraday trades are closed |
| `final_update` (16:00) | one last price and reconcile pass, then the day summary |
| after 16:00 | **idles**: no price checks and no API calls, just a heartbeat in the status file |

Positional trades are carried to the next day. An intraday trade that didn't enter on its day expires. A positional limit order that didn't fill is placed again next session.

The Breeze session token changes daily. For a new day, restart the dealer with that day's token.

## Stop and restart

Press **Ctrl+C** at any time. Its state is in `dealer_state.json`. Start it again and it carries on: no duplicate orders, and open trades are still managed.

To start fresh, run `--fresh`. The old state file is kept as a `.bak.json`.

## Multi-leg trades

One `[[trade]]` with several `[[trade.leg]]` blocks, as in trade T3 in `trades.toml`. Use it for straddles, strangles, spreads, iron condors and the like.

- **Entry:** all legs go in together, bought legs first so a short is never naked.
  - If any leg is rejected, or doesn't fill after 3 re-prices, the legs that did fill are closed again.
- **Stop-loss / target:** based on the **combined P&L**, either in rupees (`sl_rs`, `target_rs`) or as a % of the net premium (`sl_pct`, `target_pct`).
- **Exit:** all legs together, sold legs bought back first. A leg that doesn't fill is retried until it does.
- **Price trigger:** `entry_above` / `entry_below` watch the underlying share or index (`symbol`, or `trigger_symbol`).
- **vs ICICI:** each leg is compared on its own. A leg you close yourself is shown as "closed outside".

## Controls

| Action | How |
|---|---|
| Pause all new entries | create a file named `PAUSE` in this folder |
| Exit everything now | create a file named `FLATTEN` |
| Exit one trade | `exit_now = true` on that trade |
| Hand a trade back to yourself | `ignore = true`: the dealer acts as if the trade isn't there (no entry, no SL/target, no ICICI check). Remove the flag and it takes over again. |
| Stop one trade entering | `enabled = false` |
| Move a stop-loss or target | edit it; the change applies to the open position |

## Status page (`index.php`)

```
php -S localhost:8080 -t C:\Users\Hp\Dropbox\AppDev\rcstock\autotrader\dealer
```

Then open http://localhost:8080. The page refreshes every 10 s.
- `index.php?raw` returns the JSON itself.
- If the dealer stops updating for over 3 minutes during market hours, the page shows a warning.

## Notes

- **Market orders** are sent as limit orders 0.5% through the LTP (`order_buffer_pct`). That protects you from a bad fill.
  - If an entry doesn't fill within `fill_timeout`, it's cancelled and re-priced.
  - An exit is retried until it fills.
- **Stop-loss and target are watched by the dealer** using the LTP, not placed at the exchange. If the dealer isn't running, nothing protects the position.
- **Symbols** use NSE names (`SBIN`). The Breeze code (`STABAN`) is looked up automatically, or you can set `breeze_code = "..."`.
- **Option lot sizes change.** `qty` is in units: check the current lot size.
- **API use:** each open or waiting trade needs one quote per cycle. 5 trades every 20 s is about 15 calls a minute, or roughly 5,600 over a full day. That's above ICICI's 5,000/day, so use `poll_seconds = 30` or more if you run many trades.
