# rcstock – handover for a new Claude chat

Read this first, then only the files the task needs. Last updated 2026-11-21.

## How Ramu wants work done
- **Understanding first**: restate the request and ask the open questions (multiple choice) before building.
  Keep rules exactly as asked; do not add extra conditions.
- **Every market enhancement updates `market\FEATURES.md`** (feature sections + dated change log);
  also `COMMANDS.md` / `README.md` when commands change.
- Short, plain answers. Say what changed, what was tested, and the one command to run.
- Never print or copy secrets (`.env`, `broker.config` values, `broker_session.json`, `brokers-keys.txt`).

## Where things live (Windows: `C:\Users\Hp\Dropbox\AppDev\rcstock`)
| Folder | What |
|---|---|
| `market\` | Market data -> dashboard system (mission: find multibaggers). Python CLI `run.py` (`market.bat`), MySQL/MariaDB `rcstock` (user `raxst`), PHP dashboard `market\web` |
| `libs\` | Shared broker libraries: `srvBreeze.py` (ICICI, profile `ic-rax`), `srvZerodha.py` (`zerodha-rax`), `srvDhan.py` (`dhan-rax`), `srvYahoo.py` (`yahoo`); `broker.config`, `libs\.env`, `login.bat`, REST APIs `api_*.py`. See `libs\README.md` |
| `Agent\tools\compare_sources.py` | Compares daily + 1-minute candles from ic / zd / yh / dh (`--depth` = daily from 1980). Output `Agent\output\compare_sources\` |
| `folio\`, `autotrade`, `Agent\` (rest) | Other projects – not covered here |

## market – key facts
- **Data**: Zerodha Kite only, through `libs\srvZerodha.py` (market has no Kite code or keys of its own).
  **Login only from libs**: `libs\login.bat zerodha-rax` (there is no `market login`). Session lasts to 6 AM.
- **Daily (server)**: `market fetch` (download only) -> `python tools\export_csv.py --since last`;
  **laptop**: `python tools\import_csv.py <folder>` -> `market bars` -> `market scans` -> `market web`.
  One PC: `market all`. Weekly: `market daily --full`.
- **History**: `HISTORY_YEARS=8`. Daily run re-fetches the last 15 days per stock and re-downloads a stock's full
  history when a split/bonus is detected (`corp_action`).
- **Production DB**: XAMPP MariaDB 10.4 on Windows Server; pure-Python MySQL driver (`DB_USE_PURE=1`, C driver crashes).
  PHP there is 8.4 (deprecations show on pages).
- **Schema**: `db\schema.sql`, applied by `market init-db`. COMMENT strings must not contain `;` or `--`.
- **Universe**: `v_universe` = active index members + indices (indices.csv) + price-only indices (`index_price`:
  ~88 NSE equity indices on Kite + SENSEX, BANKEX, added by `market master`) + active watchlist stocks. Codes `ALL`, `FNO`, `wl:CODE`, index codes.
- **Scans** (`agents\scans.py`, page `web\scans.php`), stored per date in `scan_result`; dates as `YYYY-MM-DD`:
  1 New highs (3M/6M/12M/all-time) · 2 50 SMA support D/W/M · 3 RSI (M>60 W>60 D<40; D>80) · 4 50 SMA alignment ·
  5 50 SMA cross D/W/M · 6 Hammer D/W/M (shape + 5-bar fall, any colour, running W/M bar).
  Removing a scan from `SCANS` deletes its stored hits on the next run.
- **Reports module** (`web\reports\`, registered in `_registry.php`, one file per report returning render + csv):
  Monthly performance, Trades, ATH candidates, Indices, 50 SMA distance (D 3M / W 6M / M 24M peaks),
  50 SMA cross trades (saved per date in `sma_cross_run/_trade`).
- **Journal**: notes + trades (`journal_lib.php`, `journal_act.php`, `journal.php`); Trade button on stock page.
- **Charts**: Lightweight Charts v5 in `web\assets\app.js`; candle-pattern markers removed; legend has fixed height.

## Open items / decisions
- **History from 2000** – postponed until a dedicated server. Plan: `HISTORY_START=2000-01-01`, weekly `--full` only
  recent years, scans read only last ~5 years, then `market daily --full` + `market bars --full` + full export/import.
- **Scan speed-ups** (not done): incremental weekly/monthly as-of bars; read less history per scan.
- **Dhan** historical data needs the paid "Data APIs" plan (free plan returns an error).
- Source comparison (RELIANCE): Zerodha best for long daily history; ICICI daily before mid-2023 unreliable
  (adjustments); Yahoo has holiday filler rows; all agree since Jul 2023.
- IPO watchlists: whether to label / exclude ex-SME migrations – not decided.

## Working method (for Claude)
- The PC is reachable through the device bridge: read with `device_bash` (`$HOME/mnt/rcstock/...`), stage files,
  edit and test in the cloud workspace, copy back with `device_commit_files`, then **check the md5 on the PC**
  (Dropbox sometimes keeps the old copy – re-commit if so). Check the PC copy has not changed before overwriting.
- Test with `market ... --provider fake` on a local MariaDB; the real DB is not reachable from the cloud.
