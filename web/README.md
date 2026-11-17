# Option chain · history and backtest (`web`)

Start the server, then open the page:

```
double-click web\oc.bat          ->  http://localhost:8090/oc.php
```

`oc.bat` starts PHP's built-in server. It uses `php` from your PATH, or else `C:\xampp\php\php.exe`. PHP needs the `pdo_mysql` extension, the same one the market dashboard uses.

| Page | What it is |
|---|---|
| `oc.php` | **Option chain + backtest.** All the expiries of a symbol on any past date, on one page. You can trade from it, step through the days and see the P&L. |
| `ocr.php` | **OC Report · daily OI range.** For a symbol and the expiries you tick: on every day each expiry traded, Range 1 / 2 / 3 = the highest / 2nd / 3rd-highest OI put strike → call strike, with spot and its move in points and % (from the previous day and since the expiry started), PCR, a chart, and CSV (the *OI report →* link on the chain page) |
| `oc_strategy.php` | **Strategy test.** Sell at the open, buy back at the close, on every day of the expiries you tick, at ATM, ATM±1, ATM±2 … (the *strategy test →* link on the chain page) |
| `oc_live.php` | the live chain snapshot (table `oc_live`) |
| `oc_order.php` | the ICICI F&O trade book (table `ictradefo`) with entry/exit tagging |

## Settings

All three pages read **`web\.env`**: `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASS` and `DB_NAME`. The old `app.config` is no longer needed.

- **Where the tables are found:** each page looks for its table (`tblfo`, `tblfodates`, `oc_live`, `ictradefo`) first in `FO_DB_NAME`, then in `DB_NAME`.
  - `FO_DB_NAME` defaults to `stockdata`, which is where the F&O loader (`Agent\ingest\eod_nse.py`) writes `tblfo`.
  - `DB_NAME` defaults to `rcstock`.
- **Optional extra lines in `web\.env`:**
  ```
  FO_DB_NAME=stockdata        # the database that holds tblfo, if it is not stockdata
  FO_DB_USER=...              # only if that database needs a different login
  FO_DB_PASS=...
  ```
- **Backtest trades** are saved in `DB_NAME` (rcstock), in two tables that are created on first use:
  - `oc_bt_trade`: one row per trade
  - `oc_bt_leg`: its legs, with entry and exit day and price

## How to backtest

1. **Choose a symbol and a date.** Use ◀ / ▶ or the ← → keys for the previous / next trading day, or type a date to jump to it.
   - The strip shows the spot and every expiry trading that day. Click expiries to show or hide them; **near 4** is the default.
   - **Futures** is the table at the top. It always lists every futures expiry, with Open, Close, **Chng** (Close − Open, the intraday move), Chng %, basis (future − spot), OI and volume.
   - **Chains** shows one chain per expiry: OI with bars, change in OI, volume, and **Open | Close | Chng** for calls and for puts. The ATM row is highlighted and ITM is shaded.
   - **Strike × expiry** shows one table, strikes down and expiries across, with Open | Close | Chng of the CE and the PE for each. It is the view for calendars.
   - **Strikes ±N** sets how many strikes around the ATM are shown.
   - **Close / LTP** picks which bhavcopy price is used: the closing price, or the last traded price.
   - **📋 Copy for chat** (right end of the expiry strip) copies the futures and the chain of every expiry shown, strikes ±N, as Markdown tables: OI, Chg OI, Vol, Open, Close, LTP and Chg for CE and PE, plus a summary line per expiry (PCR, total OI, max-OI call and put strikes over the full chain). Paste it into a chat for analysis.
2. **Build a trade.**
   - Hover a price, in the futures table or a chain, and press **B** (buy) or **S** (sell) to add that leg to the Ticket.
   - **Every leg fills at the Open by default**, whichever price you clicked. The **fill at Open | at Close** switch changes every leg, and each leg has its own *fill at* choice (Open, Close, or a price you type).
   - The ticket shows the net debit or credit, and what the legs would make **by that day's close**, which is the intraday result of a trade placed at the open.
   - You can also flip buy/sell and change lots in the ticket.
