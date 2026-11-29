# rcstock / libs — broker libraries

Reusable broker libraries for rcstock, all built the same way:

- **One library file per broker:** `srvBreeze.py` (ICICI Direct), `srvDhan.py` (Dhan), `srvZerodha.py` (Zerodha Kite), plus `srvYahoo.py` for Yahoo Finance (read-only, no login).
- **One profile file:** `broker.config`. **One daily login:** `login.bat`.
- **A REST API per broker:** `api_<broker>.py`. **A remote test per broker:** `test_api_<broker>.py`.

Older libraries were moved to `archive30Oct26\` on 30-Oct-2026 and are being brought back gradually.

## Files

| File | Purpose |
|---|---|
| `broker.config` | JSON: one entry per broker account (`ic-rax`, `ic-ray`, `ic-rita`, `ic-jigu`, `ic-llp`, `dhan-rax`, `zerodha-rax`, `yahoo`) |
| `.env` | Secrets (API keys, access tokens, REST API keys). **Never share or commit** (git-ignored). |
| `srv_env.py` | Loads `.env` (`rcstock\.env`, then `libs\.env`, then `~\.rcstock.env`) |
| `broker_cfg.py` | Reads `broker.config`, resolves `${VAR}` from `.env`, stores session state |
| `broker_session.json` | Auto-written by login: session token + expiry per profile |
| `broker_api.py` | Shared code: date parsing, the Flask API factory, `BrokerClient` |
| `login.py` / `login.bat` | Login, status list and health test for every broker |
| `srvBreeze.py` / `srvDhan.py` / `srvZerodha.py` / `srvYahoo.py` | Broker / data libraries |
| `api_breeze.*` / `api_dhan.*` / `api_zerodha.*` / `api_yahoo.*` | REST APIs (ports 5055 / 5056 / 5057 / 5058) |
| `api_test_base.py`, `test_api_breeze.py`, `test_api_dhan.py`, `test_api_zerodha.py`, `test_api_yahoo.py` | Remote API tests (read-only, never place orders) |
| `.cache\` | Daily Dhan scrip master and Kite instrument lists (auto-downloaded) |
| `nse_fetch_missing.py` | Downloads missing NSE CM + FO bhavcopies (UDiFF zips) to `OneDrive\Data\nseFiles\<year>\`: `python libs\nse_fetch_missing.py [START END]`, default last 10 days. `runag eod` then loads them. |

## Setup

```bat
pip install breeze-connect dhanhq kiteconnect yfinance flask pandas numpy requests
```

The `.env` names are referenced from `broker.config`:

```ini
IC_RAX_API_KEY=...          IC_RAX_API_SECRET=...           # ICICI Breeze
DHAN_RAX_CLIENT_ID=...      DHAN_RAX_ACCESS_TOKEN=...       # Dhan (token expires; login.bat renews it)
DHAN_RAX_APP_ID=            DHAN_RAX_APP_SECRET=            # optional: Dhan API-key login
ZERODHA_RAX_API_KEY=...     ZERODHA_RAX_API_SECRET=...      # Zerodha Kite Connect
BREEZE_API_TOKEN=...        # REST API key for api_breeze
BROKER_API_TOKEN=...        # REST API key for api_dhan / api_zerodha (and fallback for breeze)
```

Each API looks for `<BROKER>_API_TOKEN` first, then `BROKER_API_TOKEN`. Hosts and ports can be set with `<BROKER>_API_HOST` and `<BROKER>_API_PORT`.

## broker.config

```json
"dhan-rax":    { "broker": "dhan", "name": "Rax - Dhan",
                 "client_id": "${DHAN_RAX_CLIENT_ID}", "access_token": "${DHAN_RAX_ACCESS_TOKEN}",
                 "app_id": "${DHAN_RAX_APP_ID}", "app_secret": "${DHAN_RAX_APP_SECRET}",
                 "allow_trading": false },
"zerodha-rax": { "broker": "zerodha", "name": "Rax - Zerodha Kite",
                 "api_key": "${ZERODHA_RAX_API_KEY}", "api_secret": "${ZERODHA_RAX_API_SECRET}",
                 "allow_trading": false }
