# rcstock database reference
Generated 2026-10-20 18:30 by `market dumpdb` from MySQL 8.0.34. Re-run it after schema changes.

Daily data: 2018-10-12 to 2026-10-19 (1987 trading days).

## Contents
| Object | Type | Rows | What it holds |
|---|---|---|---|
| [candle_pattern](#candle_pattern) | table | 529,222 | Candlestick patterns found, one row per pattern per bar. timeframe D/W/M; bar_date = trade_date / week_start / month_start. |
| [corp_action](#corp_action) | table | 0 | Splits / bonuses / corrections detected by the daily job (history was re-downloaded). |
| [index_master](#index_master) | table | 43 | Indices: Nifty 50, Nifty 500 and NSE sectoral indices. security_id = the index's own price series (NULL price if the provider has none). |
| [index_membership](#index_membership) | table | 2,176 | Which stocks are in which index. valid_to NULL = current member; members that leave keep their row with valid_to set. |
| [indicator_daily](#indicator_daily) | table | 1,444,041 | Daily SMA 20/50/100/200 and RSI(14), same key as price_daily. |
| [indicator_monthly](#indicator_monthly) | table | 71,708 | Monthly SMA 20/50 and RSI(14), same key as price_monthly. |
| [indicator_weekly](#indicator_weekly) | table | 307,359 | Weekly SMA 20/50/100 and RSI(14), same key as price_weekly. |
| [listing](#listing) | table | 16,305 | Every listed stock: NSE main board, NSE SME and BSE (from the exchanges' own lists, refreshed by market master). Used for search and IPO lists. BSE rows with on_nse=1 are the same company as an NSE row (the NSE row is used). last_seen older than the newest = no longer listed. |
| [price_daily](#price_daily) | table | 1,444,041 | Daily OHLCV candles, split/bonus adjusted. One row per security per trading day. |
| [price_monthly](#price_monthly) | table | 71,708 | Monthly bars, keyed by the 1st. is_partial=1 for the running month. |
| [price_weekly](#price_weekly) | table | 307,359 | Weekly bars (Mon-Fri), keyed by the Monday. is_partial=1 for the running week. |
| [scan_definition](#scan_definition) | table | 15 | The deal scanners: code, priority 1-6, timeframe, name and rule text. |
| [scan_result](#scan_result) | table | 59,444 | Stocks that matched a scan on scan_date (evaluated as of that day). details = JSON with the triggering values. |
| [scan_run](#scan_run) | table | 197 | One row per scanned day: when it ran, stocks scanned, hits. |
| [security](#security) | table | 1,426 | Master list of stocks (sec_type EQ) and indices (sec_type INDEX). security_id is the key used everywhere. |
| [watchlist](#watchlist) | table | 2 | Watchlists. kind MANUAL = stocks you pick; IPO = all NSE stocks listed within ipo_years (ipo_sme=1 adds SME), recalculated by market master. code SEARCHED = 'My searches', filled by the dashboard search. |
| [watchlist_item](#watchlist_item) | table | 753 | Stocks in each watchlist. removed_on NULL = in the list now. Stocks in an active list are part of v_universe. |
| [v_candle_patterns](#v_candle_patterns) | view |  | candle_pattern with symbol / industry. |
| [v_daily_ind](#v_daily_ind) | view |  | price_daily + security + indicator_daily + % distance from each SMA. |
| [v_monthly_ind](#v_monthly_ind) | view |  | price_monthly + indicators + % distance from each SMA. |
| [v_scan_results](#v_scan_results) | view |  | scan_result + scan name / priority + symbol / industry. |
| [v_universe](#v_universe) | view |  | Everything the jobs load and scan: current members of active indices, the indices themselves and stocks in active watchlists. exchange = NSE, or BSE for BSE-only stocks. |
| [v_weekly_ind](#v_weekly_ind) | view |  | price_weekly + indicators + % distance from each SMA. |
| [build_state](#build_state) | table (operational) | 4,233 | Per-security/timeframe last bar built for indicators. Operational. |
| [job_log](#job_log) | table (operational) | 6 | History of job runs. Operational. |
| [provider](#provider) | table (operational) | 1 | Data sources (brokers). Only security_map holds broker-specific ids. |
| [security_map](#security_map) | table (operational) | 1,411 | security_id -> the provider's instrument id/symbol. Not needed by a front end. |
| [sync_state](#sync_state) | table (operational) | 1,411 | Per-security load status (first/last date loaded). Operational. |

## Relationships
```
security 1--* price_daily / price_weekly / price_monthly      (security_id)
price_daily 1--1 indicator_daily                              (security_id, trade_date)
price_weekly 1--1 indicator_weekly                            (security_id, week_start)
price_monthly 1--1 indicator_monthly                          (security_id, month_start)
security 1--* candle_pattern                                  (security_id; timeframe + bar_date)
index_master 1--* index_membership *--1 security              (index_id, security_id)
index_master.security_id --> security (the index's own prices)
watchlist 1--* watchlist_item *--1 security                   (watchlist_id, security_id)
listing ..> security                                          (by isin, else exchange + symbol)
security 1--* corp_action
```

## Value lists
- **security.sec_type**: `EQ` (1,383), `INDEX` (43)
- **security.industry**: `` (666), `Capital Goods` (123), `Financial Services` (119), `Healthcare` (67), `Automobile and Auto Components` (49), `Chemicals` (44), `Fast Moving Consumer Goods` (43), `Consumer Services` (43), `Information Technology` (40), `Consumer Durables` (40), `Metals & Mining` (27), `Services` (24), `Construction` (24), `Power` (23), `Realty` (23), `Oil Gas & Consumable Fuels` (19), `Construction Materials` (12), `Telecommunication` (12), `Textiles` (12), `Media Entertainment & Publication` (10), `Utilities` (4), `Diversified` (1), `Forest Materials` (1)
- **index_master.category**: `SECTORAL` (34), `BROAD` (9)
- **candle_pattern.timeframe**: `D` (412,627), `W` (95,535), `M` (21,060)
- **candle_pattern.direction**: `BEAR` (189,888), `NEUTRAL` (184,812), `BULL` (154,522)
- **candle_pattern.pattern**: `DOJI` (184,812), `BEAR_ENGULFING` (59,723), `INVERTED_HAMMER` (33,133), `SHOOTING_STAR` (32,471), `BULL_ENGULFING` (32,135), `BULL_HARAMI` (29,968), `BEAR_MARUBOZU` (26,793), `HANGING_MAN` (23,431), `HAMMER` (22,443), `BULL_MARUBOZU` (17,723), `BEAR_HARAMI` (15,676), `DARK_CLOUD_COVER` (13,771), `GRAVESTONE_DOJI` (10,269), `DRAGONFLY_DOJI` (8,122), `PIERCING_LINE` (6,187), `EVENING_STAR` (5,995), `MORNING_STAR` (4,640), `THREE_BLACK_CROWS` (1,759), `THREE_WHITE_SOLDIERS` (171)
- **corp_action.ca_type**: 
- **sync_state.status**: `OK` (1,410), `ERROR` (1)
- **scan_result.scan_code**: `LONG_LOWER_D` (8,714), `LONG_LOWER_W` (8,696), `LONG_LOWER_M` (7,250), `HIGH_3M` (6,557), `HIGH_6M` (4,805), `SMA50_CROSS_D` (4,072), `HIGH_12M` (3,498), `SMA50_SUPPORT_D` (3,405), `SMA50_CROSS_W` (2,946), `HIGH_ALL` (2,290), `SMA50_SUPPORT_W` (2,240), `SMA50_CROSS_M` (2,015), `SMA50_ALIGN` (1,534), `SMA50_SUPPORT_M` (1,382), `RSI_GFS` (40)
- **security.exchange**: `NSE` (1,426)
- **listing.exchange**: `BSE` (13,105), `NSE` (3,200)
- **listing.board**: `MAIN` (15,724), `SME` (581)
- **watchlist.kind**: `IPO` (1), `MANUAL` (1)
- **watchlist_item.added_via**: `rule` (747), `web` (6)

### Indices
| code | name | category | members |
|---|---|---|---|
| NIFTY50 | Nifty 50 | BROAD | 50 |
| NIFTY500 | Nifty 500 | BROAD | 500 |
| NIFTYMICROCAP250 | Nifty Microcap 250 | BROAD | 251 |
| NIFTYMIDCAP100 | Nifty Midcap 100 | BROAD | 100 |
| NIFTYMIDCAP150 | Nifty Midcap 150 | BROAD | 150 |
| NIFTYMIDCAP50 | Nifty Midcap 50 | BROAD | 50 |
| NIFTYSMLCAP100 | Nifty Smallcap 100 | BROAD | 100 |
| NIFTYSMLCAP250 | Nifty Smallcap 250 | BROAD | 250 |
| NIFTYSMLCAP50 | Nifty Smallcap 50 | BROAD | 50 |
| NIFTY500HEALTHCARE | Nifty500 Healthcare | SECTORAL | 44 |
| NIFTYAUTO | Nifty Auto | SECTORAL | 15 |
| NIFTYBANK | Nifty Bank | SECTORAL | 14 |
| NIFTYCAPGOODS | Nifty Capital Goods | SECTORAL | 50 |
| NIFTYCEMENT | Nifty Cement | SECTORAL | 12 |
| NIFTYCHEMICALS | Nifty Chemicals | SECTORAL | 20 |
| NIFTYCONSDURBL | Nifty Consumer Durables | SECTORAL | 14 |
| NIFTYCONSSERV | Nifty Consumer Services | SECTORAL | 43 |
| NIFTYCONSTRUCTION | Nifty Construction | SECTORAL | 23 |
| NIFTYCTS | Nifty Commercial & Transport Services | SECTORAL | 24 |
| NIFTYFINSERV | Nifty Financial Services | SECTORAL | 20 |
| NIFTYFINSERV2550 | Nifty Financial Services 25/50 | SECTORAL | 20 |
| NIFTYFINSERVEXBANK | Nifty Financial Services Ex Bank | SECTORAL | 30 |
| NIFTYFMCG | Nifty FMCG | SECTORAL | 15 |
| NIFTYHEALTHCARE | Nifty Healthcare | SECTORAL | 20 |
| NIFTYHOSPITALS | Nifty Hospitals | SECTORAL | 11 |
| NIFTYHOUSINGFIN | Nifty Housing Finance | SECTORAL | 10 |
| NIFTYINSURANCE | Nifty Insurance | SECTORAL | 11 |
| NIFTYIT | Nifty IT | SECTORAL | 10 |
| NIFTYMEDIA | Nifty Media | SECTORAL | 10 |
| NIFTYMETAL | Nifty Metal | SECTORAL | 15 |
| NIFTYMSFINSERV | Nifty MidSmall Financial Services | SECTORAL | 30 |
| NIFTYMSHEALTHCARE | Nifty MidSmall Healthcare | SECTORAL | 30 |
| NIFTYMSITTELECOM | Nifty MidSmall IT & Telecom | SECTORAL | 20 |
| NIFTYNBFC | Nifty NBFC | SECTORAL | 21 |
| NIFTYOILGAS | Nifty Oil and Gas | SECTORAL | 15 |
| NIFTYPHARMA | Nifty Pharma | SECTORAL | 20 |
| NIFTYPOWER | Nifty Power | SECTORAL | 23 |
| NIFTYPSUBANK | Nifty PSU Bank | SECTORAL | 12 |
| NIFTYPVTBANK | Nifty Private Bank | SECTORAL | 10 |
| NIFTYREALTY | Nifty Realty | SECTORAL | 10 |
| NIFTYREITSREALTY | Nifty REITs & Realty | SECTORAL | 15 |
| NIFTYRETAIL | Nifty Retail | SECTORAL | 24 |
| NIFTYTELECOM | Nifty Telecommunications | SECTORAL | 12 |

## Tables

### build_state
Per-security/timeframe last bar built for indicators. Operational.  
Rows: 4,233

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| timeframe | char(1) | NO | PRI |  |  |
| built_at | datetime | NO |  |  |  |
| last_bar | date | YES |  |  |  |

Keys: PRIMARY (security_id,timeframe) unique

Sample (latest rows):
| security_id | timeframe | built_at | last_bar |
|---|---|---|---|
| 1426 | W | 2026-10-20 11:12:29 | 2026-10-19 |
| 1426 | M | 2026-10-20 11:12:29 | 2026-10-01 |
| 1426 | D | 2026-10-20 11:12:29 | 2026-10-19 |

### candle_pattern
Candlestick patterns found, one row per pattern per bar. timeframe D/W/M; bar_date = trade_date / week_start / month_start.  
Rows: 529,222

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| timeframe | char(1) | NO | PRI |  | D daily, W weekly (bar_date = Monday), M monthly (bar_date = 1st) |
| bar_date | date | NO | PRI |  |  |
| pattern | varchar(30) | NO | PRI |  |  |
| direction | varchar(7) | NO |  |  | BULL \| BEAR \| NEUTRAL |

Keys: PRIMARY (security_id,timeframe,bar_date,pattern) unique; ix_cp_date (timeframe,bar_date,pattern)

Sample (latest rows):
| security_id | timeframe | bar_date | pattern | direction |
|---|---|---|---|---|
| 1426 | W | 2026-09-21 | DOJI | NEUTRAL |
| 1426 | W | 2026-08-03 | BEAR_HARAMI | BEAR |
| 1426 | W | 2026-07-06 | BEAR_ENGULFING | BEAR |

### corp_action
Splits / bonuses / corrections detected by the daily job (history was re-downloaded).  
Rows: 0

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| id | int unsigned | NO | PRI |  |  |
| security_id | int unsigned | NO | MUL |  |  |
| provider_id | tinyint unsigned | YES |  |  |  |
| detected_on | date | NO |  |  |  |
| first_changed_date | date | YES |  |  | earliest stored date whose price changed |
| factor | decimal(18,8) | YES |  |  | new_close / old_close, e.g. 0.5 for 1:1 bonus |
| ca_type | varchar(20) | NO |  |  | SPLIT_BONUS \| CORRECTION \| MANUAL |
| source | varchar(20) | NO |  | DETECTED |  |
| note | varchar(255) | YES |  |  |  |

Keys: PRIMARY (id) unique; ix_ca_sec (security_id,detected_on)
  
References: security_id -> security.security_id

### index_master
Indices: Nifty 50, Nifty 500 and NSE sectoral indices. security_id = the index's own price series (NULL price if the provider has none).  
Rows: 43

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| index_id | smallint unsigned | NO | PRI |  |  |
| code | varchar(40) | NO | UNI |  |  |
| name | varchar(100) | NO |  |  |  |
| category | enum('BROAD','SECTORAL','THEMATIC') | NO |  |  |  |
| constituent_file | varchar(100) | YES |  |  | niftyindices.com IndexConstituent file name |
| page_url | varchar(255) | YES |  |  |  |
| security_id | int unsigned | YES |  |  | the index own price series (sec_type INDEX) |
| active | tinyint(1) | NO |  | 1 |  |
| members_count | smallint unsigned | YES |  |  |  |
| last_refreshed | datetime | YES |  |  |  |
| refresh_source | varchar(20) | YES |  |  | download \| page \| manual \| cache |

Keys: PRIMARY (index_id) unique; code (code) unique

Sample (latest rows):
| index_id | code | name | category | constituent_file | page_url | security_id | active | members_count | last_refreshed | refresh_source |
|---|---|---|---|---|---|---|---|---|---|---|
| 193 | NIFTYMICROCAP250 | Nifty Microcap 250 | BROAD | ind_niftymicrocap250_list.csv | https://www.niftyindices.com/indices/equity/broad-based-i... | 613 | 1 | 251 | 2026-10-20 11:01:08 | cache |
| 192 | NIFTYSMLCAP250 | Nifty Smallcap 250 | BROAD | ind_niftysmallcap250list.csv | https://www.niftyindices.com/indices/equity/broad-based-i... | 612 | 1 | 250 | 2026-10-20 11:01:07 | cache |
| 191 | NIFTYSMLCAP100 | Nifty Smallcap 100 | BROAD | ind_niftysmallcap100list.csv | https://www.niftyindices.com/indices/equity/broad-based-i... | 611 | 1 | 100 | 2026-10-20 11:01:07 | cache |

### index_membership
Which stocks are in which index. valid_to NULL = current member; members that leave keep their row with valid_to set.  
Rows: 2,176

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| index_id | smallint unsigned | NO | PRI |  |  |
| security_id | int unsigned | NO | PRI |  |  |
| valid_from | date | NO | PRI |  | first seen in constituent file (first load = load date) |
| valid_to | date | YES |  |  | NULL = current member |

Keys: PRIMARY (index_id,security_id,valid_from) unique; ix_mem_sec (security_id)
  
References: index_id -> index_master.index_id; security_id -> security.security_id

Sample (latest rows):
| index_id | security_id | valid_from | valid_to |
|---|---|---|---|
| 193 | 803 | 2026-10-19 |  |
| 193 | 802 | 2026-10-19 |  |
| 193 | 801 | 2026-10-19 |  |

### indicator_daily
Daily SMA 20/50/100/200 and RSI(14), same key as price_daily.  
Rows: 1,444,041

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| trade_date | date | NO | PRI |  |  |
| sma20 | decimal(14,4) | YES |  |  |  |
| sma50 | decimal(14,4) | YES |  |  |  |
| sma100 | decimal(14,4) | YES |  |  |  |
| sma200 | decimal(14,4) | YES |  |  |  |
| rsi14 | decimal(7,3) | YES |  |  |  |

Keys: PRIMARY (security_id,trade_date) unique

Sample (latest rows):
| security_id | trade_date | sma20 | sma50 | sma100 | sma200 | rsi14 |
|---|---|---|---|---|---|---|
| 1426 | 2026-10-19 | 88.4855 | 97.7296 | 92.7176 | 81.2948 | 33.396 |
| 1426 | 2026-10-16 | 88.87 | 98.139 | 92.5331 | 81.2901 | 36.068 |
| 1426 | 2026-10-15 | 89.2025 | 98.4344 | 92.3175 | 81.2656 | 33.379 |

### indicator_monthly
Monthly SMA 20/50 and RSI(14), same key as price_monthly.  
Rows: 71,708

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| month_start | date | NO | PRI |  |  |
| sma20 | decimal(14,4) | YES |  |  |  |
| sma50 | decimal(14,4) | YES |  |  |  |
| rsi14 | decimal(7,3) | YES |  |  |  |

Keys: PRIMARY (security_id,month_start) unique

Sample (latest rows):
| security_id | month_start | sma20 | sma50 | rsi14 |
|---|---|---|---|---|
| 1426 | 2026-10-01 | 81.497 |  | 45.7 |
| 1426 | 2026-09-01 | 81.162 |  | 47.64 |
| 1426 | 2026-08-01 | 81.6045 |  | 50.129 |

### indicator_weekly
Weekly SMA 20/50/100 and RSI(14), same key as price_weekly.  
Rows: 307,359

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| week_start | date | NO | PRI |  |  |
| sma20 | decimal(14,4) | YES |  |  |  |
| sma50 | decimal(14,4) | YES |  |  |  |
| sma100 | decimal(14,4) | YES |  |  |  |
| rsi14 | decimal(7,3) | YES |  |  |  |

Keys: PRIMARY (security_id,week_start) unique

Sample (latest rows):
| security_id | week_start | sma20 | sma50 | sma100 | rsi14 |
|---|---|---|---|---|---|
| 1426 | 2026-10-19 | 95.042 | 80.8144 | 86.3084 | 45.412 |
| 1426 | 2026-10-12 | 94.151 | 80.6066 | 86.7335 | 46.587 |
| 1426 | 2026-10-05 | 93.09 | 80.4406 | 87.1555 | 47.146 |

### job_log
History of job runs. Operational.  
Rows: 6

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| id | int unsigned | NO | PRI |  |  |
| job | varchar(40) | NO |  |  |  |
| started_at | datetime | NO |  |  |  |
| finished_at | datetime | YES |  |  |  |
| status | varchar(20) | YES |  |  |  |
| items_ok | int unsigned | YES |  | 0 |  |
| items_fail | int unsigned | YES |  | 0 |  |
| note | varchar(1000) | YES |  |  |  |

Keys: PRIMARY (id) unique

Sample (latest rows):
| id | job | started_at | finished_at | status | items_ok | items_fail | note |
|---|---|---|---|---|---|---|---|
| 6 | prices-daily | 2026-10-20 11:01:15 | 2026-10-20 11:10:22 | PARTIAL | 1405 | 1 | {'backfill': 0, 'delta': 1405, 'resync': 0, 'fail': 1, 'r... |
| 5 | prices-daily | 2026-10-19 21:31:43 |  | RUNNING | 0 | 0 |  |
| 4 | prices-backfill | 2026-10-19 21:13:54 | 2026-10-19 21:24:49 | OK | 611 | 0 | {'backfill': 611, 'delta': 0, 'resync': 0, 'fail': 0, 'ro... |

### listing
Every listed stock: NSE main board, NSE SME and BSE (from the exchanges' own lists, refreshed by market master). Used for search and IPO lists. BSE rows with on_nse=1 are the same company as an NSE row (the NSE row is used). last_seen older than the newest = no longer listed.  
Rows: 16,305

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| exchange | varchar(10) | NO | PRI |  | NSE \| BSE |
| symbol | varchar(40) | NO | PRI |  | NSE symbol / BSE scrip id |
| board | varchar(5) | NO |  | MAIN | MAIN \| SME |
| isin | char(12) | YES | MUL |  |  |
| name | varchar(200) | YES |  |  |  |
| series | varchar(5) | YES |  |  | NSE series (EQ, BE, SM ...) / BSE group |
| scrip_code | varchar(12) | YES |  |  | BSE numeric scrip code |
| listing_date | date | YES | MUL |  | NSE date of listing (the BSE list has none) |
| face_value | decimal(12,2) | YES |  |  |  |
| industry | varchar(100) | YES |  |  |  |
| on_nse | tinyint(1) | NO |  | 1 | BSE rows: 1 = same company also trades on NSE, so the NSE row is used |
| source | varchar(20) | YES |  |  | download \| cache \| manual \| provider |
| last_seen | date | NO |  |  | last refresh that still listed it, older than the newest = delisted or suspended |

Keys: PRIMARY (exchange,symbol) unique; ix_listing_date (listing_date); ix_listing_isin (isin)

Sample (latest rows):
| exchange | symbol | board | isin | name | series | scrip_code | listing_date | face_value | industry | on_nse | source | last_seen |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NSE | ZYDUSWELL | MAIN | INE768C01028 | Zydus Wellness Limited | EQ |  | 2009-11-13 | 2 |  | 1 | cache | 2026-10-20 |
| NSE | ZYDUSLIFE | MAIN | INE010B01027 | Zydus Lifesciences Limited | EQ |  | 2000-04-18 | 1 |  | 1 | cache | 2026-10-20 |
| NSE | ZUARIIND | MAIN | INE217A01012 | ZUARI INDUSTRIES LIMITED | EQ |  | 1995-12-04 | 10 |  | 1 | cache | 2026-10-20 |

### price_daily
Daily OHLCV candles, split/bonus adjusted. One row per security per trading day.  
Rows: 1,444,041

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| trade_date | date | NO | PRI |  |  |
| open | decimal(14,4) | NO |  |  |  |
| high | decimal(14,4) | NO |  |  |  |
| low | decimal(14,4) | NO |  |  |  |
| close | decimal(14,4) | NO |  |  |  |
| volume | bigint unsigned | NO |  | 0 |  |
| provider_id | tinyint unsigned | NO |  |  |  |
| fetched_at | datetime | NO |  |  |  |

Keys: PRIMARY (security_id,trade_date) unique; ix_date (trade_date)
  
References: security_id -> security.security_id

Sample (latest rows):
| security_id | trade_date | open | high | low | close | volume | provider_id | fetched_at |
|---|---|---|---|---|---|---|---|---|
| 1426 | 2026-10-19 | 85.5 | 85.5 | 83 | 83.38 | 15796 | 1 | 2026-10-20 11:08:45 |
| 1426 | 2026-10-16 | 85.5 | 85.5 | 83.21 | 85 | 7529 | 1 | 2026-10-20 11:08:45 |
| 1426 | 2026-10-15 | 85.5 | 85.5 | 83.39 | 84.12 | 5546 | 1 | 2026-10-20 11:08:45 |

### price_monthly
Monthly bars, keyed by the 1st. is_partial=1 for the running month.  
Rows: 71,708

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| month_start | date | NO | PRI |  |  |
| open | decimal(14,4) | NO |  |  |  |
| high | decimal(14,4) | NO |  |  |  |
| low | decimal(14,4) | NO |  |  |  |
| close | decimal(14,4) | NO |  |  |  |
| volume | bigint unsigned | NO |  | 0 |  |
| trade_days | smallint unsigned | NO |  |  |  |
| last_trade_date | date | NO |  |  |  |
| is_partial | tinyint(1) | NO |  | 0 | 1 = current, still-running month |

Keys: PRIMARY (security_id,month_start) unique

Sample (latest rows):
| security_id | month_start | open | high | low | close | volume | trade_days | last_trade_date | is_partial |
|---|---|---|---|---|---|---|---|---|---|
| 1426 | 2026-10-01 | 92 | 92 | 82.2 | 83.38 | 211721 | 12 | 2026-10-19 | 1 |
| 1426 | 2026-09-01 | 103.88 | 109.99 | 87.01 | 91.19 | 744760 | 21 | 2026-09-30 | 0 |
| 1426 | 2026-08-01 | 107 | 121.51 | 95.2 | 101.03 | 1037010 | 21 | 2026-08-31 | 0 |

### price_weekly
Weekly bars (Mon-Fri), keyed by the Monday. is_partial=1 for the running week.  
Rows: 307,359

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| week_start | date | NO | PRI |  | Monday of the week |
| open | decimal(14,4) | NO |  |  |  |
| high | decimal(14,4) | NO |  |  |  |
| low | decimal(14,4) | NO |  |  |  |
| close | decimal(14,4) | NO |  |  |  |
| volume | bigint unsigned | NO |  | 0 |  |
| trade_days | smallint unsigned | NO |  |  |  |
| last_trade_date | date | NO |  |  |  |
| is_partial | tinyint(1) | NO |  | 0 | 1 = current, still-running week |

Keys: PRIMARY (security_id,week_start) unique

Sample (latest rows):
| security_id | week_start | open | high | low | close | volume | trade_days | last_trade_date | is_partial |
|---|---|---|---|---|---|---|---|---|---|
| 1426 | 2026-10-19 | 85.5 | 85.5 | 83 | 83.38 | 15796 | 1 | 2026-10-19 | 1 |
| 1426 | 2026-10-12 | 83.56 | 86 | 83 | 85 | 47243 | 5 | 2026-10-16 | 0 |
| 1426 | 2026-10-05 | 87.77 | 91.4 | 82.2 | 85.8 | 113377 | 5 | 2026-10-09 | 0 |

### provider
Data sources (brokers). Only security_map holds broker-specific ids.  
Rows: 1

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| provider_id | tinyint unsigned | NO | PRI |  |  |
| code | varchar(20) | NO | UNI |  | zerodha, dhan, breeze ... |
| name | varchar(60) | NO |  |  |  |
| adjusts_corp_actions | tinyint(1) | NO |  | 1 | 1 = returns split/bonus adjusted history |

Keys: PRIMARY (provider_id) unique; code (code) unique

Sample (latest rows):
| provider_id | code | name | adjusts_corp_actions |
|---|---|---|---|
| 1 | zerodha | Zerodha Kite Connect | 1 |

### scan_definition
The deal scanners: code, priority 1-6, timeframe, name and rule text.  
Rows: 15

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| scan_code | varchar(30) | NO | PRI |  |  |
| priority | tinyint unsigned | NO |  |  |  |
| timeframe | char(1) | YES |  |  | D / W / M, NULL = uses several timeframes |
| name | varchar(60) | NO |  |  |  |
| description | varchar(255) | NO |  |  |  |
| sort_order | smallint unsigned | NO |  | 0 |  |

Keys: PRIMARY (scan_code) unique

Sample (latest rows):
| scan_code | priority | timeframe | name | description | sort_order |
|---|---|---|---|---|---|
| SMA50_SUPPORT_W | 2 | W | 50 SMA support, weekly | Running weekly bar: low touches the weekly 50 SMA, body a... | 5 |
| SMA50_SUPPORT_M | 2 | M | 50 SMA support, monthly | Running monthly bar: low touches the monthly 50 SMA, body... | 6 |
| SMA50_SUPPORT_D | 2 | D | 50 SMA support, daily | Low touches the 50 SMA (within 0.5%), body stays above it... | 4 |

### scan_result
Stocks that matched a scan on scan_date (evaluated as of that day). details = JSON with the triggering values.  
Rows: 59,444

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| scan_date | date | NO | PRI |  | trading day the scan was evaluated as of |
| scan_code | varchar(30) | NO | PRI |  |  |
| security_id | int unsigned | NO | PRI |  |  |
| close | decimal(14,4) | NO |  |  |  |
| chg_pct | decimal(9,3) | YES |  |  | 1-day change on scan_date |
| vol_ratio | decimal(9,2) | YES |  |  | volume / previous 20-day average |
| rsi_d | decimal(7,3) | YES |  |  |  |
| details | varchar(500) | YES |  |  | JSON with the values that triggered the scan |

Keys: PRIMARY (scan_date,scan_code,security_id) unique; ix_scan_sec (security_id,scan_date)

Sample (latest rows):
| scan_date | scan_code | security_id | close | chg_pct | vol_ratio | rsi_d | details |
|---|---|---|---|---|---|---|---|
| 2026-10-19 | SMA50_SUPPORT_W | 1037 | 198.07 | 0.569 | 0.27 | 46.04 | {"sma50": 196.49, "low": 194.5, "low_vs_sma_pct": -1.01} |
| 2026-10-19 | SMA50_SUPPORT_W | 1015 | 441.45 | 0.023 | 0.47 | 51.173 | {"sma50": 433.64, "low": 432.8, "low_vs_sma_pct": -0.19} |
| 2026-10-19 | SMA50_SUPPORT_W | 981 | 53.25 | 1.351 | 1.35 | 67.706 | {"sma50": 51.17, "low": 50.0, "low_vs_sma_pct": -2.28} |

### scan_run
One row per scanned day: when it ran, stocks scanned, hits.  
Rows: 197

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| scan_date | date | NO | PRI |  |  |
| run_at | datetime | NO |  |  |  |
| securities | smallint unsigned | NO |  |  |  |
| hits | int unsigned | NO |  |  |  |
| seconds | decimal(8,1) | YES |  |  |  |

Keys: PRIMARY (scan_date) unique

Sample (latest rows):
| scan_date | run_at | securities | hits | seconds |
|---|---|---|---|---|
| 2026-10-19 | 2026-10-20 11:13:04 | 1376 | 374 | 33.6 |
| 2026-10-16 | 2026-10-19 15:51:40 | 568 | 314 | 13221 |
| 2026-10-15 | 2026-10-19 15:51:40 | 568 | 234 | 13221 |

### security
Master list of stocks (sec_type EQ) and indices (sec_type INDEX). security_id is the key used everywhere.  
Rows: 1,426

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| exchange | varchar(10) | NO | MUL | NSE |  |
| symbol | varchar(40) | NO |  |  | exchange symbol (EQ) or index name (INDEX) |
| sec_type | enum('EQ','INDEX') | NO |  | EQ |  |
| isin | char(12) | YES | MUL |  |  |
| name | varchar(200) | YES |  |  |  |
| series | varchar(5) | YES |  |  |  |
| industry | varchar(100) | YES |  |  | NSE industry from index constituent files |
| active | tinyint(1) | NO |  | 1 |  |
| created_at | datetime | YES |  | CURRENT_TIMESTAMP |  |
| updated_at | datetime | YES |  | CURRENT_TIMESTAMP |  |

Keys: PRIMARY (security_id) unique; ix_isin (isin); uq_security (exchange,symbol,sec_type) unique

Sample (latest rows):
| security_id | exchange | symbol | sec_type | isin | name | series | industry | active | created_at | updated_at |
|---|---|---|---|---|---|---|---|---|---|---|
| 1426 | NSE | SICALLOG | EQ | INE075B01020 | Sical Logistics Limited | BE |  | 1 | 2026-10-19 21:31:41 | 2026-10-19 21:31:41 |
| 1425 | NSE | PLAZACABLE | EQ | INE0INJ01017 | Plaza Wires Limited | EQ |  | 1 | 2026-10-19 21:31:41 | 2026-10-19 21:31:41 |
| 1424 | NSE | JTLIND | EQ | INE391J01032 | JTL INDUSTRIES LIMITED | EQ |  | 1 | 2026-10-19 21:31:41 | 2026-10-19 21:31:41 |

### security_map
security_id -> the provider's instrument id/symbol. Not needed by a front end.  
Rows: 1,411

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| provider_id | tinyint unsigned | NO | PRI |  |  |
| provider_token | varchar(40) | NO |  |  | Zerodha instrument_token, Dhan security_id ... |
| provider_symbol | varchar(60) | YES |  |  |  |
| provider_exchange | varchar(20) | YES |  |  |  |
| updated_at | datetime | YES |  | CURRENT_TIMESTAMP |  |

Keys: PRIMARY (security_id,provider_id) unique; uq_provider_token (provider_id,provider_token) unique
  
References: provider_id -> provider.provider_id; security_id -> security.security_id

Sample (latest rows):
| security_id | provider_id | provider_token | provider_symbol | provider_exchange | updated_at |
|---|---|---|---|---|---|
| 1426 | 1 | 4976641 | SICALLOG-BE | NSE | 2026-10-19 21:31:43 |
| 1425 | 1 | 4981249 | PLAZACABLE | NSE | 2026-10-19 21:31:43 |
| 1424 | 1 | 1865473 | JTLIND | NSE | 2026-10-19 21:31:43 |

### sync_state
Per-security load status (first/last date loaded). Operational.  
Rows: 1,411

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| security_id | int unsigned | NO | PRI |  |  |
| provider_id | tinyint unsigned | NO | PRI |  |  |
| first_date | date | YES |  |  |  |
| last_date | date | YES |  |  |  |
| row_count | int unsigned | YES |  |  |  |
| last_full_sync | datetime | YES |  |  |  |
| last_delta | datetime | YES |  |  |  |
| status | varchar(20) | YES |  |  | OK \| NO_DATA \| ERROR \| RESYNCED |
| message | varchar(500) | YES |  |  |  |

Keys: PRIMARY (security_id,provider_id) unique

Sample (latest rows):
| security_id | provider_id | first_date | last_date | row_count | last_full_sync | last_delta | status | message |
|---|---|---|---|---|---|---|---|---|
| 1426 | 1 | 2023-10-12 | 2026-10-19 | 626 | 2026-10-19 21:43:35 | 2026-10-20 11:08:45 | OK | delta 2026-10-04..2026-10-19 |
| 1425 | 1 | 2023-10-12 | 2026-10-19 | 749 | 2026-10-19 21:41:34 | 2026-10-20 11:07:39 | OK | delta 2026-10-04..2026-10-19 |
| 1424 | 1 | 2021-12-23 | 2026-10-19 | 1196 | 2026-10-19 21:38:05 | 2026-10-20 11:05:49 | OK | delta 2026-10-04..2026-10-19 |

### watchlist
Watchlists. kind MANUAL = stocks you pick; IPO = all NSE stocks listed within ipo_years (ipo_sme=1 adds SME), recalculated by market master. code SEARCHED = 'My searches', filled by the dashboard search.  
Rows: 2

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| watchlist_id | smallint unsigned | NO | PRI |  |  |
| code | varchar(30) | NO | UNI |  |  |
| name | varchar(80) | NO |  |  |  |
| kind | varchar(10) | NO |  | MANUAL | MANUAL = you add stocks \| IPO = filled from NSE listing dates |
| ipo_years | tinyint unsigned | YES |  |  | IPO lists: listed on NSE within this many years |
| ipo_sme | tinyint(1) | NO |  | 0 | IPO lists: 1 = include NSE SME (Emerge) listings |
| notes | varchar(255) | YES |  |  |  |
| active | tinyint(1) | NO |  | 1 |  |
| created_at | datetime | YES |  | CURRENT_TIMESTAMP |  |
| refreshed_at | datetime | YES |  |  | IPO lists: last time members were recalculated |

Keys: PRIMARY (watchlist_id) unique; code (code) unique

Sample (latest rows):
| watchlist_id | code | name | kind | ipo_years | ipo_sme | notes | active | created_at | refreshed_at |
|---|---|---|---|---|---|---|---|---|---|
| 2 | MYFAVORITE | myfavorite | MANUAL |  | 0 |  | 1 | 2026-10-20 11:40:23 |  |
| 1 | IPO3Y | IPOs, last 3 years | IPO | 3 | 0 |  | 1 | 2026-10-19 21:13:42 | 2026-10-20 11:39:59 |

### watchlist_item
Stocks in each watchlist. removed_on NULL = in the list now. Stocks in an active list are part of v_universe.  
Rows: 753

| column | type | null | key | default | comment |
|---|---|---|---|---|---|
| watchlist_id | smallint unsigned | NO | PRI |  |  |
| security_id | int unsigned | NO | PRI |  |  |
| added_on | date | NO |  |  |  |
| added_via | varchar(10) | NO |  | manual | search \| web \| cli \| rule |
| note | varchar(255) | YES |  |  |  |
| removed_on | date | YES |  |  | NULL = in the list |

Keys: PRIMARY (watchlist_id,security_id) unique; ix_wi_sec (security_id)
  
References: watchlist_id -> watchlist.watchlist_id; security_id -> security.security_id

Sample (latest rows):
| watchlist_id | security_id | added_on | added_via | note | removed_on |
|---|---|---|---|---|---|
| 2 | 441 | 2026-10-20 | web |  |  |
| 2 | 353 | 2026-10-20 | web |  |  |
| 2 | 292 | 2026-10-20 | web |  |  |

## Views

### v_candle_patterns
candle_pattern with symbol / industry.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `timeframe` char(1), `bar_date` date, `pattern` varchar(30), `direction` varchar(7)

Sample:
| symbol | sec_type | industry | security_id | timeframe | bar_date | pattern | direction |
|---|---|---|---|---|---|---|---|
| NIFTY 500 | INDEX |  | 1 | D | 2026-10-19 | BEAR_ENGULFING | BEAR |
| ABREL | EQ | Realty | 23 | D | 2026-10-19 | BEAR_ENGULFING | BEAR |
| ARE&M | EQ | Automobile and Auto Components | 34 | D | 2026-10-19 | BEAR_ENGULFING | BEAR |

### v_daily_ind
price_daily + security + indicator_daily + % distance from each SMA.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `trade_date` date, `open` decimal(14,4), `high` decimal(14,4), `low` decimal(14,4), `close` decimal(14,4), `volume` bigint unsigned, `sma20` decimal(14,4), `sma50` decimal(14,4), `sma100` decimal(14,4), `sma200` decimal(14,4), `rsi14` decimal(7,3), `pct_vs_sma20` decimal(21,2), `pct_vs_sma50` decimal(21,2), `pct_vs_sma100` decimal(21,2), `pct_vs_sma200` decimal(21,2)

Sample:
| symbol | sec_type | industry | security_id | trade_date | open | high | low | close | volume | sma20 | sma50 | sma100 | sma200 | rsi14 | pct_vs_sma20 | pct_vs_sma50 | pct_vs_sma100 | pct_vs_sma200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY 500 | INDEX |  | 1 | 2026-10-19 | 22270.65 | 22298.95 | 22012.6 | 22041.6 | 0 | 22208.44 | 22869.118 | 22961.247 | 22863.3385 | 42.33 | -0.75 | -3.62 | -4.01 | -3.59 |
| 360ONE | EQ | Financial Services | 2 | 2026-10-19 | 1075 | 1075 | 1043.2 | 1055 | 1696837 | 1061.8 | 1115.16 | 1112.638 | 1101.9425 | 43.985 | -0.64 | -5.39 | -5.18 | -4.26 |
| ABB | EQ | Capital Goods | 3 | 2026-10-19 | 6800 | 7019.5 | 6771 | 6974 | 557390 | 6949.875 | 7254.82 | 7211.525 | 6645.7475 | 48.219 | 0.35 | -3.87 | -3.29 | 4.94 |

### v_monthly_ind
price_monthly + indicators + % distance from each SMA.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `month_start` date, `open` decimal(14,4), `high` decimal(14,4), `low` decimal(14,4), `close` decimal(14,4), `volume` bigint unsigned, `is_partial` tinyint(1), `sma20` decimal(14,4), `sma50` decimal(14,4), `rsi14` decimal(7,3), `pct_vs_sma20` decimal(21,2), `pct_vs_sma50` decimal(21,2)

Sample:
| symbol | sec_type | industry | security_id | month_start | open | high | low | close | volume | is_partial | sma20 | sma50 | rsi14 | pct_vs_sma20 | pct_vs_sma50 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY 500 | INDEX |  | 1 | 2018-10-01 | 8649.29 | 8999.65 | 8370.79 | 8753.45 | 0 | 0 |  |  |  |  |  |
| NIFTY 500 | INDEX |  | 1 | 2018-11-01 | 8798.29 | 9134.35 | 8742.5 | 9109.15 | 0 | 0 |  |  |  |  |  |
| NIFTY 500 | INDEX |  | 1 | 2018-12-01 | 9153.6 | 9258.35 | 8646.54 | 9170 | 0 | 0 |  |  |  |  |  |

### v_scan_results
scan_result + scan name / priority + symbol / industry.

Columns: `scan_date` date, `priority` tinyint unsigned, `scan_code` varchar(30), `scan_name` varchar(60), `timeframe` char(1), `symbol` varchar(40), `industry` varchar(100), `security_id` int unsigned, `close` decimal(14,4), `chg_pct` decimal(9,3), `vol_ratio` decimal(9,2), `rsi_d` decimal(7,3), `details` varchar(500)

Sample:
| scan_date | priority | scan_code | scan_name | timeframe | symbol | industry | security_id | close | chg_pct | vol_ratio | rsi_d | details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-01-01 | 1 | HIGH_12M | 12-month high | D | AIAENG | Capital Goods | 6 | 4030.1 | 0.314 | 1.12 | 62.886 | {"prev_high": 4080.0} |
| 2026-01-01 | 1 | HIGH_12M | 12-month high | D | APLAPOLLO | Capital Goods | 7 | 1970 | 2.926 | 3.7 | 81.052 | {"prev_high": 1936.0} |
| 2026-01-01 | 1 | HIGH_12M | 12-month high | D | ADANIENSOL | Power | 16 | 1046.4 | 1.854 | 2.83 | 64.515 | {"prev_high": 1050.0} |

### v_universe
Everything the jobs load and scan: current members of active indices, the indices themselves and stocks in active watchlists. exchange = NSE, or BSE for BSE-only stocks.

Columns: `security_id` int unsigned, `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `name` varchar(200), `industry` varchar(100), `exchange` varchar(10)

Sample:
| security_id | symbol | sec_type | name | industry | exchange |
|---|---|---|---|---|---|
| 1 | NIFTY 500 | INDEX | Nifty 500 |  | NSE |
| 2 | 360ONE | EQ | 360 ONE WAM Ltd. | Financial Services | NSE |
| 3 | ABB | EQ | ABB India Ltd. | Capital Goods | NSE |

### v_weekly_ind
price_weekly + indicators + % distance from each SMA.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `week_start` date, `open` decimal(14,4), `high` decimal(14,4), `low` decimal(14,4), `close` decimal(14,4), `volume` bigint unsigned, `is_partial` tinyint(1), `sma20` decimal(14,4), `sma50` decimal(14,4), `sma100` decimal(14,4), `rsi14` decimal(7,3), `pct_vs_sma20` decimal(21,2), `pct_vs_sma50` decimal(21,2), `pct_vs_sma100` decimal(21,2)

Sample:
| symbol | sec_type | industry | security_id | week_start | open | high | low | close | volume | is_partial | sma20 | sma50 | sma100 | rsi14 | pct_vs_sma20 | pct_vs_sma50 | pct_vs_sma100 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY 500 | INDEX |  | 1 | 2018-10-08 | 8649.29 | 8783.9 | 8643.35 | 8767.1 | 0 | 0 |  |  |  |  |  |  |  |
| NIFTY 500 | INDEX |  | 1 | 2018-10-15 | 8815.15 | 8999.65 | 8595.45 | 8640.65 | 0 | 0 |  |  |  |  |  |  |  |
| NIFTY 500 | INDEX |  | 1 | 2018-10-22 | 8717.25 | 8719.5 | 8370.79 | 8417.25 | 0 | 0 |  |  |  |  |  |  |  |

## Front-end guide

**Keys.** Join everything on `security_id`. Dates are `DATE` (no time). Daily data uses `trade_date`,
weekly `week_start` (Monday), monthly `month_start` (1st of month).

**Prices are adjusted** for splits/bonuses, so % changes across any range are valid. A stock's history
can be rewritten when a corporate action is detected (see `corp_action`) - don't cache old prices forever.

**Trading calendar.** A trading day is any `trade_date` in `price_daily`. "Previous trading day" of D is
`SELECT MAX(trade_date) FROM price_daily WHERE trade_date < D`. N sessions back:
`SELECT DISTINCT trade_date FROM price_daily WHERE trade_date < D ORDER BY trade_date DESC LIMIT 1 OFFSET N-1`.

**Partial bars.** The latest week/month has `is_partial = 1` until it closes; its indicators and
patterns can still change.

**Index members** come from today's NSE lists (`valid_to IS NULL`). History of membership only exists
from the date this system started, so past snapshots use today's members.

**Indices without a price.** Some sectoral indices have no price from the provider (their
`index_master.security_id` has no rows in `price_daily`). Use the members' average change instead.

### Recipes

Snapshot of every stock on day D vs base day B (gainers / losers / breadth):
```sql
SELECT s.symbol, s.name, s.industry, c.close, b.close AS base_close,
       ROUND((c.close / b.close - 1) * 100, 2) AS chg_pct, c.volume, i.rsi14, i.sma50, i.sma200
FROM security s
JOIN price_daily c ON c.security_id = s.security_id AND c.trade_date = :d
JOIN price_daily b ON b.security_id = s.security_id AND b.trade_date = :b
LEFT JOIN indicator_daily i ON i.security_id = s.security_id AND i.trade_date = :d
WHERE s.sec_type = 'EQ'
  AND s.security_id IN (SELECT security_id FROM index_membership m
                        JOIN index_master x USING (index_id)
                        WHERE x.code = 'NIFTY500' AND m.valid_to IS NULL)
ORDER BY chg_pct DESC;
```

Sector performance on day D (equal-weight average of members):
```sql
SELECT x.code, x.name, COUNT(*) AS members,
       ROUND(AVG((c.close / b.close - 1) * 100), 2) AS avg_chg_pct,
       SUM(c.close > b.close) AS advances, SUM(c.close < b.close) AS declines
FROM index_master x
JOIN index_membership m ON m.index_id = x.index_id AND m.valid_to IS NULL
JOIN price_daily c ON c.security_id = m.security_id AND c.trade_date = :d
JOIN price_daily b ON b.security_id = m.security_id AND b.trade_date = :b
WHERE x.active = 1 AND x.category = 'SECTORAL'
GROUP BY x.index_id ORDER BY avg_chg_pct DESC;
```

Patterns found on day D:
```sql
SELECT symbol, pattern, direction FROM v_candle_patterns
WHERE timeframe = 'D' AND bar_date = :d AND sec_type = 'EQ' ORDER BY direction, pattern;
```

Scan hits on day D, grouped by priority:
```sql
SELECT priority, scan_name, symbol, industry, chg_pct, vol_ratio, rsi_d, details
FROM v_scan_results WHERE scan_date = :d ORDER BY priority, scan_code, vol_ratio DESC;
```

One stock's chart data:
```sql
SELECT trade_date, open, high, low, close, volume, sma50, sma200, rsi14
FROM v_daily_ind WHERE symbol = :symbol AND trade_date BETWEEN :from AND :to ORDER BY trade_date;
```