3. **Place it.** **Place** saves the trade with that date as its entry day. A leg placed at the open shows a small **O** after its entry price.
   - On its entry day the trade's P&L is its intraday result, Open → Close. To roll, choose **add to #N** to put new legs into an open trade, for example selling the next weekly after the near leg has expired.
4. **Step forward.** With ▶ or →, every trade is valued again on the new day.
   - **Each leg** shows its entry price, its price that day, and its P&L. **Each trade** shows its total, split into realised and open.
   - A leg past its expiry is valued at its expiry-day price (the settlement) and marked *expired*.
   - A contract with no row that day uses its last earlier price, marked *stale*.
   - Trades that start after the day you are looking at are hidden. A leg closed on a later day shows as open again if you step back.
5. **Close and review.**
   - **close** closes one leg at the day's price, and **close all** closes the whole trade. **undo** reopens a leg.
   - **P&L by day** draws the trade's P&L for every day from entry to the viewed day.

P&L is **gross**: lots × lot size × price change, with no brokerage or taxes. Prices are end-of-day bhavcopy prices, so a fill is the day's close (or LTP), not an intraday price.

## Strategy test: sell at the open, buy back at the close (`oc_strategy.php`)

**What it does:** for every expiry you tick, on **every day that expiry traded**:
1. It finds the ATM strike at the open.
2. For offset *k* it **sells** the call *k* strikes above ATM and the put *k* strikes below ATM, at the **open**.
3. It buys both back at the **close**.

Offset 0 is the ATM straddle; offsets 1, 2 … are strangles that many listed strikes out. There is no start or end date: the expiries decide the days.

| Setting | |
|---|---|
| Symbol | any F&O symbol |
| Expiries | **every expiry of the symbol in the database**, by year. Each shows how many days it traded, **M** marks a monthly (one with a future), and a dashed outline means it is still trading. Tick as many as you like. **monthly / weekly / all expired / last 3 monthly / none** are quick picks, and **↻** reads the list again. The list is cached until new data arrives, so only the first look at a symbol is slow. |
| Strikes from ATM | test ATM to ATM+N side by side |
| ATM at the open | **call ≈ put at the open**: the strike, within 5% of the previous close, where the call and put opened at the closest premiums. It uses only what was known at the open. Or the strike nearest the previous day's close. Or nearest the day's close, which uses hindsight and is only for comparison. |
| Lots per leg / Charges ₹ per leg | size, and brokerage + taxes per leg for the round trip |
| Skip if days to expiry < | e.g. 1 leaves out expiry days |
| Buy back at | the close, or the LTP |

When two chosen expiries trade on the same day, each is a separate trade that day (an *expiry-day*).

**Results:**
- **Results by strike**: one row per offset, with total, win rate, average per day, worst day and max drawdown for CE + PE, CE only and PE only. The best total is underlined.
- **Click a row** to see that offset's equity curve (CE + PE, CE, PE), its results by days to expiry, **by expiry** and by weekday, and **every day**: strikes, open and close prices, P&L and the running total. Each date links to that day's chain.
- **download CSV** saves the day-by-day table.

P&L per leg = (open − close) × lot × lots − charges. A leg with no trade at the open that day is left out, and so is a day without the chosen expiry; the skipped days are listed.

## Files

| File | |
|---|---|
| `oc_lib.php` | settings from `web\.env`, MySQL connection, table lookup across databases |
| `oc_api.php` | JSON API: dates, symbols, chain, trades, P&L path, place / close / delete |
| `oc.php` | the backtest page |
| `oc_strategy.php` | the strategy test page |
| `ocr.php` | the OI range report (page + its own JSON: `ocr.php?a=report&sym=&exps=&top=`) |
| `oc.bat` | starts the server and opens the page |

## Trade log (`trade.php`)

Start: double-click `web\trade.bat` → http://localhost:8090/trade.php (same server as `oc.bat`, so either works).

**What it does**
- **+ New trade** (or **N**) - one screen: date, symbol, strategy, broker, and a **leg grid** - one row per leg: Buy / Sell,
  CE / PE / FUT / Cash, expiry, strike (◆ ATM, with each strike's open), lots, price (that day's open until you type
  one); **+ Add leg** copies the row before (CE → PE). The name is made up for you (e.g. "NIFTY Short Straddle 02-Nov-26",
  editable; a number is added if it is taken). **More details** opens plan, capital, max loss, target and tags.
  The trade and all its legs are saved together, or nothing is saved.