```

- **`allow_trading: false`** blocks every trade call (place / modify / cancel / square-off / GTT / funds) for that account. It is on only for `ic-rax` today.
- **rcstock market** uses this library for Zerodha (profile `zerodha-rax`): it has no login of its own, so `login.bat zerodha-rax` here is the one daily Kite login for market and libs. (`share_token_file` is no longer needed and was removed on 31-Oct-2026.)
- **Add an account:** add a block here plus its keys in `.env`.

## Login and sessions

| Broker | Command | Session valid |
|---|---|---|
| ICICI Breeze | `login.bat ic-rax` opens the ICICI login; paste the redirect URL (`…apisession=`) or the token. `login.bat ic-rax 55728147` also works. | today |
| Dhan | `login.bat dhan-rax` asks you to paste a new token from web.dhan.co (Enter keeps the current one). `login.bat dhan-rax renew` renews before expiry. `login.bat dhan-rax <token>` registers a token directly. API-key login is used automatically when `app_id` / `app_secret` are set. | until the expiry inside the token |
| Zerodha | `login.bat zerodha-rax` opens the Kite login; paste the redirect URL (`…request_token=`) | until 06:00 next day |
| Yahoo | no login; `login.bat yahoo test` checks Yahoo is reachable | always |

```bat
login.bat list                     :: every profile: keys ok/missing, session valid until
login.bat dhan-rax test            :: health check: keys -> session -> live read-only calls
login.bat all test                 :: test every profile          (exit code 0 = OK, 2 = failed)
login.bat breeze | dhan | zerodha | yahoo  :: log in / test one broker's profiles (add "test")
```

## Using the libraries in Python

The same pattern works for every broker:
- **Parameters** use the SDK's own names.
- **Dates** can be any common format.
- **List results** come back as DataFrames with short column names; single records come back as dicts.
- **`raw=True`** returns the SDK response untouched.
- **`call(name, **params)`** is the generic form of every method.
- **`functions()`** lists every call with its parameters.

### Breeze

```python
from srvBreeze import SrvBreeze
b = SrvBreeze("ic-rax")
b.funds();  b.portfolio_positions()
b.option_chain(stock_code="NIFTY", exchange_code="NFO", product_type="options",
               expiry_date="2026-11-03", right="call")
b.historical(interval="1day", from_date="2026-10-01", to_date="2026-10-30",
             stock_code="RELIND", exchange_code="NSE", product_type="cash")
b.contract_quote("NIFTY|2026-11-03|24000|Put")                 # rcstock contract string
b.place_contract_order("NIFTY|2026-11-03|24000|Put", "sell", 75)
```

### Dhan

```python
from srvDhan import SrvDhan
d = SrvDhan("dhan-rax")
d.fund_limits();  d.holdings();  d.positions()                  # positions get a 'cont' column
d.order_list();  d.trade_book();  d.ledger(from_date="2026-10-01", to_date="2026-10-30")
d.ltp(securities={"IDX_I": [13], "NSE_EQ": [2885]})            # raw Dhan security ids
# helpers (names instead of security ids - Dhan scrip master cached daily)
d.security_id("RELIANCE")                     # ('NSE_EQ', '2885', 1)
d.expiries("NIFTY")                           # ['2026-11-03', ...]
d.chain("NIFTY")                              # nearest expiry, one row per strike: ce_* / pe_* columns
d.history("RELIANCE", "2026-10-01", "2026-10-30")              # interval="day" | 1 | 5 | 15 | 25 | 60
d.contract_quote("NIFTY|2026-11-03|24000|Call")                # ltp, bbp/bop from depth
d.all_trades("2026-10-01", "2026-10-30")                       # every page of trade_history
d.place_contract_order("NIFTY|2026-11-03|24000|Call", "sell", 75)   # LIMIT @ best bid, product MARGIN
```

Dhan allows 1 option-chain call every 3 seconds.

### Zerodha

```python
from srvZerodha import SrvZerodha
z = SrvZerodha("zerodha-rax")
z.user_profile();  z.margins(segment="equity");  z.holdings();  z.positions()   # book="day" for day book
z.orders();  z.trades()
z.ltp(instruments="NSE:RELIANCE,NSE:NIFTY 50");  z.quote(instruments=["NFO:NIFTY26NOVFUT"])
# helpers (Kite instrument list cached daily)
z.instrument("NIFTY|2026-11-25|0|Fut")        # tradingsymbol, instrument_token, lot_size, key
z.expiries("NIFTY")                           # future expiries   (kind="OPT" for option expiries)
z.history("RELIANCE", "2026-10-01", "2026-10-30")              # interval: minute | 5minute | ... | day
z.contract_quote("NIFTY|2026-11-25|24000|Put")
z.place_contract_order("NIFTY|2026-11-25|0|Fut", "buy", 75)    # LIMIT @ best ask, product NRML
```

Kite's `profile` call is named `user_profile` here, because `z.profile` holds the profile key.

### Yahoo Finance (yfinance, read-only, no login)

```python
from srvYahoo import SrvYahoo
y = SrvYahoo()                                     # profile "yahoo"; default exchange NSE
# symbols: 'RELIANCE' -> RELIANCE.NS, exchange="BSE" -> .BO, exchange="US" -> AAPL as-is,
#          NIFTY / BANKNIFTY / SENSEX / FINNIFTY / INDIAVIX -> Yahoo index codes, '^NSEI', 'USDINR=X' as-is

