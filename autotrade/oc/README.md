# Option chain · history and backtest (`autotrade\oc`)

Start the server, then open the page:

```
double-click oc\oc.bat          ->  http://localhost:8090/oc.php
```

`oc.bat` starts PHP's built-in server. It uses `php` from your PATH, or else `C:\xampp\php\php.exe`. PHP needs the `pdo_mysql` extension, the same one the market dashboard uses.

| Page | What it is |
|---|---|
| `oc.php` | **Option chain + backtest.** All the expiries of a symbol on any past date, on one page. You can trade from it, step through the days and see the P&L. |
| `oc_live.php` | the live chain snapshot (table `oc_live`) |
| `oc_order.php` | the ICICI F&O trade book (table `ictradefo`) with entry/exit tagging |

## Settings

All three pages read **`autotrade\.env`**: `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASS` and `DB_NAME`. The old `oc\app.config` is no longer needed.

- **Where the tables are found:** each page looks for its table (`tblfo`, `tblfodates`, `oc_live`, `ictradefo`) first in `FO_DB_NAME`, then in `DB_NAME`.
  - `FO_DB_NAME` defaults to `stockdata`, which is where the F&O loader (`Agent\ingest\eod_nse.py`) writes `tblfo`.
  - `DB_NAME` defaults to `rcstock`.
- **Optional extra lines in `autotrade\.env`:**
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
   - The strip shows the spot, every future, and every expiry trading that day. Click expiries to show or hide them; **near 4** is the default.
   - **Chains** shows one chain per expiry: OI with bars, change in OI, volume and price. The ATM row is highlighted and ITM is shaded.
   - **Strike × expiry** shows one table, strikes down and expiries across, with the CE and PE price for each. It is the view for calendars.
   - **Strikes ±N** sets how many strikes around the ATM are shown.
   - **Close / LTP** picks which bhavcopy price is used: the closing price, or the last traded price.
2. **Build a trade.**
   - Hover a price and press **B** (buy) or **S** (sell) to add that leg to the Ticket.
   - Or click a future in the strip.
   - Or use **Calendar spread**: type, strike (ATM by default), near and far expiry, lots, and long or short. It shows the net debit or credit, then **Add to ticket**.
   - In the ticket you can flip buy/sell, change lots, or type a different fill price. The default is that day's price.
3. **Place it.** **Place** saves the trade with that date as its entry day. To roll, choose **add to #N** to put new legs into an open trade, for example selling the next weekly after the near leg has expired.
4. **Step forward.** With ▶ or →, every trade is valued again on the new day.
   - **Each leg** shows its entry price, its price that day, and its P&L. **Each trade** shows its total, split into realised and open.
   - A leg past its expiry is valued at its expiry-day price (the settlement) and marked *expired*.
   - A contract with no row that day uses its last earlier price, marked *stale*.
   - Trades that start after the day you are looking at are hidden. A leg closed on a later day shows as open again if you step back.
5. **Close and review.**
   - **close** closes one leg at the day's price, and **close all** closes the whole trade. **undo** reopens a leg.
   - **P&L by day** draws the trade's P&L for every day from entry to the viewed day.

P&L is **gross**: lots × lot size × price change, with no brokerage or taxes. Prices are end-of-day bhavcopy prices, so a fill is the day's close (or LTP), not an intraday price.

## Files

| File | |
|---|---|
| `oc_lib.php` | settings from `autotrade\.env`, MySQL connection, table lookup across databases |
| `oc_api.php` | JSON API: dates, symbols, chain, trades, P&L path, place / close / delete |
| `oc.php` | the backtest page |
| `oc.bat` | starts the server and opens the page |
