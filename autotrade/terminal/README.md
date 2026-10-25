# Breeze Terminal

A small Flask app for your ICICI Direct account. It has a connection panel plus these tabs:

- **Open positions:** grouped into Cash and F&O, then by stock, each with a P&L subtotal. Select positions (or a whole stock) and close them.
- **Trades:** F&O or cash trades for a date range. Fetched trades are saved to a local database, and each trade can be tagged with a **tcode**.
- **Orders:** change or cancel open orders.
- **Stock:** cash price, every futures expiry and every option chain, with **B / S** buttons that build a strategy.
- **Strategies:** place every leg of a strategy with one click, follow each order's status, and change an order (market, or a new limit price).
- **Analysis:** every tcode with its type, status, notes and P&L. Expand a tcode to see its trades.

## Start

```
pip install flask breeze-connect
cd C:\Users\Hp\Dropbox\AppDev\rcstock\autotrade\terminal
python app.py            # your real account
python app.py --demo     # pretend market - nothing goes to ICICI; try everything here first
```

You can also double-click `start_terminal.bat`. The browser opens at http://127.0.0.1:5000. The app only listens on this PC.

## Connect

The Breeze login comes from three environment variables: `BREEZE_API_KEY`, `BREEZE_API_SECRET` and `BREEZE_SESSION_TOKEN`. For each variable, the first place it's found wins:

1. **This window:** a `SET` typed in the same Command Prompt before running `python app.py`.
2. **Windows user variables:** set with `setx BREEZE_SESSION_TOKEN 57422876`, or in System Properties → Environment Variables → User variables.
3. **Windows system variables.**
4. **`terminal\.env`:** `SET KEY=value` lines.
5. **The key and secret saved with "Remember".**

Windows variables (2 and 3) are read straight from Windows, so they're picked up even if the app was started from a window opened before you set them. Those windows otherwise never see a new variable.

**At start-up:** the console lists each variable and where it was found, with values masked. If all three are there, the app connects straight away.

**On the page:** the fields are filled the same way. A label over each field shows its source, or "not set" in red.
- The variables are re-read whenever the page loads or you press **Reload variables**. A new token set with `setx` needs no restart: press Reload variables, then Connect.
- A field left blank falls back to its variable when you connect.
- **Also save to .env** (off by default) writes the three values to `terminal\.env` after a successful login.
- If you don't have a token yet, click **Get today's session token**, log in, and copy the `apisession` value from the address bar.

Ticking **Remember** keeps the key and secret in `%LOCALAPPDATA%\autotrade\terminal\config.json`, outside Dropbox. The app itself never saves the session token, except in `.env` when you tick that box.

## DRY RUN / LIVE switch (top right)

- **DRY RUN (amber):** orders are only logged and get ids starting with `DRY`. This is the default on the first start.
- **LIVE ORDERS (red):** orders go to ICICI. Switching to live asks you to confirm.

Every place or close also shows a confirmation with the legs and the mode first.

## Building a strategy

1. On the **Stock** tab, type the NSE code (SBIN) and click **Find ICICI code** (STABAN). Indices are filled in directly: NIFTY, BANKNIFTY → CNXBAN, FINNIFTY → NIFFIN. Then click **Load**.
2. Set the **Lot size** once per stock and click **save**. Nifty, Bank Nifty and Fin Nifty are filled in for you. The B / S buttons add one lot.
3. Press **B** or **S** next to the cash price, a future or an option strike. The builder opens at the bottom. In the builder you can:
   - flip buy/sell
   - change the quantity, order type or limit price
   - choose intraday or delivery for cash legs
   - remove a leg
   Strategies are **per stock**:
   - Each stock has its own builder. Loading SBIN shows SBIN's draft, and loading NIFTY shows NIFTY's, so legs from two stocks never mix in one strategy. The app refuses a strategy whose legs mix two stocks.
   - The builder header shows the stock, plus "other stocks: NIFTY (2)" buttons that switch to the drafts you have for other stocks.
   - Drafts are kept in the browser, one per stock, until you save, place or clear them.
4. Click **Save**, or **Save & place**. Buy legs are sent first, so hedges are in place before the short legs.
5. The **Strategies** tab groups strategies by stock, newest first within each stock. Pick a stock from the **Stock** filter to see only that one. On the Stock tab, the "N strategies for SBIN →" button opens that stock's strategies, and each group has a button back to its stock.
6. Follow the orders on the **Strategies** tab, which re-checks open legs every 5 seconds. For each leg you can:
   - **Modify:** switch to market, or set a new limit price
   - **Cancel**
   - **Re-send:** for a rejected or cancelled leg
   - Copy a strategy to place it again.

## Trades, tcodes and the Analysis tab