# prices
y.quotes("NIFTY,RELIANCE,TCS")                     # last, prev close, change %, day/52w range, market cap
y.prices("TCS", period="1y", indicators=True)      # OHLCV + rsi14, ma20/50/100/200, Bollinger (old srv_yahoo set)
y.history(symbol="RELIANCE", start="2026-01-01", end="2026-10-30", interval="1d")   # end is inclusive
y.download(symbols="TCS,INFY,HCLTECH", period="6mo")                               # many symbols, long format
y.dividends(symbol="ITC");  y.splits(symbol="ITC");  y.shares_full(symbol="TCS", start="2024-01-01")

# fundamentals
y.fundamentals("RELIANCE")     # one dict: pe, fwd_pe, pb, ps, peg, ev_ebitda, roe, roa, margins, revenue,
                               # rev/eps growth, eps, book value, div yield, payout, debt/equity, fcf,
                               # current/quick ratio, beta, 52w, dma50/200, holdings %, analyst target
y.compare("TCS,INFY,WIPRO,HCLTECH")                            # fundamentals side by side (screening)
y.financials("INFY", statement="all", freq="quarterly")       # income + balance + cash flow, one row per period
y.income_stmt(symbol="TCS", freq="trailing");  y.balance_sheet(symbol="TCS");  y.cash_flow(symbol="TCS")
y.info(symbol="HDFCBANK")                                      # all 150+ Yahoo fields
y.valuation(symbol="TCS");  y.isin(symbol="TCS");  y.sustainability(symbol="TCS")

# earnings, analysts, ownership
y.calendar(symbol="INFY");  y.earnings_dates(symbol="INFY", limit=8);  y.earnings_history(symbol="INFY")
y.earnings_estimate(symbol="INFY");  y.revenue_estimate(...);  y.eps_trend(...);  y.eps_revisions(...)
y.growth_estimates(...);  y.analyst_price_targets(...);  y.recommendations(...);  y.upgrades_downgrades(...)
y.major_holders(symbol="RELIANCE");  y.institutional_holders(...);  y.mutualfund_holders(...)
y.insider_transactions(...);  y.insider_purchases(...);  y.insider_roster_holders(...)

