# Event bot (event → trade)

An auto-trader next to the terminal. You set **rules**: *symbol → condition → trade*, with a stop loss and a target.
The bot runs as its own process, checks the rules every few minutes, places the trade when a rule fires, and watches
it until the SL, the target, the intraday exit time or the kill switch closes it.

Set it up and start / stop it from the terminal's **Events → Trade** tab (`trade\terminal\start_terminal.bat`).
It can also run on its own:

```
start_eventbot.bat                      paper: real prices from ICICI, no orders (default)
start_eventbot.bat --mode live --yes    REAL market orders on ICICI
python bot.py --demo                    pretend market, no ICICI at all
python bot.py --once                    one check of every rule, then exit
```

ICICI login: today's login of the profile in `rcstock\libs` (`libs\login.bat ic-rax`); the terminal starts the bot
with the profile it is connected with.

## Rules

| Part | Choices |
|---|---|
| Symbol | ICICI code as on the terminal's Stock tab (NIFTY, CNXBAN, STABAN …) |
| Condition | **Close vs SMA** on 5 / 15 / 30 min or daily candles: *crosses above / crosses below* (fires only on a fresh cross - the last closed candle crossed) or *is above / is below* (fires on any check where it is true). **Price crosses a level**: the LTP crosses above / below a price (between two checks). |
| Trade | BUY / SELL · **Option**: current week / next week / current month expiry, ATM or ATM ±1…5 strikes, CE / PE, lots · **Future**: current / next month, lots · **Cash**: shares, intraday or delivery |
| SL / Target | in % or points, on **the traded price** (option premium, future or share price) or on **the underlying** (spot - long trades: SL below, target above; short the other way). Empty = none. |
| Exit | **intraday** (closed at the intraday exit time) or **carry** (stays open, SL / target still watched the next day) |

A rule **fires once and then switches itself off** (state *fired*). Press **re-arm** to watch again.

**Long / short**: buying cash / a future / a call, or selling a put, is long; the opposite is short.

## Settings (top of the tab)

- **Check every N min** - rules are checked on the minute grid (e.g. 09:30:10, 09:35:10 …), 10 s after the candle closes.
- **SL / target every N s** - open trades are priced and checked this often (default 30).
- **Max long / max short** - no new entry in that direction while this many bot trades are open in it. A rule that fires
  while the limit is full is *not* taken and stays armed.
- **Kill at profit / loss ₹** - when the bot's day P&L (booked today + open) reaches +profit or −loss, every open bot
  trade is closed and no new entries are made until the next day (**reset kill** allows them again). **Kill all**
  does the same at once.
- **Intraday exit** - time intraday trades are closed (default 15:15); intraday rules that fire after it are not taken.

The bot works Mon-Fri 09:15-15:30 and only trades it opened (manual positions are never touched).

## How it works

- 15 / 30-minute candles are built from ICICI's 5-minute candles (ICICI has no 15-minute interval), aligned to 09:15;
  only closed candles are used.
- All ICICI calls go through the terminal's own service (`terminal\service.py`): the same login, rate limiter,
  expiry list (with Nifty weeklies), option chain (ATM = strike nearest spot) and order placement.
- Orders are **market** orders. In live mode the fill price is read from ICICI's order detail; in paper mode it is the LTP.
- **One bot per account**: rules, settings, trades and the activity log live in
  `%LOCALAPPDATA%\autotrade\terminal\accounts\<account>\eventbot.db` (SQLite). The terminal starts the bot for the account on screen;
  `start_eventbot.bat --profile rc-llp` runs rc-llp's rules. The database is
  shared by the bot and the terminal. The terminal sends stop / kill / close requests through it.

## Files

| File | |
|---|---|
| `bot.py` | the process: loop, kill switch, intraday exit, requests from the terminal |
| `engine.py` | candles, conditions, choosing the instrument, opening / watching / closing trades |
| `store.py` | the shared SQLite store |
| `start_eventbot.bat` | start it from Explorer |
