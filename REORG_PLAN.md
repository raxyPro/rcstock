# rcPro.in — Review & Reorganisation Plan
_Generated 26-Sep-2026. Read-only scan; nothing has been moved or edited yet._

## 1. What's in the repo (1,416 tracked files)
| Folder | Files | Purpose | Verdict |
|---|---|---|---|
| `libs/` | 142 | Shared library: broker wrappers (Breeze/ICICI, Kite, Dhan), DB, data, portfolio | **Core** – consolidate |
| `Agent/` | 155 | Trading agents: daily/EOD, F&O deals (`fodeals/`), backtests (`bt/`), autotrader, Flask dashboard (`app.py`) | **Keep** – tidy |
| `jobs/` | 103 | Scheduled update jobs (`upd_*.py`, `Service*.py`) | **Keep** – tidy |
| `app/` | 135 | Flask web app — **live on Namecheap** (`passenger_wsgi.py → gate.py`) | **Keep** |
| `app08/` | 42 | Later mini-apps (`appdh`, `appic`, `appst`, `option.py`) + option-chain dumps | Decide: merge into app or archive |
| `config/` | 42 | 6 different config modules + SQL setup scripts | **Merge** into one config |
| `pyNoteBook/` | 471 | Jupyter notebooks (Chart, Learning, Stock, ML) + `Archive/` | Keep notebooks; archive `Archive/` |
| `zCode/` | 272 | Scratch: PHP Kite SDK, tests, Azure learning, code samples | **Archive** |
| `zArchive/` | 10 | Old pair-trading / TA scripts | **Archive** |
| `pwa/`, `raygrow-pm-prototype/`, `pyTools/`, `rcData/` | 36 | Side projects / utilities | Move to `side-projects/` |
| Root | 7 | `index.html`, `.htaccess` (WordPress), 2 empty `.db`, `temp.csv`, `pythonSampleCode.txt` | Remove the junk |

## 2. Findings
### 2a. Security (fix first)
- Broker credentials **committed to GitHub**: `breeze.key` / `icRaxbreeze.token|key` in 5 places (`Agent/`, `Agent/autotrader/`, `Agent/data/`, `libs/config/`, `libs/ic/`).
- **22 .py files** contain hard-coded API keys/passwords/tokens (e.g. `jobs/getKiteKey.py`, `libs/dhan/srv_dhan.py`, `libs/ic/ic_key.py`, `app/kiteservice.py`, `libs/srv_common.py`, `jobs/ServiceUtil.py` …).
- Action: rotate Breeze/Kite/Dhan keys; move all secrets to one file outside git.

### 2b. Repo hygiene
- 145 `.pyc` / `__pycache__`, 53 `.ipynb_checkpoints`, `.idea`, 19 `.log` files are tracked.
- 614 files show "modified" — **613 are CRLF line-ending noise only**; the one real change is `Agent/agent_daily.py` (+98/−9, uncommitted).
- Commit messages are "1", "a", "!" — hard to roll back.

### 2c. Exact duplicates — 44 groups, 47 redundant files (~22 MB)
- `security_id_list.csv` (22 MB) in `libs/` and `pyNoteBook/data/`.
- `libs/pylibs-old/*` = identical copies of `libs/` (GoalsMaster, srv_pf, srv_rc, kiteApi, nsedata, raxLibs).
- `pyNoteBook/Archive/*` duplicates 9 notebooks in `pyNoteBook/Stock` / root.
- `zCode/*.txt` duplicates `zCode/Code-Sample/*.txt` (13 files).
- `DirConfig.py` ×4, `config_rc.py` ×2, `rcpro_config.py` ×2 (config/ vs jobs/).
- `app08/ch.txt` = `oc_NIFTY_2026-02-03.txt`; `Agent/trade_book.csv` = `trade_book_nfo.csv`.

