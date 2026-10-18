# rcstock database reference
Generated 2026-10-18 12:00 by `market dumpdb` from MySQL 8.0.34. Re-run it after schema changes.

Daily data: 2018-10-12 to 2026-10-16 (1986 trading days).

## Contents
| Object | Type | Rows | What it holds |
|---|---|---|---|
| [candle_pattern](#candle_pattern) | table | 349,473 | Candlestick patterns found, one row per pattern per bar. timeframe D/W/M; bar_date = trade_date / week_start / month_start. |
| [corp_action](#corp_action) | table | 0 | Splits / bonuses / corrections detected by the daily job (history was re-downloaded). |
| [index_master](#index_master) | table | 36 | Indices: Nifty 50, Nifty 500 and NSE sectoral indices. security_id = the index's own price series (NULL price if the provider has none). |
| [index_membership](#index_membership) | table | 1,225 | Which stocks are in which index. valid_to NULL = current member; members that leave keep their row with valid_to set. |
| [indicator_daily](#indicator_daily) | table | 972,249 | Daily SMA 20/50/100/200 and RSI(14), same key as price_daily. |
| [indicator_monthly](#indicator_monthly) | table | 47,616 | Monthly SMA 20/50 and RSI(14), same key as price_monthly. |
| [indicator_weekly](#indicator_weekly) | table | 205,197 | Weekly SMA 20/50/100 and RSI(14), same key as price_weekly. |
| [price_daily](#price_daily) | table | 972,249 | Daily OHLCV candles, split/bonus adjusted. One row per security per trading day. |
| [price_monthly](#price_monthly) | table | 47,616 | Monthly bars, keyed by the 1st. is_partial=1 for the running month. |
| [price_weekly](#price_weekly) | table | 205,197 | Weekly bars (Mon-Fri), keyed by the Monday. is_partial=1 for the running week. |
| [security](#security) | table | 606 | Master list of stocks (sec_type EQ) and indices (sec_type INDEX). security_id is the key used everywhere. |
| [v_candle_patterns](#v_candle_patterns) | view |  | candle_pattern with symbol / industry. |
| [v_daily_ind](#v_daily_ind) | view |  | price_daily + security + indicator_daily + % distance from each SMA. |
| [v_monthly_ind](#v_monthly_ind) | view |  | price_monthly + indicators + % distance from each SMA. |
| [v_universe](#v_universe) | view |  | All current members of active indices + the indices themselves. |
| [v_weekly_ind](#v_weekly_ind) | view |  | price_weekly + indicators + % distance from each SMA. |
| [build_state](#build_state) | table (operational) | 1,773 | Per-security/timeframe last bar built for indicators. Operational. |
| [job_log](#job_log) | table (operational) | 1 | History of job runs. Operational. |
| [provider](#provider) | table (operational) | 1 | Data sources (brokers). Only security_map holds broker-specific ids. |
| [security_map](#security_map) | table (operational) | 591 | security_id -> the provider's instrument id/symbol. Not needed by a front end. |
| [sync_state](#sync_state) | table (operational) | 591 | Per-security load status (first/last date loaded). Operational. |

## Relationships
```
security 1--* price_daily / price_weekly / price_monthly      (security_id)
price_daily 1--1 indicator_daily                              (security_id, trade_date)
price_weekly 1--1 indicator_weekly                            (security_id, week_start)
price_monthly 1--1 indicator_monthly                          (security_id, month_start)
security 1--* candle_pattern                                  (security_id; timeframe + bar_date)
index_master 1--* index_membership *--1 security              (index_id, security_id)
index_master.security_id --> security (the index's own prices)
security 1--* corp_action
```

## Value lists
- **security.sec_type**: `EQ` (570), `INDEX` (36)
- **security.industry**: `Financial Services` (105), `Capital Goods` (73), `Healthcare` (47), `Consumer Services` (43), `Automobile and Auto Components` (40), `` (36), `Fast Moving Consumer Goods` (28), `Chemicals` (26), `Information Technology` (25), `Services` (24), `Construction` (24), `Power` (23), `Metals & Mining` (20), `Oil Gas & Consumable Fuels` (19), `Realty` (17), `Consumer Durables` (16), `Construction Materials` (12), `Telecommunication` (12), `Media Entertainment & Publication` (10), `Textiles` (5), `Diversified` (1)
- **index_master.category**: `SECTORAL` (34), `BROAD` (2)
- **candle_pattern.timeframe**: `D` (271,492), `W` (63,695), `M` (14,286)
- **candle_pattern.direction**: `NEUTRAL` (126,067), `BEAR` (125,804), `BULL` (97,602)
- **candle_pattern.pattern**: `DOJI` (126,067), `BEAR_ENGULFING` (41,674), `SHOOTING_STAR` (21,470), `BULL_ENGULFING` (21,181), `INVERTED_HAMMER` (20,193), `BULL_HARAMI` (20,041), `HANGING_MAN` (16,106), `HAMMER` (15,043), `BEAR_MARUBOZU` (14,789), `BEAR_HARAMI` (11,177), `DARK_CLOUD_COVER` (9,638), `BULL_MARUBOZU` (9,569), `GRAVESTONE_DOJI` (5,502), `EVENING_STAR` (4,286), `DRAGONFLY_DOJI` (4,226), `PIERCING_LINE` (4,121), `MORNING_STAR` (3,117), `THREE_BLACK_CROWS` (1,162), `THREE_WHITE_SOLDIERS` (111)
- **corp_action.ca_type**: 
- **sync_state.status**: `OK` (591)

### Indices
| code | name | category | members |
|---|---|---|---|
| NIFTY50 | Nifty 50 | BROAD | 50 |
| NIFTY500 | Nifty 500 | BROAD | 500 |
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
Rows: 1,773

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
| 606 | W | 2026-10-18 11:27:29 | 2026-10-12 |
| 606 | M | 2026-10-18 11:27:29 | 2026-10-01 |
| 606 | D | 2026-10-18 11:27:29 | 2026-10-16 |

### candle_pattern
Candlestick patterns found, one row per pattern per bar. timeframe D/W/M; bar_date = trade_date / week_start / month_start.  
Rows: 349,473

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
| 606 | W | 2026-09-28 | DRAGONFLY_DOJI | BULL |
| 606 | W | 2026-08-31 | DARK_CLOUD_COVER | BEAR |
| 606 | W | 2026-08-24 | BULL_MARUBOZU | BULL |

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
Rows: 36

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
| 36 | NIFTYMSITTELECOM | Nifty MidSmall IT & Telecom | SECTORAL | ind_niftymidsmallitAndtelecom_list.csv | https://www.niftyindices.com/indices/equity/sectoral-indi... | 606 | 1 | 20 | 2026-10-18 11:02:16 | download |
| 35 | NIFTYMSHEALTHCARE | Nifty MidSmall Healthcare | SECTORAL | ind_niftymidsmallhealthcare_list.csv | https://www.niftyindices.com/indices/equity/sectoral-indi... | 605 | 1 | 30 | 2026-10-18 11:02:15 | download |
| 34 | NIFTYMSFINSERV | Nifty MidSmall Financial Services | SECTORAL | ind_niftymidsmallfinancailservice_list.csv | https://www.niftyindices.com/indices/equity/sectoral-indi... | 604 | 1 | 30 | 2026-10-18 11:02:15 | download |

### index_membership
Which stocks are in which index. valid_to NULL = current member; members that leave keep their row with valid_to set.  
Rows: 1,225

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
| 36 | 499 | 2026-10-18 |  |
| 36 | 447 | 2026-10-18 |  |
| 36 | 441 | 2026-10-18 |  |

### indicator_daily
Daily SMA 20/50/100/200 and RSI(14), same key as price_daily.  
Rows: 972,249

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
| 606 | 2026-10-16 | 9732.3775 | 9913.703 | 9694.429 | 9358.5105 | 65.237 |
| 606 | 2026-10-15 | 9711.7875 | 9906.593 | 9686.3355 | 9359.407 | 63.253 |
| 606 | 2026-10-14 | 9692.165 | 9900.058 | 9677.4915 | 9361.0583 | 63.015 |

### indicator_monthly
Monthly SMA 20/50 and RSI(14), same key as price_monthly.  
Rows: 47,616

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
| 606 | 2026-10-01 | 9516.7525 | 8944.668 | 54.874 |
| 606 | 2026-09-01 | 9446.0025 | 8863.2978 | 50.29 |
| 606 | 2026-08-01 | 9489.435 | 8796.6844 | 56.404 |

### indicator_weekly
Weekly SMA 20/50/100 and RSI(14), same key as price_weekly.  
Rows: 205,197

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
| 606 | 2026-10-12 | 9734.3625 | 9483.205 | 9666.4136 | 59.77 |
| 606 | 2026-10-05 | 9700.1475 | 9478.272 | 9668.0567 | 54.798 |
| 606 | 2026-09-28 | 9669.475 | 9480.818 | 9675.0908 | 49.42 |

### job_log
History of job runs. Operational.  
Rows: 1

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
| 1 | prices-backfill | 2026-10-18 11:03:43 | 2026-10-18 11:10:47 | OK | 591 | 0 | {'backfill': 591, 'delta': 0, 'resync': 0, 'fail': 0, 'ro... |

### price_daily
Daily OHLCV candles, split/bonus adjusted. One row per security per trading day.  
Rows: 972,249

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
| 606 | 2026-10-16 | 10069.6 | 10200.8 | 10028.7 | 10195.8 | 0 | 1 | 2026-10-18 11:03:55 |
| 606 | 2026-10-15 | 10147.75 | 10203.8 | 10066.15 | 10129.7 | 0 | 1 | 2026-10-18 11:03:55 |
| 606 | 2026-10-14 | 10129.15 | 10235 | 10114.95 | 10121.7 | 0 | 1 | 2026-10-18 11:03:55 |

### price_monthly
Monthly bars, keyed by the 1st. is_partial=1 for the running month.  
Rows: 47,616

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
| 606 | 2026-10-01 | 9427.8 | 10235 | 9363.4 | 10195.8 | 0 | 11 | 2026-10-16 | 1 |
| 606 | 2026-09-01 | 10340.1 | 10355.6 | 9278.45 | 9403.95 | 0 | 21 | 2026-09-30 | 0 |
| 606 | 2026-08-01 | 9735.95 | 10414.7 | 9659.65 | 10314 | 0 | 21 | 2026-08-31 | 0 |

### price_weekly
Weekly bars (Mon-Fri), keyed by the Monday. is_partial=1 for the running week.  
Rows: 205,197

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
| 606 | 2026-10-12 | 9874.9 | 10235 | 9809.45 | 10195.8 | 0 | 5 | 2026-10-16 | 0 |
| 606 | 2026-10-05 | 9639.5 | 9878.9 | 9541.5 | 9858.75 | 0 | 5 | 2026-10-09 | 0 |
| 606 | 2026-09-28 | 9548.35 | 9570.4 | 9278.45 | 9546.4 | 0 | 4 | 2026-10-01 | 0 |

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

### security
Master list of stocks (sec_type EQ) and indices (sec_type INDEX). security_id is the key used everywhere.  
Rows: 606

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
| 606 | NSE | NIFTY MIDSMALL IT & TELECOM | INDEX |  | Nifty MidSmall IT & Telecom |  |  | 1 | 2026-10-18 10:51:31 | 2026-10-18 10:51:31 |
| 605 | NSE | NIFTY MIDSMALL HEALTHCARE | INDEX |  | Nifty MidSmall Healthcare |  |  | 1 | 2026-10-18 10:51:30 | 2026-10-18 10:51:30 |
| 604 | NSE | NIFTY MIDSMALL FINANCIAL SERVICES | INDEX |  | Nifty MidSmall Financial Services |  |  | 1 | 2026-10-18 10:51:24 | 2026-10-18 10:51:24 |

### security_map
security_id -> the provider's instrument id/symbol. Not needed by a front end.  
Rows: 591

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
| 606 | 1 | 411913 | NIFTY MS IT TELCM | NSE | 2026-10-18 10:56:58 |
| 605 | 1 | 295689 | NIFTY MIDSML HLTH | NSE | 2026-10-18 11:02:21 |
| 604 | 1 | 411401 | NIFTY MS FIN SERV | NSE | 2026-10-18 10:56:58 |

### sync_state
Per-security load status (first/last date loaded). Operational.  
Rows: 591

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
| 606 | 1 | 2018-10-12 | 2026-10-16 | 1986 | 2026-10-18 11:03:55 |  | OK | BACKFILL: 1986 rows 2018-10-12..2026-10-16 |
| 605 | 1 | 2018-10-12 | 2026-10-16 | 1986 | 2026-10-18 11:03:54 |  | OK | BACKFILL: 1986 rows 2018-10-12..2026-10-16 |
| 604 | 1 | 2018-10-12 | 2026-10-16 | 1986 | 2026-10-18 11:03:54 |  | OK | BACKFILL: 1986 rows 2018-10-12..2026-10-16 |

## Views

### v_candle_patterns
candle_pattern with symbol / industry.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `timeframe` char(1), `bar_date` date, `pattern` varchar(30), `direction` varchar(7)

Sample:
| symbol | sec_type | industry | security_id | timeframe | bar_date | pattern | direction |
|---|---|---|---|---|---|---|---|
| AUBANK | EQ | Financial Services | 8 | D | 2026-10-16 | BEAR_ENGULFING | BEAR |
| AWL | EQ | Fast Moving Consumer Goods | 9 | D | 2026-10-16 | BEAR_ENGULFING | BEAR |
| ABCAPITAL | EQ | Financial Services | 22 | D | 2026-10-16 | BEAR_ENGULFING | BEAR |

### v_daily_ind
price_daily + security + indicator_daily + % distance from each SMA.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `trade_date` date, `open` decimal(14,4), `high` decimal(14,4), `low` decimal(14,4), `close` decimal(14,4), `volume` bigint unsigned, `sma20` decimal(14,4), `sma50` decimal(14,4), `sma100` decimal(14,4), `sma200` decimal(14,4), `rsi14` decimal(7,3), `pct_vs_sma20` decimal(21,2), `pct_vs_sma50` decimal(21,2), `pct_vs_sma100` decimal(21,2), `pct_vs_sma200` decimal(21,2)

Sample:
| symbol | sec_type | industry | security_id | trade_date | open | high | low | close | volume | sma20 | sma50 | sma100 | sma200 | rsi14 | pct_vs_sma20 | pct_vs_sma50 | pct_vs_sma100 | pct_vs_sma200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY 500 | INDEX |  | 1 | 2026-10-16 | 22230.95 | 22292.2 | 22096 | 22270.05 | 0 | 22248.3875 | 22902.875 | 22969.803 | 22872.0318 | 47.263 | 0.1 | -2.76 | -3.05 | -2.63 |
| 360ONE | EQ | Financial Services | 2 | 2026-10-16 | 1092 | 1112 | 1058 | 1075 | 1568377 | 1062.705 | 1117.78 | 1113.341 | 1102.5645 | 49.238 | 1.16 | -3.83 | -3.44 | -2.5 |
| ABB | EQ | Capital Goods | 3 | 2026-10-16 | 6800 | 6916 | 6663 | 6801 | 371620 | 6964.7 | 7270.04 | 7209.825 | 6636.7925 | 41.095 | -2.35 | -6.45 | -5.67 | 2.47 |

### v_monthly_ind
price_monthly + indicators + % distance from each SMA.

Columns: `symbol` varchar(40), `sec_type` enum('EQ','INDEX'), `industry` varchar(100), `security_id` int unsigned, `month_start` date, `open` decimal(14,4), `high` decimal(14,4), `low` decimal(14,4), `close` decimal(14,4), `volume` bigint unsigned, `is_partial` tinyint(1), `sma20` decimal(14,4), `sma50` decimal(14,4), `rsi14` decimal(7,3), `pct_vs_sma20` decimal(21,2), `pct_vs_sma50` decimal(21,2)

Sample:
| symbol | sec_type | industry | security_id | month_start | open | high | low | close | volume | is_partial | sma20 | sma50 | rsi14 | pct_vs_sma20 | pct_vs_sma50 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTY 500 | INDEX |  | 1 | 2018-10-01 | 8649.29 | 8999.65 | 8370.79 | 8753.45 | 0 | 0 |  |  |  |  |  |
| NIFTY 500 | INDEX |  | 1 | 2018-11-01 | 8798.29 | 9134.35 | 8742.5 | 9109.15 | 0 | 0 |  |  |  |  |  |
| NIFTY 500 | INDEX |  | 1 | 2018-12-01 | 9153.6 | 9258.35 | 8646.54 | 9170 | 0 | 0 |  |  |  |  |  |

### v_universe
All current members of active indices + the indices themselves.

Columns: `security_id` int unsigned, `symbol` varchar(40), `sec_type` varchar(5), `name` varchar(200), `industry` varchar(100)

Sample:
| security_id | symbol | sec_type | name | industry |
|---|---|---|---|---|
| 2 | 360ONE | EQ | 360 ONE WAM Ltd. | Financial Services |
| 3 | ABB | EQ | ABB India Ltd. | Capital Goods |
| 4 | ACC | EQ | ACC Ltd. | Construction Materials |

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

One stock's chart data:
```sql
SELECT trade_date, open, high, low, close, volume, sma50, sma200, rsi14
FROM v_daily_ind WHERE symbol = :symbol AND trade_date BETWEEN :from AND :to ORDER BY trade_date;
```

