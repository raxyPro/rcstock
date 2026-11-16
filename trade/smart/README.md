# smart – hourly analysis + AI trade decisions (live and simulation)

Flask app in `trade\smart`. Reads hourly candles from `stockdata.tblcm_min` (src `ic`, tf `60`, filled by
`runag ic-intraday`). Trades are **only saved in the database** – placing them in the broker account is up to you.

## Run
```
cd C:\Users\Hp\Dropbox\AppDev\rcstock\trade\smart
start.bat                      ->  starts the app and opens http://127.0.0.1:5070 in the browser
smart.bat                      ->  app only (no browser);  start.bat 5080 / smart.bat 5080 = other port
```
First start creates the `sm_*` tables in `stockdata`. DB login comes from `Agent\.env` (DB_HOST, DB_USER, DB_PASS).
**AI keys go in `trade\smart\.env`** (template: `env.template`): `GEMINI_API_KEY=` (Google, free tier from
aistudio.google.com), `OPENROUTER_API_KEY=` (openrouter.ai, models named `or:<model id>`) and / or
`ANTHROPIC_API_KEY=` (Claude). Restart smart after a change. A model whose key is
missing shows "(no key - manual)" and uses the copy / paste mode.
Needs: `pip install flask pandas mysql-connector-python requests`

## Pages
| Page | What |
|---|---|
| **Agents** | Rule-based agents, live + test (see "Agents" below). The AI pages below are kept as **AI Desk** |
| Stocks | Pick a stock; list of stocks set for trade; **Clear all stocks for trade** (asks to confirm) |
| Stock | Left pane: all stocks grouped Open positions / Set for trade / Other, with marks (green dot = for trade, L = live open, S = simulation open, ? = waiting AI answer), filter box, 'only for trade / open', arrow keys up/down to move. Day figures, hourly chart (candles, SMA50, RSI pane, your levels, trade arrows), auto analysis, **My analysis** notes, **Set for trade / Remove from trade** button (top right), support / resistance (click the chart to fill the price) |
| Stock: Export for AI | Last 1-6 months: hourly OHLCV + SMA50 + RSI14 per candle, daily auto-analysis line, latest analysis, levels, notes, with a ready question at the top (good / not good for 1-hour trading, simulate patterns, best rules). **Copy to clipboard** or **Download .txt** (`export.py`) |
| Strategy | Master 1-hour strategy = the AI's system prompt. Every save is a new version (old ones viewable) |
| Live | Start / Stop trade, open trades (Close at a price / Cancel), latest decisions with reason, tokens and cost |
| Simulation | New simulation (name, start date, model, **stocks: tick boxes for all stocks** with all / none / set-for-trade / filter) – one at a time; Start trade / Next candle; End; list of past ones |
| Day report | Per session and date: open at start of day, new, closed, cancelled, open at day end, overall summary, analysis snapshot, all decisions. Previous / next day |

