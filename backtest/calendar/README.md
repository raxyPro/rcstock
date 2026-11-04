# backtest\calendar — calendar-spread backtester (EOD)

Sell the current-month option, buy the same strike in month+2 (next-to-next monthly expiry).
Calls and puts run as separate slots (one of each open at a time by default).

## Run

```
cd C:\Users\Hp\Dropbox\AppDev\rcstock\backtest\calendar
python run_calendar.py                          NIFTY, 1 Jan 2026 .. last day in tblfo
python run_calendar.py --symbol BANKNIFTY --from 2026-03-01 --to 2026-09-30
python run_calendar.py --set MIN_SCORE=0.4 --set TYPES=PE --set MOVE_STRIKES=3
python run_calendar.py --refresh                reload from MySQL (data is cached in cache\)
python run_calendar.py --synthetic              offline self-test, no database
```

Needs `pip install scipy pandas numpy mysql-connector-python` (scipy for brentq; without it a bisection fallback is used).

Output goes to `output\<yyyymmdd_hhmmss>_<symbol>\`:

| file | what |
|---|---|
| report.html | KPIs, equity curve, trades, entry blockers |
| summary.txt | the same in text, plus OI/volume percentiles to calibrate the liquidity filter |
| trades.csv | one row per closed calendar, with entry IVs/RV/score and exit reason |
| daily.csv | daily equity (realised + MTM on settlement), open positions |
| iv_history.csv | daily ATM near/far IV, term spread, RV, IV rank and percentile |
| candidates.csv | every candidate every day with each rule's pass/fail and the score |
| events.log | opens, closes, replacements, missing prices |

## Data

Shared code and settings still come from `rcstock\trade`: `trade\.env`, `trade\tdef\db.py`, `trade\backtest\costs.py`.


`stockdata.tblfo` (FO_DB_NAME in `trade\.env`; host/user/password via `tdef\db.py` rules — trade\.env first).
Only monthly expiries (those with a futures contract, `opt='XX'`) are loaded. Columns used:
dt, sym, opt, expdt, stk, cls, stlcls, oi, tvol, cash (underlying), lot.
Prices are settlement (`stlcls`), falling back to close when blank. The lot is read per day from the data.

## Rules (all in cal_config.py)

**Pricing** — Black-76, r = 6.5%, IV by brentq. Each leg uses its own expiry's futures as F
(`IV_FORWARD=near` uses near futures for both). RV = 20-day log-return stdev × √252 on the underlying.
ATM = near-month futures rounded to the strike step.

**Entry** (checked daily from START; all must pass; per candidate = ATM ±2 strikes × CE/PE)
1. near IV ≥ far IV (same strike)
2. ATM far IV rank ≤ 50 over the last 60 days (needs 20 days of history)
3. near IV > RV
4. near DTE 15–35 calendar days
5. OI and volume minimums on both legs
6. no event (EVENTS) within 3 days ahead

**Score** = flat-market P&L to the planned time exit (F and IVs unchanged, after costs and slippage) ÷ debit
\+ 0.5 × (nearIV − farIV)/farIV + 0.5 × (nearIV − RV)/RV. Best passing candidate per type is entered if score ≥ MIN_SCORE.

**Management** (daily, on settlement) — time exit 2 trading days before near expiry; stop −35% of debit;
target +45%; move exit when near futures moves > 1.5 strikes (`MOVE_BASIS=entry`: from its price at entry;
`strike`: from the strike). After a move exit the same type may re-enter that day if all filters pass.
Replace: after 3 days held, roll into a better candidate if its score ≥ holding score + switching cost/new debit + 0.10.

**Costs** — `trade\backtest\costs.py` per order (₹20, STT 0.1% sell, exchange, SEBI, stamp on buy, 18% GST),
plus ₹1/unit slippage per fill.

## Event dates

Union Budget 1 Feb 2026; RBI MPC 6 Feb, 8 Apr, 5 Jun, 5 Aug, 7 Oct, 4 Dec 2026, 5 Feb 2027;
state election results 4 May 2026. Add more in `EVENTS` in cal_config.py.