# options, funds, news, market
y.options(symbol="AAPL", exchange="US");  y.option_chain(symbol="AAPL", exchange="US")   # calls + puts, 'right'
y.funds_data(symbol="NIFTYBEES");  y.news(symbol="RELIANCE", count=10)
y.search(query="tata motors");  y.sector(key="technology");  y.industry(key="software-infrastructure")
y.market(market="in");  y.screen(query="day_gainers")
```

Things to know about Yahoo:
- **Shapes:** statements come back as one row per period with snake_case line items (`total_revenue`, `net_income`, ...).
- **Coverage for Indian stocks:** option chains and holder details are mostly available for US stocks only.
- **Rate limits:** Yahoo limits how fast you can call it. On a rate-limit error, wait a minute; `compare()` already pauses between symbols.

### Short column names

Every broker maps its own names onto the same rcstock short names:

| short | meaning | Breeze | Dhan | Zerodha |
|---|---|---|---|---|
| `sym` / `ic_sym` | symbol | stock_code → ic_sym | tradingSymbol | tradingsymbol |
| `qty` | quantity | quantity | quantity (`net_qty` = netQty) | quantity |
| `avg` | average price | average_price | averageTradedPrice / avgCostPrice | average_price |
| `ltp` | last price | ltp | last_price / lastTradedPrice | last_price |
| `bbp` / `bop` | best bid / ask | best_bid_price / best_offer_price | depth buy/sell [0] | depth buy/sell [0] |
| `oid` | order id | order_id | orderId | order_id |
| `side` / `act` | buy / sell | action → act | transactionType | transaction_type |
| `prd` | product | product_type | productType | product |
| `pl` | P&L | pnl | `unrelpl` / `realpl` | pnl |
| `cont` | rcstock contract `SYM\|YYYY-MM-DD\|STRIKE\|Call/Put/Fut` | added | added (positions) | via `instrument()` |

The full maps are in the `COLMAP` dictionary inside each `srv<Broker>.py`.

## REST APIs

```bat
api_breeze.bat     :: http://127.0.0.1:5055
api_dhan.bat       :: http://127.0.0.1:5056
api_zerodha.bat    :: http://127.0.0.1:5057
api_yahoo.bat      :: http://127.0.0.1:5058          (--host 0.0.0.0 --port NNNN to change)
```

| Method | URL | Notes |
|---|---|---|
| GET | `/health` | no auth |
| GET | `/<broker>/functions` | all calls + helpers, kind, parameters |
| GET | `/<broker>/profiles` | profiles of that broker + session status |
| GET | `/<broker>/<profile>/<function>?param=value` | read calls and helpers |
| POST | `/<broker>/<profile>/<function>` (JSON body) | trade calls (POST required) |

- Header `X-API-Key` is required everywhere except `/health`.
- Dict or list parameters in a GET query are sent as JSON, for example `securities={"NSE_EQ":[2885]}`.
- Add `raw=1` for the SDK response.
- HTTP codes: `401` no or expired session, or a bad key · `403` trading disabled · `404` unknown profile or function · `405` a trade call made with GET.

### Remote clients (same method names as the libraries)

```python
from srvBreeze import BreezeClient;   b = BreezeClient("http://127.0.0.1:5055", "ic-rax")
from srvDhan import DhanClient;       d = DhanClient("http://127.0.0.1:5056", "dhan-rax")
from srvZerodha import ZerodhaClient; z = ZerodhaClient("http://127.0.0.1:5057", "zerodha-rax")
from srvYahoo import YahooClient;     y = YahooClient("http://127.0.0.1:5058")
d.positions();  d.chain(symbol="NIFTY");  z.history(symbol="RELIANCE", from_date="2026-10-01", to_date="2026-10-30")
```

Remote calls use keyword arguments (`d.chain(symbol="NIFTY")`). The API key is read from `.env`, or pass `token=`.

### Remote API tests

```bat
api_dhan.bat                       :: window 1 - leave running
python test_api_dhan.py            :: window 2 - options: --profile dhan-rax --url ... --quiet
```

Each test checks:
- **The server:** health, that a missing key is refused, the profiles list and the functions list.
- **10–15 real read calls,** with timings and a short data preview. The Dhan test, for example, covers funds, positions, trades, ledger, LTP/OHLC, the nearest NIFTY chain and an ATM contract quote.
- **Safety:** a GET on `place_order` returns 405, an unknown function or profile returns 404, and `place_order` on a profile with trading off returns 403.

No order is ever sent. The exit code is 0 when everything passes.

## Old code compatibility

`archive30Oct26\ic\ic_key.py` `getBreezeKey("icRax")` uses the `login.bat` session first, then the old `ic.config` flow. `ic_key.py.bak` still contains the old keys, so delete it once it is no longer needed.

## Adding another broker

1. Add profiles with `"broker": "<name>"` in `broker.config`.
2. Create `srv<Broker>.py` following `srvDhan.py`. Define `BROKER`, `FUNCTIONS`, `COLMAP`, a class with `call()`, `HELPERS`, `SERVICE`, `Error` / `SessionError` / `TradingDisabled`, and `functions()`.
3. `api_<broker>.py` is then 5 lines: `broker_api.create_app(srv<Broker>)`.
4. Add `login_<broker>()` to `LOGIN` in `login.py`, then write `test_api_<broker>.py` using `api_test_base.main`.
