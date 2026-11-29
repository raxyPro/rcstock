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
cd C:\Users\Hp\Dropbox\AppDev\rcstock\trade\terminal
python app.py            # your real account
python app.py --demo     # pretend market - nothing goes to ICICI; try everything here first
```

You can also double-click `start_terminal.bat`. The browser opens at http://127.0.0.1:5000. The app only listens on this PC.

## Connect

The terminal uses the shared broker library in **`rcstock\libs`**, the same accounts and daily login as the Trader, the dealer and your other programs. It keeps no keys or tokens of its own.

1. **Pick an ICICI profile** in the connection panel. The list shows every profile in `libs\broker.config` (`ic-rax`, `ic-ray` …) and whether it is logged in today.
2. **Logged in today:** press **Connect** and the terminal uses that login straight away.
3. **Not logged in today:** it asks you to log in from `libs` first. Either:
   - run `libs\login.bat <profile>` in a Command Prompt, then press **Refresh** and **Connect**
   - or click **get today's token →**, paste the token (or the whole URL with `apisession=…`) and press **Log in**. This runs the same `libs` login (`login.py`): it checks the token with ICICI and saves it in `libs\broker_session.json`, so every program sees it. Then the terminal connects.

**More detail:**
- **At start-up:** the console lists the profiles with today's login status. The terminal reconnects to the last profile used, or `IC_PROFILE` from `trade\.env`, if that profile is logged in today.
- **Switching account:** press **Disconnect**, pick another profile, then **Connect**.
- **Trading switch:** a profile with `allow_trading: false` in `broker.config` can only be used with **DRY RUN**. A real order, modify or cancel is refused with a message. The top of the page shows "trading off" for it.
- **Where things live:** keys in `libs\.env`, accounts in `libs\broker.config`, today's logins in `libs\broker_session.json`.

## DRY RUN / LIVE switch (top right)

- **DRY RUN (amber):** orders are only logged and get ids starting with `DRY`. This is the default on the first start.
- **LIVE ORDERS (red):** orders go to ICICI. Switching to live asks you to confirm.

Every place or close also shows a confirmation with the legs and the mode first.

## Building a strategy

1. On the **Stock** tab, type the NSE code (SBIN) and click **Find ICICI code** (STABAN). Indices are filled in directly: NIFTY, BANKNIFTY → CNXBAN, FINNIFTY → NIFFIN. Then click **Load**.
2. Set the **Lot size** once per stock and click **save**. Nifty, Bank Nifty and Fin Nifty are filled in for you. The B / S buttons add one lot.
3. Press **B** or **S** next to the cash price, a future or an option strike. The builder opens as a **panel on the right** (the page narrows beside it; ▸ folds it into a thin "Strategy" strip, ◂ opens it again). In the builder you can:
   - flip buy/sell
   - change the **Lots** of a futures / options leg (qty = lots × lot size, shown beside it; cash legs keep a Qty box), the order type or limit price
   - **✕ Clear all legs** empties this stock's builder after a confirm (other stocks' drafts and saved strategies are kept)
   - choose intraday or delivery for cash legs
   - remove a leg
   Strategies are **per stock**:
   - Each stock has its own builder. Loading SBIN shows SBIN's draft, and loading NIFTY shows NIFTY's, so legs from two stocks never mix in one strategy. The app refuses a strategy whose legs mix two stocks.
   - The builder header shows the stock, plus "other stocks: NIFTY (2)" buttons that switch to the drafts you have for other stocks.
   - Drafts are kept in the browser, one per stock, until you save, place or clear them.
   **Risk / reward** (below the legs, updates as you change them; needs the stock loaded on the Stock tab for its spot price):
   - Net credit / debit (premium of options and cash stock; futures have no premium so they are left out), **max profit, max loss** (or "Unlimited"), **reward : risk**, **chance of profit**, breakevens with their distance from spot.
   - **Payoff chart**: P&L at expiry (solid), today (dashed) and on the **Days forward** slider day (dotted), with spot, breakevens and the ±1σ range;
     hover for the values. **IV change** shifts every option's IV for the today / days-forward lines.
   - **Scenarios**: P&L for spot moves of −10% … +10% from today to expiry; and an **IV change** table (−10 … +10 points × spot moves) on the slider day.
   - **Probability at expiry**: chance of profit, chance of max loss, 1σ and 2σ price ranges.
   - **Greeks** of the whole position: delta (shares and ₹ per 1% move), gamma, theta per day, vega per IV point.
   - **Margin (ICICI)**: **get margin** asks ICICI's margin calculator once for the F&O legs (SPAN, exposure, total) and shows return on margin.
   How: each option's IV is backed out of its LTP with Black-Scholes (rate 6.5%), since ICICI's chain has no IV. "At expiry" is the **nearest
   expiry** of the legs; legs that expire later (calendars) are valued with Black-Scholes at that date. Brokerage and taxes are not included.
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

**Remarks.** Each trade row also has a **Remark** box for your own note on that trade (why you took it, what went wrong ...). Type and press **Enter** (or click away) to save; **Esc** undoes the typing; clear it and press Enter to remove it. Remarks are saved in `trade_analysis.db` (column `remark` on `ic_trade_fo` / `ic_trade_cash`), are kept when trades are fetched again, and the filter box searches them. They are shown with each trade when you expand a tcode on the Analysis tab, and they travel with **Export / Import tcodes** (CSV/JSON column `remark`, 6th column in TXT) - an import fills in empty remarks and only replaces a different one when you choose overwrite.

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

## Events → Trade (event bot)

Rules of the form *symbol → condition → trade* (e.g. NIFTY 15-min close crosses above the 50 SMA → BUY current week ATM
call, 1 lot, SL 30% / target 60%), run by the event bot in `trade\eventbot` as its own process (its own window).
The tab sets **check every N min**, **max long / max short** open trades, **kill at profit / loss**, the intraday exit
time, and starts / stops the bot in **paper** (real prices, no orders) or **LIVE** mode. Below: the rules (on / off,
edit, re-arm), today's bot trades with **close**, and the activity log. Details: `trade\eventbot\README.md`.

## Accounts - every account has its own data

Each ICICI profile you connect with (ic-rax, rc-llp …) has its **own** trades, tcodes, type / status lists, remarks,
prices, strategies, builder drafts, event bot (rules, trades, settings, kill switch) and **DRY RUN / LIVE switch**
(a new account starts on DRY RUN). The header shows **Account: …** - whose data is on screen. Connecting with another
profile switches everything to that account. Before connecting, the last account used is shown.

- Data: `%LOCALAPPDATA%\autotrade\terminal\accounts\<account>\` - `trade_analysis.db`, `strategies.json`,
  `account.json` (DRY RUN), `eventbot.db`, `backups\`. Market data (cache) is shared - it is the same for every account.
- The data saved before accounts existed went to **ic-rax** (the old files are kept as `*.before-accounts`).
- **Fetch from ICICI & save** also cleans up: any order in this account's trade book that is saved under another
  account is moved here, with its tcode, remark and the tcode's details (the Trades line says how many).

## Data and cache

- **Cache:** each symbol's cash price, futures, expiry list and option chains are cached in memory and in `%LOCALAPPDATA%\autotrade\terminal\cache\`. Each part has its own **refresh** button; **Refresh everything** reloads them all. Expiries with a green dot are already cached. The cache resets each day.
- **Monthly expiries:** come from the futures list.
- **Nifty weekly expiries:** found by checking the next Tuesdays, or the Monday when Tuesday is a holiday.
- **API limits:** all ICICI calls go through the same limiter as the old run.py engine (80 a minute, 4,800 a day). The counter is at the top right.

## Files

| File | What it is |
|---|---|
| `app.py` | Flask routes |
| `service.py` | everything that talks to ICICI, plus the cache and strategies |
| `envcfg.py` | no longer used: the login comes from `rcstock\libs` (see Connect); kept only for older scripts |
| `tradedb.py` | the trade database (`trade_analysis.db`): saving, tcodes, P&L |
| `demo_sdk.py` | the pretend market for `--demo` |
| `templates/index.html`, `static/app.js`, `static/app.css` | the page |
| `static/events.js` | the Events → Trade tab (event bot rules, settings, trades) |
| `static/risk.js` | risk / reward of the strategy panel: payoff, scenarios, probability, greeks, margin |