- **Edit legs** on a trade turns the legs into an editable list: side, lots / shares, entry date and price, exit date and
  price (both filled = closed, both cleared = open again), remark, ✕ to delete, **+ Add leg** for new rows (any symbol).
  **Save legs** saves every change at once. The contract of a saved leg is fixed - delete it and add a new row to change it.
- **Broker "deleted" = soft delete**: a trade whose broker is `deleted` (any case) is kept but left out of the Trades
  list, KPIs, Insights and Lessons & notes; pick **deleted** in the Broker filter to see them (the trade page says it is
  deleted). In the Portfolio, trades with broker `deleted` are left out of holdings and P&L; **show deleted** lists them.
  To restore, set the real broker again. Export still includes them.
- **Trades**: name (unique), broker / account, strategy (presets + your own), description / plan, tags, capital (for return %),
  max loss and target (checked every day and flagged in the remark).
- **Legs**: Cash, Future or Option; Buy or Sell; entry date + price (defaults to that day's **open**, chips for open / high /
  low / close, or type your fill); lots × lot size from tblfo; strike picker with ATM marked; remark per leg.
  Legs are closed **by hand** (exit date + price, default that day's close, "worthless" for options); the trade closes
  automatically with its last leg and reopens if a leg is reopened.
- **Daily journal**: one row per trading day, built from end-of-day data each time the page opens:
  open / high / low / close P&L of the whole position, day P&L, best and weakest leg, underlying move, legs opened /
  closed, expiry alerts, max-loss / target hits - plus **your remark** for the day (saved when you leave the box).
  High / low P&L use each leg's day high / low, so they are the best / worst case (legs may not peak together).
- **Review**: followed the plan (yes / no), execution score (1-5 stars) and lesson learned.
- **List**: **Compact** (one line per trade: trade, symbol, strategy, start, days, P&L, return %, status) or **Detailed**
  (two lines with broker, legs, end date, day P&L, peak / worst and the latest note) - the switch is remembered; click any
  column to sort. Filters by status, strategy, broker, start-date and end-date range, free-text search (name, symbol,
  lesson, tags); KPIs.
- **Insights**: strategy leaderboard (win %, booked / open P&L, avg win / loss, profit factor, days held, profit given
  back from the peak), P&L by month with cumulative line, top winners / worst losers, plan vs no-plan, by leg type,
  broker, tag and symbol.
- **Lessons & notes**: every lesson and daily remark in one searchable place.
- **Diary**: one rich-text page per day. Headings, bold / italic / underline / strike, text colour and highlight, bullet
  and numbered lists, indent, quote, code, links (Ctrl+K), line, the time (⏱), and pictures - paste a screenshot
  straight in (large ones are scaled to 1400 px and kept inside the page). Saves by itself a second after you stop
  typing (Ctrl+S saves at once); an emptied page is deleted. Calendar (days with a page are blue), ‹ › or Alt+← / Alt+→
  for the previous / next day, date picker, and a search across all pages.
  **Notes** - pages with their own title, not tied to a day (rules, setups, playbooks, checklists): **+ New note** under
  the calendar, or type a title that is not a date at the top of a day page and press Enter - a new empty note opens
  (the day page keeps its text; a title that already exists opens that note; a date such as `10-Nov-26` jumps to that
  day). On a note, edit the title to rename it (titles are unique); 🗑 deletes it. Search covers days and notes.
- **Portfolio** (cash stocks): add each trade - date, broker, symbol, Buy / Sell, qty, avg price, trade ref, note.
  Holdings are worked out automatically with **weighted average cost**: a buy re-averages, a sell books
  realised P&L = (sell price − avg) × qty and leaves the average unchanged. Shown per broker (buttons at the top, with the
  open-holding count) or all brokers together: invested, current value and unrealised P&L at the latest close in the
  market module's `price_daily`, day's change, realised P&L, weight; closed positions on a tick box; click a holding to
  see its trades; edit / delete any trade (✕ asks once more).
  **Broker `RAX` = adjustment entry** (opening balance, transfer, bonus / split as a Buy at price 0, corrections): it
  changes qty and average like a buy, a RAX sell takes shares out at the average cost **without** realised P&L, and
  "Adjusts the holding at" picks the broker whose holding it changes (blank = its own "RAX adj" group).
  A holding sold below zero is flagged "sold > held"; a stock with no price in the market DB is counted at cost.

- **⤓ Export** (top bar, any tab): writes everything to a folder -
  `diary\YYYY-MM-DD.html` (one page per diary day, opens in a browser with its formatting and pictures),
  `notes\<title>_note<N>.html` (one page per note),
  `trades\<start date>_<name>_id<N>.json` (one file per trade: the trade, its legs and its daily journal),
  `portfolio.json` (portfolio trades + positions per broker) and `export.json` (when / what).
  Folder: `TRADE_DATA_DIR` in `web\.env` (default `C:\Users\Hp\ramsc-od\OneDrive\Data\appdata\trade`); you can type
  another one in the dialog (remembered in that browser). Exporting again rewrites only files that changed and removes
  the diary / trade files of days or trades deleted in the app; other files in the folder are never touched.

**Data**: tables `tbltradelog`, `tbltradelog_leg`, `tbltradelog_day`, `tbltradediary` (diary), `tbltradenote` (notes) and `tblportfolio_txn`
(portfolio trades) in rcstock (created on first use). F&O prices from
`tblfo` - valued at the **last traded price** (`lst`, NSE LastPric - what Dhan / ICICI show as LTP), NSE's closing price `cls` only
when the contract did not trade that day; cash prices from the market module's `security` + `price_daily`. Files: `trade.php` (page), `trade_api.php`
(JSON API), `trade_lib.php` (tables + daily P&L engine). P&L ignores brokerage and taxes.

## Backtests (`bt.php`)

`bt.php` is the hub: start a backtest, and list / open / compare / rename / delete saved runs. Each backtest is its own page `bt-<code>.php`, listed in `BT_TYPES` in `bt_lib.php`.
Every run is saved in `DB_NAME` (rcstock): `bt_run` (parameters and summary, JSON) and `bt_trade` (each trade, with its legs and day-by-day path), created on first use.

| File | |
|---|---|
| `bt.php` | the hub and its JSON (`?a=runs`, `?a=run&id=`, POST `rename` / `delete`); `bt.php?run=N`, `bt.php?compare=3,5` |
| `bt_lib.php` | tables, expiries, saving, summary stats, shared style |
| `bt_view.js` | the result view: KPIs, equity curve, by exit reason / weekday / expiry, every trade with its days, CSV, compare |
| `bt-ss.php` | **short straddle / strangle** |
| `bt-stdl.php` | **straddle tracker** (report, not saved): each day of the chosen expiries, the ATM straddle cost at the open, its value at the day close and at expiry (or the last day), and the underlying's move - indices from `tblyahoo`, stocks from `tblcm` EQ |

**bt-ss.php · short straddle / strangle**
- Entry at the open. ATM = call ≈ put at the open (or nearest previous close). **Sell** the CE *n* strikes above and the PE *n* below ATM (0 = straddle); **hedge** *h* > 0 buys the CE / PE *h* strikes beyond them.
- Credit = sold − bought premium at the open. **SL %** and **PT %** are % of that credit (0 = off).
- SL checked on: **High / Low by direction** (default: the worse of the underlying at its day high, with calls at their high and puts at their low, or at its day low), **extreme** (every sold leg at its high, bought at its low, at once), or **close only**. It fills at the SL level; a later day that opens beyond it fills at the open (*SL-gap*). PT exits at the close.
- **Intraday**: every day, open → close. **Hold to expiry**: one trade per expiry from its first day, exit at the expiry close; after SL / PT it waits for the next expiry.
- Days: **chosen expiries** (each from the day after the previous expiry; the previous monthly for a monthly), or **current week / current month** for every day From–To.
- P&L = (credit − exit value) × lot × lots − charges per leg × legs. End-of-day bhavcopy prices.
