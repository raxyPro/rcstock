# smart – hourly analysis + AI trade decisions (live and simulation)

Flask app in `trade\smart`. Reads hourly candles from `stockdata.tblcm_min` (src `ic`, tf `60`, filled by
`runag ic-intraday`). Trades are **only saved in the database** – placing them in the broker account is up to you.

## Run
```
cd C:\Users\Hp\Dropbox\AppDev\rcstock\trade\smart
smart.bat                      ->  http://127.0.0.1:5070   (smart.bat 5080 = other port)
```
First start creates the `sm_*` tables in `stockdata`. DB login comes from `Agent\.env` (DB_HOST, DB_USER, DB_PASS).
For the AI add one line to `libs\.env`:  `ANTHROPIC_API_KEY=...` (from console.anthropic.com).
Needs: `pip install flask pandas mysql-connector-python requests`

## Pages
| Page | What |
|---|---|
| Stocks | Pick a stock; list of stocks set for trade; **Clear all stocks for trade** (asks to confirm) |
| Stock | Day figures, hourly chart (candles, SMA50, RSI pane, your levels, trade arrows), auto analysis, **My analysis** notes, **Set for trade**, support / resistance (click the chart to fill the price) |
| Strategy | Master 1-hour strategy = the AI's system prompt. Every save is a new version (old ones viewable) |
| Live | Start / Stop trade, open trades (Close at a price / Cancel), latest decisions with reason, tokens and cost |
| Simulation | New simulation (name, start date, model) – one at a time; Start trade / Next candle; End; list of past ones |
| Day report | Per session and date: open at start of day, new, closed, cancelled, open at day end, overall summary, analysis snapshot, all decisions. Previous / next day |

## Auto analysis (Python, no AI) – `analysis.py`
1. **SMA50 bullish cross** – hourly close crosses above SMA50 (previous close <= SMA, this close > SMA); also
   candles since the last cross and close vs SMA %.
2. **SMA50 slope** – straight-line fit of hourly SMA50 over the last 10 trading days, % per day
   (label: Rising > 0.05, Falling < -0.05, else Flat).
3. **RSI last 10 hours** – RSI(14, Wilder): now, min, max, change, zone (30/50/70), levels crossed.

## How a candle is processed – `engine.py`
For each stock set for trade (and any stock with an open trade), at the close of each hourly candle:
1. analysis on candles up to that time only, saved per day (`sm_analysis`)
2. open trade: stop loss / target checked on the candle by the program (stop loss first if both;
   gap through the level = filled at the open)
3. AI decision: no trade -> BUY / WAIT; open trade -> HOLD / EXIT / UPDATE (stop loss / target)
4. program checks: long only, one open trade per stock, stop loss < close < target;
   entry = candle close, qty = `CAPITAL_PER_TRADE` // price

**Live**: after Start, checks `tblcm_min` every 60 s; works only on the latest trading date (earlier unprocessed
days are skipped, open trades carry on); a candle counts when its hour is over (last one at 15:30).
**Simulation**: clock starts at the start date; each press takes the next hourly candle.

## AI – `ai.py`
Claude API through `requests` (no extra package). Your strategy goes in the system prompt (cached); per call
the stock's last 30 hourly candles, the analysis, levels, your notes and the open trade. Answer is forced through
a `decide` tool (JSON). Settings at the top of `config.py`: `MODEL_LIVE = claude-sonnet-5-5`,
`MODEL_SIM = claude-haiku-5-5` (simulation lets you pick; **fake** = simple built-in rules, no cost).
About 5k tokens in / 300-500 out per call: Sonnet ~ $0.011, Haiku ~ $0.001 per stock per candle.

## Manual AI (copy / paste) – both live and simulation
Pick model **manual** (Live page selector, or when creating a simulation). It is also used automatically when
`ANTHROPIC_API_KEY` is missing or the API call fails. At each candle the program builds ONE prompt for all
waiting stocks (fixed rules + your strategy + each stock's data + the reply format) and stops on that candle:
1. **Copy prompt** -> paste into any AI chat  2. paste the reply (JSON `{"decisions":[...]}`) -> **Apply answer**.
Code fences / text around the JSON are fine; a stock missing in the reply = WAIT (HOLD if a trade is open).
**Skip candle** = all WAIT / HOLD. The next candle is processed only after the answer (live: within 60 s).
Entry price stays the close of the candle the prompt was built on, even if you answer later.

## Tables (stockdata)
`sm_stock` (for_trade, my_analysis) · `sm_level` (S/R) · `sm_strategy` (versions) · `sm_session` (live + simulations)
· `sm_trade` · `sm_analysis` (per session / stock / day) · `sm_decision` (every AI / program / user action, tokens, cost) · `sm_pending` (stocks waiting for a pasted answer)

## Change log
- 2026-11-07 – manual AI mode: copy the built prompt, paste the reply back; automatic when no API key / API fails;
  model selector on the Live page.
- 2026-11-07 – first version: stock page + chart + analysis, strategy, levels, live poller, simulation, day report.
  Tested on a local MariaDB with fake candles, fake rules and a mocked Claude API; not yet run on real data.
