# Trader + Dealer

There are two programs:
- **Trader** (`trader/app.py`) is a Flask page where you type trades, send commands and watch progress.
- **Dealer** (`dealer/dbdealer.py`) runs on its own in the background and does the trading.

They talk through four tables in your **rcstock** database:

| Table | What's in it |
|---|---|
| `td_trade` | one row per tcode: what you typed, the definition JSON, the command, the state, and the execution JSON the dealer writes |
| `td_event` | every step either program took (the Activity log) |
| `td_dealer` | the dealer's heartbeat: pid, mode, last beat, broker logins |
| `td_control` | Pause / Stop / interval / wake switches the trader sets for the dealer |
| `td_snapshot` | the broker positions and holdings the dealer last read from ICICI and Dhan |

The tables are created automatically the first time either program starts.

## Start

```
pip install flask mysql-connector-python requests breeze-connect
cd C:\Users\Hp\Dropbox\AppDev\rcstock\trade
python trader\app.py                    (or double-click trader\start_trader.bat)  ->  http://127.0.0.1:5100
```

Start the dealer from the trader page: pick a mode and press **Start**, and it opens in its own window. You can also start it yourself:

```
python dealer\dbdealer.py               paper: real ICICI quotes, simulated fills (default)
python dealer\dbdealer.py --mode live   real orders (type LIVE to confirm)
python dealer\dbdealer.py --mode sim    no broker at all: made-up prices, any time (testing)
```

**Settings file: `trade\.env`.** It holds the database login and the Dhan keys for every trade module. ICICI is different: it goes through the shared broker library, see *ICICI Direct* below.

- **Database:** `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASS`
- **ICICI:** `IC_PROFILE`, the `rcstock\libs\broker.config` profile the Trader and dealer use (default `ic-rax`). The keys and the daily token live in `libs`, not here. `BREEZE_*` lines are now used only by the old `run.py` engine and `breeze_test.py` / `breeze_check.py`; the terminal also uses `libs`.
- **Dhan:** `DHAN_CLIENT_ID`, `DHAN_ACCESS_TOKEN`
- **Dealer:** `DEALER_MODE` (paper | live | sim), used when the dealer is started without `--mode`

**What wins:** a value filled in `trade\.env` wins over everything else:
- SET in a Command Prompt
- Windows variables (`setx`)
- the older `rcstock\market\.env` and `trade\terminal\.env`

An empty line is skipped, so those older sources still apply until you fill it in.

**When an edit counts:**
- The Trader and the dealer re-read the file every time, so an edit counts at once, without a restart.
- The scripts read it when they start.

Keep the file private, because it holds passwords and keys.

### ICICI Direct: through the shared broker library (`rcstock\libs`)

The Trader and the dealer use `rcstock\libs` for everything ICICI, the same library as your other programs:

| What | Where |
|---|---|
| **Account** | `IC_PROFILE` in `trade\.env` names a profile in `libs\broker.config`, for example `ic-rax` (a legacy name like `icRax` works too) |
| **API key / secret** | `libs\.env`, under the names that profile gives |
| **Today's login** | `libs\broker_session.json`, written by `libs\login.bat ic-rax`, or by logging in from the Trader |
| **Breeze calls** | `srvBreeze.SrvBreeze`: quotes, orders, order status, cancel, positions, holdings, funds, stock codes |
| **Trading switch** | `allow_trading` in `broker.config`. When it is `false`, a live dealer refuses to verify or enter `ac-ic` trades and says why, and the library blocks any order |

**Each morning** do one of these:
- run `libs\login.bat ic-rax`
- or, in the Trader's **ICICI session** box, click **Get today's token →**, log in, paste the token (or the whole URL with `apisession=…`) and press **Log in**

Logging in from the Trader runs the library's own login (`login.py`): it checks the token with ICICI and saves it for today, for every program that uses `libs`. A token that ICICI refuses is reported and not saved.

Once the profile is logged in today (from `libs\login.bat` or here), the box only shows the login and hides the token field; click **new token** to log in again. The field comes back by itself when there is no login for today.

