# rcstock folio

Portfolios for yourself, family and clients, sitting on top of the **market** module.

- Clients (name, email, phone; Self / Family / Client), each with any number of portfolios.
- Holdings are entered simply: **stock or mutual fund, date, quantity, price, remark**.
  Buying the same stock or fund again adds a new numbered **lot (#1, #2, #3 …)**, so you see
  what was bought when and at what price. Stocks can be NSE or BSE.
- Analysis: invested, value, gain, day change, **XIRR**, the same money in **Nifty 50** on the
  same dates, per-lot CAGR, allocation by sector, size (large / mid / small cap) and holding.
- **Technical review** of every stock, read from market's tables as of any day: price vs
  the 50 SMA on daily / weekly / monthly bars and the daily 200 SMA, distances from the 20/50/200 SMA,
  RSI(14) on all three timeframes, 52-week high / low, candlestick patterns, your six deal-scanner
  hits in the last 10 sessions, and flags (overbought / oversold, below weekly + monthly 50 SMA,
  far from high, big loss on cost). Log your own verdict (Hold / Add / Trim / Exit / Watch) + note.
- **Notes** on a client, a portfolio or a single holding; tick "In client report" to include them.
- **Client reports**: pick portfolios, date and options, write a message, preview, save,
  **email it** (SMTP) or print it to PDF. Every report is kept exactly as sent.

## How it sits on market

```
rcstock/
  market/   prices, bars, indicators, patterns, scans, chart   (unchanged)
  folio/    clients, portfolios, lots, notes, reports           (this folder)
```

- Same database (`rcstock`), same login: folio reads `market/.env`. Its own tables all start
  with `folio_`. folio **reads** market's tables and never writes them, except one thing:
- every held stock is put in market's watchlist **FOLIO – Portfolio holdings**. That makes it part
  of market's universe, so `market all` downloads its prices and builds its bars, indicators,
  patterns and scans. A stock no longer held anywhere is taken off that list.
- The folio pages use market's `web/lib.php` (database, search, formatting), its stylesheet and
  its chart, so both dashboards look and chart the same.

## Set up (once)

```
cd rcstock\folio
pip install -r requirements.txt        (already there if market runs)
copy .env.example .env                 then fill in mail settings (optional)
folio init-db                          creates the folio_ tables in rcstock
folio mf                               loads every AMFI fund (needed to add fund lots)
folio web                              opens http://localhost:8086
```

Add `rcstock\folio` to PATH (like market) to type `folio …` anywhere, or run `python run.py …`.

## Daily

```
market all        prices + bars + indicators + scans (includes the FOLIO list)
folio mf          latest fund NAVs, and NAV history for any newly added fund
```

## Commands

| command | does |
|---|---|
| `folio init-db` | create / update the folio tables (safe to re-run) |
| `folio web [--port 8086]` | start the folio pages |
| `folio mf` | AMFI fund list + latest NAV; NAV history from the first buy date for funds you hold |
| `folio mf --history` | only the NAV history step |
| `folio mf --file` | read `folio/data/NAVAll.txt` instead of downloading |
| `folio sync` | rebuild the FOLIO watchlist from the holdings (normally automatic) |
| `folio status` | clients, lots, and what is waiting for prices or NAVs |

## Pages

| page | |
|---|---|
| Clients | everyone with totals; add a client (creates their first portfolio) |
| Client | portfolios with value / gain / XIRR / Nifty comparison, notes, reports, contact details |
| Portfolio | add a lot (stock or fund), holdings with lots (click "n lots"), edit / delete lots, allocation, notes |
| Technical review | indicators per stock as of any day, flags, your verdict log |
| Client report | build, preview, save, send; Reports lists every saved / sent one |
| Funds | fund search, NAV status of held funds, enter a NAV or a fund by hand |

Every page has **Values as of**: pick a past day to see the portfolio, review and report as they
were then (lots bought later are left out).

## Mutual funds

- The fund list and daily NAVs come from AMFI (`NAVAll.txt`); NAV history for funds you hold comes
  from api.mfapi.in (free, no key). Both are downloaded by `folio mf`.
- If a download is blocked, save https://www.amfiindia.com/spages/NAVAll.txt into `folio/data/`
  and run `folio mf --file`, or enter NAVs on the Funds page.
- market has no indicators for funds, so funds are reviewed on returns only.

## Email

Fill the SMTP lines in `folio/.env`. PHP needs `extension=openssl` enabled in php.ini (same file
where `pdo_mysql` is enabled). For Gmail / Google Workspace use an App Password, not your login
password. Without mail settings you can still save reports and print them to PDF.

## Notes

- Values use the last close on or before the chosen day (fund: last NAV). A stock added today has
  no price until the next `market all`; until then it is shown at cost and marked "waiting".
- XIRR is shown once the first buy is at least 3 months old; CAGR per lot after one year.
- Weekly / monthly indicator values for a past day use the stored bar of that week / month.
- Deleting a lot keeps the other lots' numbers; the next buy gets the highest number + 1.