### 2d. Duplicated logic (the real refactor)
| Concern | Where it's re-implemented | Target |
|---|---|---|
| Breeze/ICICI session & trading | `srv_ic_breeze`, `srv_breeze2`, `srv_breezeSDK`, `srv_icTrade`, `srv_ic_trade`, `ic/*`, `rcutil`, `Agent/autotrader/at_ic*` | `core/brokers/breeze.py` |
| Kite login/quotes (`KiteConnect(`, `setKite`) | `libs/kiteApi`, `app/kiteservice`, `jobs/getKiteKey`, `upd_kite_price`, `upd_tradewatch`, `ServiceStockQuote` | `core/brokers/kite.py` |
| Dhan client | `libs/dhan/srv_dhan`, `Agent/dhan.py`, `Agent/data/agent.dhan.py`, `Agent/day_tasks.py`, `app08/appdh.py` | `core/brokers/dhan.py` |
| DB connection (MySQL 20 files, SQLite 6) | `srv_db`, `srv_mysql`, `srv_db_sql`, `ssConn`, `pystock_conf(_remote)` (`getMSCon`/`exeSQL` ×3) | `core/db.py` |
| Config | `config_rc`, `config_local`, `rcpro_config`, `pystock_conf`, `srv_config`, `DirConfig` (used by 51 files) | `core/config.py` + `secrets` file |
| Yahoo data (`getYahooData` ×4, yfinance in 18 files) | `Agent/agent_yahoo`, `app/dataservice`, `jobs/srv_yahooData`, `libs/srv_yahoo` | `core/data/yahoo.py` |
| Option chain (`getOptionChain` ×4, `getOCLive` ×3) | `app08/option`, `livetrade`, `srv_ic_breeze`, `srv_stock`, `ic/futopt`, `srv_DataOC` | `core/data/optionchain.py` |
| F&O deal helpers (`build_tblfo_query`, `clean_tblfo_dataframe`, `add_ranking` ×3) | `Agent/fodeals/cal_deals`, `cash_fut_deals`, `sym_deals` | `agent/fodeals/common.py` |
| Web routes (`getopenpos`, `getfoquotes`, `getcialert` ×3) | `app/gate.py`, `app/gate_feb24.py`, `app/kiteservice.py` | keep `gate.py`, archive `gate_feb24.py` |
| `sys.path.append` hacks | 12 files | make `core` an installable package (`pip install -e .`) |

**Possibly unused libs** (not imported by any live file; may be run directly — to confirm): `cls_trade, ic_key, rcutil, slit1, srvChartInk, srv_DataOC, srv_breezeSDK, srv_common, srv_data_nse_fo, srv_fo_reorg, srv_fodeal, srv_icTrade, srv_oc, srv_openpos, srv_orders, srv_stock, srv_ta, srv_yahoo, ssConn`.

## 3. Target layout
```
rcPro.in/
├─ core/                  # ONE shared package (replaces libs/ + config/)
│  ├─ config.py           # loads ~/.rcpro/secrets.json or .env  (outside git)
│  ├─ db.py               # MySQL + SQLite helpers
│  ├─ notify.py           # mail / telegram
│  ├─ brokers/  breeze.py  kite.py  dhan.py
│  └─ data/     yahoo.py  nse.py  optionchain.py  portfolio.py
├─ agent/                 # was Agent/  (bt/ → backtest/, temp/ removed)
├─ jobs/
├─ web/                   # was app/  (+ useful parts of app08/)
├─ sql/                   # was config/data-setup/
├─ notebooks/             # was pyNoteBook/ minus Archive
├─ side-projects/         # pwa, raygrow-pm-prototype, pyTools, rcData
├─ archive/               # zCode, zArchive, pylibs-old, libs/Archive, pyNoteBook/Archive, app08?, gate_feb24
├─ data/                  # CSV/DB outputs — gitignored
├─ pyproject.toml         # makes core importable, no sys.path hacks
└─ .gitignore
```
Note: the live Namecheap app needs `passenger_wsgi.py` in the folder the host points at — update the host path when `app/` → `web/`, or keep the folder name `app/`.

## 4. Execution stages (each = one git commit, easy to undo)
0. **Safety** – commit `agent_daily.py`, normalise line endings (`.gitattributes`), tag `pre-reorg`, work on branch `reorg`.
1. **Hygiene** – `.gitignore` for pycache/checkpoints/logs/keys/tokens/data; untrack them; delete 47 exact duplicates + root junk.
2. **Secrets** – create `core/config.py` + secrets file outside repo; strip keys from 22 files; rotate keys; optionally purge history (`git filter-repo`).
3. **Archive** – move dead/old folders into `archive/`.
4. **Consolidate libs** – brokers → db → config → yahoo → option chain → fodeals helpers (one commit each, `py_compile` + smoke test after each).
5. **Rename & rewire** – new folder names, `pyproject.toml`, fix imports, remove `sys.path` hacks.
6. **Verify** – compile all, dry-run key jobs, start web app & Agent dashboard locally.

## 5. Decisions needed from Ramu
1. Is `app08/` still used, or archive it?
2. Keep the folder name `app/` for Namecheap, or rename to `web/` and update the host?
3. `zCode/` (incl. PHP Kite SDK) — archive in repo, or remove entirely?
4. Keep notebooks in this repo, or move them to a separate repo?
5. Purge secrets from git history (rewrites history, needs force-push) — yes/no?