**While it runs, the dealer:**
- **Checks every 15 seconds for a newer login** in `broker_session.json` and switches to it at once. It replaces the old session only if the new one works, so a bad token never breaks a working session; that failure shows as a warning in Activity.
- **Notices an expired session.** If ICICI replies "session expired" to any call, or to a funds check the dealer makes every 10 minutes and at the start of each day, the dealer drops that session. It logs in again with today's saved token, or waits for a new login.
- **A server error from ICICI is not counted against the trade.** ICICI often answers with an HTTP 503 error page, especially in the evening and at weekends. The dealer spaces its calls 0.65 s apart, which also keeps it under ICICI's 100 calls a minute, and tries again after 1, 2 and 4 seconds.
  - If ICICI is still down after that, a Verify says *not checked*. The trade keeps its state and its last good verify, and you just send Verify again.
  - An Enter in that situation keeps waiting and tries again on the next cycle.
  - Only a real answer, such as "No Data Found" for a wrong strike or expiry, marks a trade *invalid*.
- **The Breeze SDK's own logging is turned down to warnings.** Otherwise it writes every reply, including your funds and bank account, into the dealer window and `dbdealer.log`.
- **It shows what it is using.** The box shows the profile, whether it is logged in today (time, client code, the token's last 3 characters), whether trading is allowed, and the dealer's own ICICI status. Every login, switch and failure is written to Activity.

## Writing a trade

Write one trade per line, as `tcode - description`:

```
tcs1   - buy-tcs cash amt-50000 price-0 close-wait ac-dhan
tcs2   - buy-tcs 23-Nov-26-2400-call price-0 and buy-tcs 23-Nov-26-2400-put price-0
nifty1 - buy-nifty 29-dec-26 21000-put at price-0 and buy-nifty 29-dec-26 21000-call at price-0
fly    - sell-nifty 29-dec-26 25000ce and sell-nifty 29-dec-26 25000pe and buy-nifty 29-dec-26 25400ce and buy-nifty 29-dec-26 24600pe sl-40% tgt-30%
```

| Write | Means |
|---|---|
| `buy-tcs` / `sell-nifty` | side and NSE symbol |
| `cash` | cash leg; needs `qty-30` or `amt-50000` (amt → shares at verify) |
| `29-dec-26 fut` | future |
| `23-Nov-26-2400-call`, `29-dec-26 21000-put`, `23nov26 2400ce` | option |
| `lot-2`, `qty-130`, `amt-20000` | size; F&O defaults to 1 lot |
| `price-0`, `at price-0`, `@0`, `price-12.5` | 0 = market, otherwise a limit at that price |
| `and` | joins legs |
| `ac-ic` / `ac-dhan` | account (default ic) |
| `close-wait` | hold until you press Exit (default) |
| `close-eod` | square off at 15:15 the same day |
| `sl-3000`, `sl-40%` | combined stop-loss: rupees of loss, or % of the entry value |
| `tgt-2000`, `tgt-30%` | combined target |

**Preview** shows what the dealer will do with each line, plus warnings such as two identical legs or a missing account. **Create** saves the good lines. The lines that had a problem stay in the box for you to fix.

Each tcode is generated **once**. After that you change the trade by editing its **definition JSON** (open the trade with **JSON**). The JSON can be edited until the trade is entered. Saving an edit puts the trade back to *draft*, so it has to be verified again. Once a trade is in position, its JSON is locked and only **Exit** is possible.

## Commands → what the dealer does

| Command | Dealer action | Then the state is |
|---|---|---|
| **new** | nothing (the **Cancel** button sets this, to withdraw a command the dealer hasn't picked up yet) | unchanged |
| **Verify** | finds the contract, gets the latest quote, checks the lot size (from `fno_stock`, or built in for indices), works out the quantity from `amt-`, and checks a limit price against the LTP. All of this goes into the execution JSON under `verify`. | `verified`, or `invalid` with the reasons |
| **Enter** | places the orders (verifies again first if the last check is more than 15 minutes old). Bought legs go first, then sold legs. A market order is sent as a limit 0.5% through the LTP and re-priced every 30 seconds, up to 4 tries. A limit order waits for its price until 15:25. | `in_position`. If any leg fails, the filled legs are closed again and the state is `failed`. |
| **Stop** (while entering, or while an Enter waits for the market) | cancels the orders still working, then reads each one once more so a fill that came in just before the cancel still counts. Filled legs are **kept**. | nothing filled → back to `verified`. Something filled → `in_position` with just the filled quantity, and **Exit** closes it. |
| **Stop & close** (Exit while entering) | stops the entry and closes whatever has already filled | `closed` |
| **Exit** | closes every open leg, buying back sold legs first | `closed`, with the realised P&L |

**While in position**, the dealer keeps the open P&L up to date: every cycle for trades with stop-loss, target or close-eod rules, otherwise once a minute. It exits automatically on `close-eod` at 15:15, or when `sl-` / `tgt-` is reached.

**Outside 09:15–15:30 on weekdays**, Enter and Exit wait for the market to open. Verify works at any time, using the last price.

## The dealer panel

The panel shows whether the dealer is running and in which mode, its last heartbeat, the cycle count, and the ICICI and Dhan login state.

| Button | What it does |
|---|---|
| **Start** | launches the dealer in its own window, in the mode you picked. Live asks you to type LIVE first. |
| **Run once** | wakes a running dealer now, or runs a single cycle if none is running |
| **Pause** | the dealer stops picking up new commands. Exits and position monitoring carry on. |
| **Stop** | the dealer finishes its cycle and exits |
| **Every N s** | changes the cycle interval while it runs |

**Safety rules:**
- Only one dealer can run at a time.
- A trade entered by a paper or sim dealer is never touched by a live dealer, and the other way round.
- Every place, fill, re-price and error is written to `td_event`, so the Activity log and each trade's Events list show exactly what happened.

## Broker positions

The **Broker positions** panel lists what is really open at each broker, whether or not the Trader placed it:
- open positions: F&O, and today's cash trades (intraday or delivery)
- delivery **holdings** at ICICI Direct and at Dhan

Each line shows its product, side, quantity, average price, LTP and P&L.

**How it is read:**
- The dealer reads the brokers, because it holds the sessions.
- It reads them every minute while the market is open and every 10 minutes otherwise. **Refresh** asks for a read now.
- A paper or a live dealer can read the list.
- The Dhan list needs `DHAN_CLIENT_ID` and `DHAN_ACCESS_TOKEN`.

**Close** a line to close it:
- It sells a long line or buys back a short one, with the same product as the position (for example ICICI `margin` / `cash` / `options`, Dhan `CNC` / `INTRADAY` / `MARGIN`).
- You can close all of the quantity or just part of it.
- The order goes out like any market leg: a limit 0.5% through the LTP, re-priced every 30 s, up to 4 tries.
- It appears in **Trades** as a closing trade, `x-<symbol>-<time>`, with its own events. It ends `closed`, with the P&L against the position's average.

**Safety rules:**
- Close places a **real order**. It only works with the dealer running in **LIVE** mode, and a paper dealer refuses to run one.
- A line that is already being closed can't be closed twice.
- Close refuses if the list is more than 15 minutes old; press Refresh first.
- For a part-close of F&O, give a whole number of lots. The broker rejects anything else.

## Dhan

- `ac-dhan` trades are placed through Dhan's REST API (v2).
- Contracts are looked up in Dhan's scrip master. It is downloaded once a day to `%LOCALAPPDATA%\autotrade\dhan\`.
- Quotes still come from ICICI. If ICICI isn't logged in, a live dealer asks Dhan for the price, which needs Dhan's market-data plan.
- **The Dhan order calls have not been tested against a real account yet.** Run a paper dealer first, then one small live order.

## Files

| File | What it is |
|---|---|
| `trader/app.py`, `templates/`, `static/` | the Trader page |
| `tdef/parser.py` | turns `tcode - description` into the definition JSON, and checks JSON you edit |
| `tdef/db.py` | the `td_*` tables, the commands each state allows, settings and keys |
| `dealer/dbdealer.py` | the dealer (database mode) |
| `dealer/dhan_market.py` | Dhan orders, positions and scrip master |
| `dealer/dealer.py` | the older `trades.toml` dealer, unchanged; the new one reuses parts of it |