## Agents (rule-based, no AI) – menu **Agents**
An agent = **name + strategy file + parameter file**, both in `trade\smart\agents\`:
`agenthr.py` (agentTradeHour, description at the top of the file is shown in smart) + `agenthr.json` (every number).
Create several agents (also several with the same .py and different .json: copy the json, change stocks / numbers).

| | LIVE (green) | TEST (orange) |
|---|---|---|
| Start | **Start** / **Stop** per agent; several can run | pick from / to date (empty to = latest), **Run test** |
| Data | polls `tblcm_min` every `live.poll_seconds`, each new **closed** hourly candle from the latest trading day | replays the period in the background (warm-up days before it for the SMA) |
| Storage | one permanent live run per agent (carries on after Stop / Start; "Clear live data" to reset) | a new run each time; delete with x |

Both write alerts (`ag_alert`) and trades (`ag_trade`) only to the database – nothing goes to the broker.
Run page: **Alerts** (filter by type / stock / day, click = chart), **Trades** (manual **Close** at a price = profit
booking), **Stocks - last candles** (date, time, OHLC, volume, chg % vs previous hour; click = last 10 candles).
Chart: candles, SMA, your S / R lines, alert circles, entry arrows, exit squares.

**agenthr rules** (agreed 10-Nov-2026) - **alerts only, no auto trade, no auto exit**. Each alert has a price box +
**Buy / Sell** (live: pre-filled with the latest close, trade time = latest candle; test: the alert candle close / time);
one open trade per stock per run; close manually. Alerts (15:15 ignored):
SR_BREAK first candle with its BODY above your resistance / below your support (S1 S2 R1 R2);
SMA_TOUCH lower shadow on the 50 SMA with body above (support) / upper shadow with body below (resistance), candle
range >= 1 %; MOVE close >= 1 % vs previous close (09:15 skipped; switched off 10-Nov: move.enabled false); RANGE (high - low) / close >= 1.5 % (switched off 10-Nov: range.enabled false);
patterns HAMMER (only at / below the 50 SMA: low <= SMA + 0.10 %, `hammer.only_below_or_on_sma`), HANGING_MAN, SHOOTING_STAR, INVERTED_HAMMER, DOJI with range >= `candle_min_range_pct` (1 %),
direction from the 5 candles before. Every number in `agenthr.json`.
Strategy file interface (to write new agents): see the top of `agent_engine.py`.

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
- 2026-11-10 – Test-run charts continue to the latest candle; a dashed orange "TEST END" line marks the end of the
  test period (candles after it are only for viewing, no alerts / trades there).
- 2026-11-10 – agenthr = alerts only: S/R body break (both sides), SMA touch with 1 % range, move 1 %, new RANGE 1.5 %,
  all patterns with 1 % range; SMA cross alerts dropped; Buy / Sell on every alert (run page and chart), manual close.
- 2026-11-10 – Stocks page: groups from `stock_groups.json`, per-row SMA cross status, my assessment + 2 supports /
  2 resistances with Save per row; error row when a stock has no hourly candles.
- 2026-11-10 – Agents: the 15:15 candle is ignored completely (`data.ignore_times`, default ["15:15"]; last hourly
  candle = 14:15 like TradingView) - no alerts, not in SMA / RSI, not on agent charts. Agent chart: copy symbol,
  previous / next stock (also Shift + arrow keys), click a candle = O H L C, change points / %, RSI 14, SMA, volume;
  volume and RSI 14 panes. Alert list: copy icon next to each symbol.
- 2026-11-09 – agenthr: global `alerts.candle_min_range_pct` (default 1 %) - small candles no longer make pattern signals.
- 2026-11-09 – agenthr: hammer / shooting-star shapes trade either side by prior trend (+ HANGING_MAN, INVERTED_HAMMER),
  new long-legged DOJI (after fall LONG, after rise SHORT), 15:15 skipped for all; json `after_fall` / `after_rise` /
  `prior_trend_bars` per pattern. One open trade per stock (unchanged).
- 2026-11-09 – **Agents**: agent framework (`agent_engine.py`, `agents_web.py`, tables `ag_agent ag_run ag_alert ag_trade`),
  first agent `agents\agenthr.py` + `agenthr.json`; live and test runs kept apart; AI pages moved under "AI Desk" (unchanged).
- 2026-11-08 – Several simulations at once (tab per active simulation, "+ New simulation" tab opens the form);
  decision panel: Reject only drops the proposal (stock stays for another model / paste), new "No trade" button
  finishes a stock (WAIT / HOLD); prompt size (characters and ~tokens) next to every copy-prompt link; page returns
  to the decision panel after each click.
- 2026-11-08 – Simulation review mode (no more hanging): Next candle only moves the candle (analysis + SL/target, no
  AI). Then per stock: Ask model (runs in the background with progress + Stop; ask another model to compare),
  or copy the prompt (one stock / all) and paste the reply. Every answer is a PROPOSAL - Accept (applies it) or
  Reject (WAIT / HOLD). Next candle once all stocks are decided. Live uses the same panel when it needs you.
- 2026-11-08 – OpenRouter: models `or:<id>` (key `OPENROUTER_API_KEY`); `or:openrouter/free` picks any free model,
  the model that answered is kept in the decision JSON; real cost from OpenRouter saved. Add more ids in `PRICES`.
- 2026-11-08 – Google Gemini models (key `GEMINI_API_KEY` in `trade\smart\.env`, free tier paced 7 s per call,
  one retry on "too many requests"); simulation default model gemini-3.5-flash; simulation picks its own stocks
  (tick boxes, stored in `sm_session.stocks`; live still uses the stocks set for trade).
- 2026-11-08 – Export for AI on the stock page (copy / download last N months with analysis and the question).
- 2026-11-08 – Set for trade / Remove from trade is now a button (saving notes no longer changes it).
- 2026-11-08 – stock page left pane (stock list with for-trade / open position / AI-answer marks); fixed chart
  time axis (dates were wrong with newer pandas).
- 2026-11-07 – manual AI mode: copy the built prompt, paste the reply back; automatic when no API key / API fails;
  model selector on the Live page.
- 2026-11-07 – first version: stock page + chart + analysis, strategy, levels, live poller, simulation, day report.
  Tested on a local MariaDB with fake candles, fake rules and a mocked Claude API; not yet run on real data.