**Saving trades.** **Fetch from ICICI & save** reads the trade book and saves it to `trade_analysis.db` (SQLite) in `%LOCALAPPDATA%\autotrade\terminal\`:

| Table | What's in it |
|---|---|
| `ic_trade_cash` | NSE cash trades |
| `ic_trade_fo` | F&O trades |
| `tcode` | your codes, with type, status and notes |
| `param` | the type and status lists |
| `ltp` | the last price seen per instrument |
| `pending_tag` | imported tags waiting for their trade to be fetched |

Each trade is matched on its order id:
- **New order id:** the trade is inserted.
- **Order id already saved:** only brokerage and taxes are filled in, and only where they are still 0. ICICI shows 0 for same-day F&O trades until the contract note is out, so fetching again the next day fills them in.

**Keeping the tcode mapping safe:**
- **Export tcodes** (Trades tab) downloads order id → tcode for every tagged trade, plus the tcode list with type, status and notes. Pick CSV, JSON or TXT.
- **Import tcodes** reads any of those files back:
  - Missing tcodes are created.
  - A trade that already has a different tcode keeps it, unless you tick **Overwrite**.
  - Order ids that aren't in the database yet are remembered and tagged automatically the next time you fetch trades from ICICI. So after losing the database, import first and then fetch.
  - A hand-made CSV with `order_id` and `tcode` columns works too.
- **Automatic backup:** every change to tags or tcodes also writes `backups\tcode_mapping_latest.json`, plus one file per day, next to `trade_analysis.db`. A copy is also taken just before an import or a delete.

**Show saved** lists what's in the database without calling ICICI. It also works when you're not connected.

For cash trades, ICICI's `average_cost` is the total value of the trade, so the price is worked out as value ÷ qty.

**Creating a tcode.** Press **+ New tcode**, on the Trades or Analysis tab. Enter a code, type, status (active or closed) and notes.
- Codes are saved in lower case, and spaces become dashes. `Nifty Straddle` is saved as `nifty-straddle`.
- If the code is already taken, a serial is added: `nifty-straddle` becomes `nifty-straddle-2`, then `-3`.
- Leave the code blank and you get the next one in `t001`, `t002` …
- The code you got is shown and copied to the clipboard.

**Tagging trades.** Each trade row has a tcode box, with ⧉ to copy the code (the Analysis tab has the same icon). Type the code (a plain text box, no dropdown) and press **Enter** or **Save**. Capitals don't matter. The code is checked when you save: one that doesn't exist turns the box red and is refused, so create it first. Saving to a closed tcode works but shows a note. Clear the box and save to remove the tag. **without tcode only** shows the trades you haven't tagged, and ↗ opens the tcode on the Analysis tab.

**Analysis tab.** One row per tcode:
- type and status (active or closed, from dropdowns), and notes (saved when you press Enter)
- symbols, trades, open legs, **start date** (first trade in the tcode) and **end date** (last trade)
- bought, sold, realised, open P&L, charges and net

Click any column header to sort by it; click again to reverse. Dates sort newest first, numbers biggest first and text A→Z, and your choice is remembered. Click a tcode to see it **by instrument** (bought and sold qty and average, open qty, LTP, realised and open P&L) and its **trades**. A trade can be removed from the tcode there, and the tcode can be renamed or deleted. Deleting only removes the tag; the trades stay saved.

How P&L is worked out:
- **Realised** = matched qty × (avg sell − avg buy), per instrument.
- **Open P&L:** legs still open are valued at the last price seen, from the trade book or the Open positions tab. Refresh positions for a current price.
- **Net** = realised + open − brokerage − taxes.

**Make all tcodes lower case** (Analysis tab) converts tcodes made before this change, and the trades tagged with them. It shows the list first. Codes that differ only in capitals (`NIFTY-1` and `nifty-1`) are merged into one, keeping both sets of notes. Running it again does nothing.

Closed tcodes stay in the Analysis tab but drop out of the Trades tab's list. **Types & statuses** lets you add or remove the dropdown values. Several types are built in: long cash, long/short futures, long/short call and put, straddles, strangles, iron fly/condor, spreads, calendar, diagonal, covered call and others.

## Data and cache

- **Cache:** each symbol's cash price, futures, expiry list and option chains are cached in memory and in `%LOCALAPPDATA%\autotrade\terminal\cache\`. Each part has its own **refresh** button; **Refresh everything** reloads them all. Expiries with a green dot are already cached. The cache resets each day.
- **Monthly expiries:** come from the futures list.
- **Nifty weekly expiries:** found by checking the next Tuesdays, or the Monday when Tuesday is a holiday.
- **API limits:** all ICICI calls go through the same limiter as the autotrader (80 a minute, 4,800 a day). The counter is at the top right.

## Files

| File | What it is |
|---|---|
| `app.py` | Flask routes |
| `service.py` | everything that talks to ICICI, plus the cache and strategies |
| `envcfg.py` | where the Breeze login values are read from (environment, Windows variables, .env) |
| `tradedb.py` | the trade database (`trade_analysis.db`): saving, tcodes, P&L |
| `demo_sdk.py` | the pretend market for `--demo` |
| `templates/index.html`, `static/app.js`, `static/app.css` | the page |
