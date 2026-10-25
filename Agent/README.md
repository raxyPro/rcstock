# Agent — RCPro trading & data agents

Run jobs through one entry point:

```
runag list                  # all jobs
runag ic-token <token>      # daily ICICI Breeze login
runag eod                   # load NSE bhavcopy
runag trade-sync 2026-10-01 2026-10-14
runag cal-deals             # deal scanners -> HTML in output/deals/
runag bt-sma15 --tf 1h      # Nifty SMA crossover backtest -> HTML in output/backtest/
```

**Full command reference with options and examples: [COMMANDS.md](COMMANDS.md)**

Jobs that place live orders (`credit-spread`, `iron-condor`) ask you to type YES (or pass `--yes`).
Every run is logged to `logs/run_agent.log`. Scripts can still be run directly, e.g. `python ingest/eod_nse.py`.

Secrets: `Agent/.env` (Dhan, Breeze, remote SSH) and `rcstock/.env` (DB_PASS, LIVE_DB_PASS for libs/srv_*).

| Folder | What lives here |
|---|---|
| `ingest/` | Load market data & trade books into MySQL (NSE bhavcopy, Dhan, ICICI Breeze, Yahoo, Downloads sweep) |
| `deals/` | F&O deal finders: calendar, single-symbol calendar, ATM spreads, cash-fut, option sell/buy, hedged futures, long straddles; shared helpers in `dealkit.py`; `deals/excel/` has the Excel deal viewer |
| `scanners/` | Reports & screens (OI/option chain, smart-money, EOD screens, one-stock) |
| `review/` | Trade / option position P&L review |
| `trading/` | Live & automated trading (credit-spread bot, iron condor, day agent) + their state files |
| `backtest/` | Strategy backtests (SMA crossover on any timeframe, straddle, SIP, CSP, H&S) |
| `web/` | Flask apps: `oc_viewer/` (option chain), `runner/` (day-task file viewer), `backtest_viewer.py` |
| `common/` | Shared helpers used by several scripts (`trade_cost.py`) |
| `tools/` | Utilities (ICICI Breeze token refresh, zip builder, PDF tests) |
| `notebooks/` | Jupyter notebooks |
| `docs/` | Notes, prompts, schema SQL, process docs |
| `data/` | Small reference data (query.sql, notes.sqlite) |
| `output/` `logs/` `temp/` | Generated files — git-ignored |
| `secrets/` `.env` | Keys & credentials — git-ignored (`.env.example` lists the variables) |
| `archive/` | Dead / superseded code kept for reference |

## agent_env.py
`import agent_env` loads `.env`, adds `rcstock/libs` and `libs/dhan` to `sys.path`, and gives
`AGENT_DIR, RCSTOCK_DIR, LIBS_DIR, OUTPUT_DIR, LOG_DIR, TEMP_DIR`.
Optional `.env` overrides: `DOWNLOAD_DIR`, `NSE_FILES_DIR`, `TRADING_DIR`.

## Old → new names (Oct 2026 reorg)
| Old | New |
|---|---|
| `data/agent_eod_data.py` | `ingest/eod_nse.py` |
| `data/agent.dhan.py` | `ingest/dhan_eod.py` |
| `data/agent_data_dh.py` | `ingest/dhan_trades.py` |
| `data/agent_data_ic.py` | `ingest/ic_option_chain.py` |
| `data/agent_yahoo.py` | `ingest/yahoo_db.py` |
| `agent_yahoo.py` | `ingest/yahoo_sqlite.py` |
| `data/fo_eod_calc.py` | `ingest/fo_eod_calc.py` |
| `agent_daily.py` | `ingest/trade_book_sync.py` |
| `agent_feed_live.py` | `ingest/live_feed.py` |
| `agent_tool_flsort.py` | `ingest/download_sort.py` |
| `bt/agent_bhav.py` | `ingest/bhav.py` |
| `fodeals/cal_deals.py` | `deals/cal_deals.py` |
| `fodeals/cash_fut_deals.py` | `deals/cash_fut_deals.py` |
| `fodeals/find_fut_deals.py` | `deals/fut_deals.py` |
| `fodeals/fo_cal_deals.py` | `deals/diagonal_deals.py` |
| `fodeals/fo_report_oc.py` | `scanners/oc_report.py` |
| `fodeals/sym_deals.py` | `deals/sym_deals.py` |
| `fodeals/agent_fo_daily_report2.py` | `scanners/smart_money_report.py` |
| `agent_eod.py` | `scanners/eod_screens.py` |
| `agent_one_stock.py` | `scanners/one_stock.py` |
| `agent_ic_ld.py` | `scanners/ic_live_spreads.py` |
| `agent_fo_trd.py` | `scanners/fo_trade_check.py` |
| `nifty_report.py` | `scanners/nifty_report.py` |
| `tools/fo_deal_viewer.xlsm`, `docs/prompt_fo_deals.txt` | `deals/excel/` |
| `agent_trade_rev.py` | `review/trade_review.py` |
| `agent_op_rev.py` | `review/option_review.py` |
| `auto_trade.py` | `trading/credit_spread_bot.py` |
| `autotrader/at_ic.py` | `trading/iron_condor.py` |
| `autotrader/agent_day.py` | `trading/day_agent.py` |
| `day_tasks.py` | `trading/day_tasks.py` |
| `test_agent_day.py` | `trading/test_day_agent.py` |
| `bt/agent_bt.py` | `backtest/straddle_bt.py` |
| `bt/agent_nifty_bt.py` | `backtest/nifty_straddle_bt.py` |
| `bt/agent_bt_50_sma.py` | `backtest/sma50_bt.py` |
| `bt/agent_bt_m100.py` | `backtest/m100_bt.py` |
| `bt/agent_bt_sip.py` | `backtest/sip_bt.py` |
| `reliance_csp_backtest.py` | `backtest/csp_bt.py` |
| `bt/hs_pattern.py` | `backtest/hs_pattern.py` |
| `app.py` | `web/oc_viewer/app.py` |
| `run.day.py` | `web/runner/run_day.py` |
| `bt/agent_bt_web.py` | `web/backtest_viewer.py` |
| `agent_tools.py` | `tools/zip_apps.py` |
| `dfpdf.py` | `tools/dfpdf.py` |
| `nb_daily_analysis.ipynb` | `notebooks/nb_daily_analysis.ipynb` |
| `nb_daily_trading.ipynb` | `notebooks/nb_daily_trading.ipynb` |
| `nb_slope.ipynb` | `notebooks/nb_slope.ipynb` |
| `nb_try.ipynb` | `notebooks/nb_try.ipynb` |
| `autotrader/at_notebook.ipynb` | `notebooks/at_notebook.ipynb` |
| `bt/ic.py` | `archive/bt/ic.py` |

## Known gaps
- `review/option_review.py` imports `agent_op_fetch`, whose source no longer exists (only a .pyc remains).
- `notebooks/nb_try.ipynb` imports `agent_op_analysis` (missing); `nb_daily_trading.ipynb` still imports `agent_config`/`agent_sql`.
