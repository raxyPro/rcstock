-- =====================================================================
-- rcstock market database  (MySQL 8 / MariaDB 10.6+)
-- Broker-independent: our own security_id everywhere; broker IDs live
-- only in security_map. Changing broker = new provider + new map rows.
-- =====================================================================

CREATE TABLE IF NOT EXISTS provider (
  provider_id          TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code                 VARCHAR(20)  NOT NULL UNIQUE COMMENT 'zerodha, dhan, breeze ...',
  name                 VARCHAR(60)  NOT NULL,
  adjusts_corp_actions TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '1 = returns split/bonus adjusted history'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS security (
  security_id  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  exchange     VARCHAR(10)  NOT NULL DEFAULT 'NSE',
  symbol       VARCHAR(40)  NOT NULL COMMENT 'exchange symbol (EQ) or index name (INDEX)',
  sec_type     ENUM('EQ','INDEX') NOT NULL DEFAULT 'EQ',
  isin         CHAR(12)     NULL,
  name         VARCHAR(200) NULL,
  series       VARCHAR(5)   NULL,
  industry     VARCHAR(100) NULL COMMENT 'NSE industry from index constituent files (BSE industry for BSE-only stocks)',
  active       TINYINT(1)   NOT NULL DEFAULT 1,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_security (exchange, symbol, sec_type),
  KEY ix_isin (isin)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS security_map (
  security_id       INT UNSIGNED     NOT NULL,
  provider_id       TINYINT UNSIGNED NOT NULL,
  provider_token    VARCHAR(40)      NOT NULL COMMENT 'Zerodha instrument_token, Dhan security_id ...',
  provider_symbol   VARCHAR(60)      NULL,
  provider_exchange VARCHAR(20)      NULL,
  updated_at        DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (security_id, provider_id),
  UNIQUE KEY uq_provider_token (provider_id, provider_token),
  CONSTRAINT fk_map_sec  FOREIGN KEY (security_id) REFERENCES security(security_id),
  CONSTRAINT fk_map_prov FOREIGN KEY (provider_id) REFERENCES provider(provider_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS price_daily (
  security_id INT UNSIGNED     NOT NULL,
  trade_date  DATE             NOT NULL,
  open        DECIMAL(14,4)    NOT NULL,
  high        DECIMAL(14,4)    NOT NULL,
  low         DECIMAL(14,4)    NOT NULL,
  close       DECIMAL(14,4)    NOT NULL,
  volume      BIGINT UNSIGNED  NOT NULL DEFAULT 0,
  provider_id TINYINT UNSIGNED NOT NULL,
  fetched_at  DATETIME         NOT NULL,
  PRIMARY KEY (security_id, trade_date),
  KEY ix_date (trade_date),
  CONSTRAINT fk_pd_sec FOREIGN KEY (security_id) REFERENCES security(security_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS corp_action (
  id                 INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  security_id        INT UNSIGNED     NOT NULL,
  provider_id        TINYINT UNSIGNED NULL,
  detected_on        DATE             NOT NULL,
  first_changed_date DATE             NULL COMMENT 'earliest stored date whose price changed',
  factor             DECIMAL(18,8)    NULL COMMENT 'new_close / old_close, e.g. 0.5 for 1:1 bonus',
  ca_type            VARCHAR(20)      NOT NULL COMMENT 'SPLIT_BONUS | CORRECTION | MANUAL',
  source             VARCHAR(20)      NOT NULL DEFAULT 'DETECTED',
  note               VARCHAR(255)     NULL,
  KEY ix_ca_sec (security_id, detected_on),
  CONSTRAINT fk_ca_sec FOREIGN KEY (security_id) REFERENCES security(security_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS sync_state (
  security_id    INT UNSIGNED     NOT NULL,
  provider_id    TINYINT UNSIGNED NOT NULL,
  first_date     DATE        NULL,
  last_date      DATE        NULL,
  row_count      INT UNSIGNED NULL,
  last_full_sync DATETIME    NULL,
  last_delta     DATETIME    NULL,
  status         VARCHAR(20) NULL COMMENT 'OK | NO_DATA | ERROR | RESYNCED',
  message        VARCHAR(500) NULL,
  PRIMARY KEY (security_id, provider_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS job_log (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job         VARCHAR(40) NOT NULL,
  started_at  DATETIME    NOT NULL,
  finished_at DATETIME    NULL,
  status      VARCHAR(20) NULL,
  items_ok    INT UNSIGNED DEFAULT 0,
  items_fail  INT UNSIGNED DEFAULT 0,
  note        VARCHAR(1000) NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- universe: indices and their members ----------------
CREATE TABLE IF NOT EXISTS index_master (
  index_id         SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code             VARCHAR(40)  NOT NULL UNIQUE,
  name             VARCHAR(100) NOT NULL,
  category         ENUM('BROAD','SECTORAL','THEMATIC') NOT NULL,
  constituent_file VARCHAR(100) NULL COMMENT 'niftyindices.com IndexConstituent file name',
  page_url         VARCHAR(255) NULL,
  security_id      INT UNSIGNED NULL COMMENT 'the index own price series (sec_type INDEX)',
  active           TINYINT(1)   NOT NULL DEFAULT 1,
  members_count    SMALLINT UNSIGNED NULL,
  last_refreshed   DATETIME     NULL,
  refresh_source   VARCHAR(20)  NULL COMMENT 'download | page | manual | cache'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS index_membership (
  index_id    SMALLINT UNSIGNED NOT NULL,
  security_id INT UNSIGNED      NOT NULL,
  valid_from  DATE NOT NULL COMMENT 'first seen in constituent file (first load = load date)',
  valid_to    DATE NULL     COMMENT 'NULL = current member',
  PRIMARY KEY (index_id, security_id, valid_from),
  KEY ix_mem_sec (security_id),
  CONSTRAINT fk_mem_idx FOREIGN KEY (index_id) REFERENCES index_master(index_id),
  CONSTRAINT fk_mem_sec FOREIGN KEY (security_id) REFERENCES security(security_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- derived: weekly / monthly bars + 50 SMA ----------------
CREATE TABLE IF NOT EXISTS price_monthly (
  security_id     INT UNSIGNED  NOT NULL,
  month_start     DATE          NOT NULL,
  open            DECIMAL(14,4) NOT NULL,
  high            DECIMAL(14,4) NOT NULL,
  low             DECIMAL(14,4) NOT NULL,
  close           DECIMAL(14,4) NOT NULL,
  volume          BIGINT UNSIGNED NOT NULL DEFAULT 0,
  trade_days      SMALLINT UNSIGNED NOT NULL,
  last_trade_date DATE          NOT NULL,
  is_partial      TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '1 = current, still-running month',
  PRIMARY KEY (security_id, month_start)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS price_weekly (
  security_id     INT UNSIGNED  NOT NULL,
  week_start      DATE          NOT NULL COMMENT 'Monday of the week',
  open            DECIMAL(14,4) NOT NULL,
  high            DECIMAL(14,4) NOT NULL,
  low             DECIMAL(14,4) NOT NULL,
  close           DECIMAL(14,4) NOT NULL,
  volume          BIGINT UNSIGNED NOT NULL DEFAULT 0,
  trade_days      SMALLINT UNSIGNED NOT NULL,
  last_trade_date DATE          NOT NULL,
  is_partial      TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '1 = current, still-running week',
  PRIMARY KEY (security_id, week_start)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- indicators: daily SMA 20/50/100/200, weekly SMA 20/50/100, monthly SMA 20/50; RSI(14) Wilder on all
CREATE TABLE IF NOT EXISTS indicator_daily (
  security_id INT UNSIGNED NOT NULL,
  trade_date  DATE         NOT NULL,
  sma20  DECIMAL(14,4) NULL,
  sma50  DECIMAL(14,4) NULL,
  sma100 DECIMAL(14,4) NULL,
  sma200 DECIMAL(14,4) NULL,
  rsi14  DECIMAL(7,3)  NULL,
  PRIMARY KEY (security_id, trade_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS indicator_weekly (
  security_id INT UNSIGNED NOT NULL,
  week_start  DATE         NOT NULL,
  sma20  DECIMAL(14,4) NULL,
  sma50  DECIMAL(14,4) NULL,
  sma100 DECIMAL(14,4) NULL,
  rsi14  DECIMAL(7,3)  NULL,
  PRIMARY KEY (security_id, week_start)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS indicator_monthly (
  security_id INT UNSIGNED NOT NULL,
  month_start DATE         NOT NULL,
  sma20  DECIMAL(14,4) NULL,
  sma50  DECIMAL(14,4) NULL,
  rsi14  DECIMAL(7,3)  NULL,
  PRIMARY KEY (security_id, month_start)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS candle_pattern (
  security_id INT UNSIGNED NOT NULL,
  timeframe   CHAR(1)      NOT NULL COMMENT 'D daily, W weekly (bar_date = Monday), M monthly (bar_date = 1st)',
  bar_date    DATE         NOT NULL,
  pattern     VARCHAR(30)  NOT NULL,
  direction   VARCHAR(7)   NOT NULL COMMENT 'BULL | BEAR | NEUTRAL',
  PRIMARY KEY (security_id, timeframe, bar_date, pattern),
  KEY ix_cp_date (timeframe, bar_date, pattern)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS build_state (
  security_id INT UNSIGNED NOT NULL,
  timeframe   CHAR(1)      NOT NULL,
  built_at    DATETIME     NOT NULL,
  last_bar    DATE         NULL,
  PRIMARY KEY (security_id, timeframe)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- scanners ----------------
CREATE TABLE IF NOT EXISTS scan_definition (
  scan_code   VARCHAR(30)  NOT NULL PRIMARY KEY,
  priority    TINYINT UNSIGNED NOT NULL,
  timeframe   CHAR(1)      NULL COMMENT 'D / W / M, NULL = uses several timeframes',
  name        VARCHAR(60)  NOT NULL,
  description VARCHAR(255) NOT NULL,
  sort_order  SMALLINT UNSIGNED NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS scan_result (
  scan_date   DATE          NOT NULL COMMENT 'trading day the scan was evaluated as of',
  scan_code   VARCHAR(30)   NOT NULL,
  security_id INT UNSIGNED  NOT NULL,
  close       DECIMAL(14,4) NOT NULL,
  chg_pct     DECIMAL(9,3)  NULL COMMENT '1-day change on scan_date',
  vol_ratio   DECIMAL(9,2)  NULL COMMENT 'volume / previous 20-day average',
  rsi_d       DECIMAL(7,3)  NULL,
  details     VARCHAR(500)  NULL COMMENT 'JSON with the values that triggered the scan',
  PRIMARY KEY (scan_date, scan_code, security_id),
  KEY ix_scan_sec (security_id, scan_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS scan_run (
  scan_date  DATE     NOT NULL PRIMARY KEY,
  run_at     DATETIME NOT NULL,
  securities SMALLINT UNSIGNED NOT NULL,
  hits       INT UNSIGNED NOT NULL,
  seconds    DECIMAL(8,1) NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- every listed stock (search, IPO lists) ----------------
CREATE TABLE IF NOT EXISTS listing (
  exchange     VARCHAR(10)   NOT NULL COMMENT 'NSE | BSE',
  symbol       VARCHAR(40)   NOT NULL COMMENT 'NSE symbol / BSE scrip id',
  board        VARCHAR(5)    NOT NULL DEFAULT 'MAIN' COMMENT 'MAIN | SME',
  isin         CHAR(12)      NULL,
  name         VARCHAR(200)  NULL,
  series       VARCHAR(5)    NULL COMMENT 'NSE series (EQ, BE, SM ...) / BSE group',
  scrip_code   VARCHAR(12)   NULL COMMENT 'BSE numeric scrip code',
  listing_date DATE          NULL COMMENT 'NSE date of listing (the BSE list has none)',
  face_value   DECIMAL(12,2) NULL,
  industry     VARCHAR(100)  NULL,
  on_nse       TINYINT(1)    NOT NULL DEFAULT 1 COMMENT 'BSE rows: 1 = same company also trades on NSE, so the NSE row is used',
  source       VARCHAR(20)   NULL COMMENT 'download | cache | manual | provider',
  last_seen    DATE          NOT NULL COMMENT 'last refresh that still listed it, older than the newest = delisted or suspended',
  PRIMARY KEY (exchange, symbol),
  KEY ix_listing_isin (isin),
  KEY ix_listing_date (listing_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- watchlists: their stocks join the universe ----------------
CREATE TABLE IF NOT EXISTS watchlist (
  watchlist_id SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code         VARCHAR(30)  NOT NULL UNIQUE,
  name         VARCHAR(80)  NOT NULL,
  kind         VARCHAR(10)  NOT NULL DEFAULT 'MANUAL' COMMENT 'MANUAL = you add stocks | IPO = filled from NSE listing dates',
  ipo_years    TINYINT UNSIGNED NULL COMMENT 'IPO lists: listed on NSE within this many years',
  ipo_sme      TINYINT(1)   NOT NULL DEFAULT 0 COMMENT 'IPO lists: 1 = include NSE SME (Emerge) listings',
  notes        VARCHAR(255) NULL,
  active       TINYINT(1)   NOT NULL DEFAULT 1,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  refreshed_at DATETIME     NULL COMMENT 'IPO lists: last time members were recalculated'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS watchlist_item (
  watchlist_id SMALLINT UNSIGNED NOT NULL,
  security_id  INT UNSIGNED      NOT NULL,
  added_on     DATE         NOT NULL,
  added_via    VARCHAR(10)  NOT NULL DEFAULT 'manual' COMMENT 'search | web | cli | rule',
  note         VARCHAR(255) NULL,
  removed_on   DATE         NULL COMMENT 'NULL = in the list',
  PRIMARY KEY (watchlist_id, security_id),
  KEY ix_wi_sec (security_id),
  CONSTRAINT fk_wi_list FOREIGN KEY (watchlist_id) REFERENCES watchlist(watchlist_id),
  CONSTRAINT fk_wi_sec  FOREIGN KEY (security_id) REFERENCES security(security_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- stocks with futures and options on NSE ----------------
CREATE TABLE IF NOT EXISTS fno_stock (
  symbol    VARCHAR(40)  NOT NULL PRIMARY KEY COMMENT 'NSE symbol of the underlying stock',
  lot_size  INT UNSIGNED NULL COMMENT 'lot size of the nearest futures contract',
  source    VARCHAR(20)  NULL COMMENT 'provider (Kite NFO list) | nse (fo_mktlots.csv)',
  last_seen DATE         NOT NULL COMMENT 'last refresh that listed it, older than the newest = no longer in F&O'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- stock notes and trade journal (entered in the dashboard) ----------------
CREATE TABLE IF NOT EXISTS stock_note (
  note_id     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  security_id INT UNSIGNED NOT NULL,
  note        TEXT         NOT NULL,
  created_at  DATETIME     DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME     NULL,
  KEY ix_note_sec (security_id, created_at),
  CONSTRAINT fk_note_sec FOREIGN KEY (security_id) REFERENCES security(security_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS journal_trade (
  trade_id     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  security_id  INT UNSIGNED  NOT NULL,
  status       VARCHAR(9)    NOT NULL DEFAULT 'OPEN' COMMENT 'PLANNED (waiting for the open of the entry day) | OPEN | CLOSED | CANCELLED',
  amount       DECIMAL(14,2) NOT NULL COMMENT 'money to invest',
  entry_date   DATE          NOT NULL COMMENT 'buy day (moved to the next trading day if no trading that day)',
  entry_price  DECIMAL(14,4) NULL     COMMENT 'default = open price of the entry day',
  qty          INT UNSIGNED  NULL     COMMENT 'whole shares = FLOOR(amount / entry_price)',
  stop_loss    DECIMAL(14,4) NULL,
  target       DECIMAL(14,4) NULL,
  entry_reason TEXT          NULL,
  exit_date    DATE          NULL,
  exit_price   DECIMAL(14,4) NULL,
  exit_reason  TEXT          NULL,
  created_at   DATETIME      DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_jt_status (status, entry_date),
  KEY ix_jt_sec (security_id),
  CONSTRAINT fk_jt_sec FOREIGN KEY (security_id) REFERENCES security(security_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS journal_event (
  event_id   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  trade_id   INT UNSIGNED NOT NULL,
  event_date DATE         NOT NULL,
  kind       VARCHAR(8)   NOT NULL COMMENT 'PLAN | OPEN | ADJUST | NOTE | CLOSE | CANCEL',
  detail     TEXT         NULL,
  created_at DATETIME     DEFAULT CURRENT_TIMESTAMP,
  KEY ix_je_trade (trade_id, event_id),
  CONSTRAINT fk_je_trade FOREIGN KEY (trade_id) REFERENCES journal_trade(trade_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- report: 50 SMA cross trades per stock (saved per data date) ----------------
CREATE TABLE IF NOT EXISTS sma_cross_run (
  run_id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  security_id INT UNSIGNED NOT NULL,
  asof        DATE         NOT NULL COMMENT 'last daily price used',
  computed_at DATETIME     NOT NULL,
  summary     TEXT         NULL COMMENT 'JSON: per timeframe totals',
  UNIQUE KEY uq_scr (security_id, asof)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS sma_cross_trade (
  run_id        INT UNSIGNED  NOT NULL,
  tf            CHAR(1)       NOT NULL COMMENT 'D / W / M',
  seq           SMALLINT UNSIGNED NOT NULL,
  entry_date    DATE          NOT NULL COMMENT 'bar that closed above the 50 SMA (bullish cross)',
  entry_price   DECIMAL(14,4) NOT NULL COMMENT 'close of that bar',
  exit_date     DATE          NULL     COMMENT 'bar that closed below the 50 SMA, NULL = still running',
  exit_price    DECIMAL(14,4) NULL,
  last_price    DECIMAL(14,4) NOT NULL COMMENT 'exit price, or the latest close for a running trade',
  bars          SMALLINT UNSIGNED NOT NULL COMMENT 'bars held (sessions / weeks / months)',
  ret_pct       DECIMAL(9,2)  NOT NULL,
  max_up_pct    DECIMAL(9,2)  NULL COMMENT 'highest high during the trade vs entry',
  max_dn_pct    DECIMAL(9,2)  NULL COMMENT 'lowest low during the trade vs entry',
  rsi_entry     DECIMAL(6,2)  NULL,
  dist_sma_pct  DECIMAL(9,2)  NULL COMMENT 'entry close vs the 50 SMA',
  sma_slope_pct DECIMAL(9,2)  NULL COMMENT '50 SMA change over the last 5 bars',
  vol_ratio     DECIMAL(9,2)  NULL COMMENT 'entry bar volume vs the previous 20 bars',
  wk_above      TINYINT(1)    NULL COMMENT 'last completed week closed above its 50 SMA (daily trades)',
  mo_above      TINYINT(1)    NULL COMMENT 'last completed month closed above its 50 SMA (daily and weekly trades)',
  prior_crosses SMALLINT UNSIGNED NULL COMMENT 'bullish crosses in the 20 bars before (choppiness)',
  PRIMARY KEY (run_id, tf, seq)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- price-only indices (Kite index list, no member lists): kept up to date like index price series
CREATE TABLE IF NOT EXISTS index_price (
  security_id      INT UNSIGNED NOT NULL PRIMARY KEY COMMENT 'security row, sec_type INDEX',
  provider_symbol  VARCHAR(60)  NOT NULL COMMENT 'Kite tradingsymbol, e.g. INDIA VIX or SENSEX',
  exchange         VARCHAR(10)  NOT NULL,
  active           TINYINT(1)   NOT NULL DEFAULT 1,
  added_on         DATE         NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------- views for dashboards ----------------
-- universe = current members of active indices + the indices themselves + price-only indices + stocks in active watchlists
CREATE OR REPLACE VIEW v_universe AS
SELECT s.security_id, s.symbol, s.sec_type, s.name, s.industry, s.exchange
FROM security s
WHERE s.security_id IN (SELECT m.security_id FROM index_membership m
                        JOIN index_master i ON i.index_id = m.index_id AND i.active = 1
                        WHERE m.valid_to IS NULL)
   OR s.security_id IN (SELECT i.security_id FROM index_master i WHERE i.active = 1 AND i.security_id IS NOT NULL)
   OR s.security_id IN (SELECT x.security_id FROM index_price x WHERE x.active = 1)
   OR s.security_id IN (SELECT w.security_id FROM watchlist_item w
                        JOIN watchlist l ON l.watchlist_id = w.watchlist_id AND l.active = 1
                        WHERE w.removed_on IS NULL);

CREATE OR REPLACE VIEW v_daily_ind AS
SELECT s.symbol, s.sec_type, s.industry, p.security_id, p.trade_date, p.open, p.high, p.low, p.close, p.volume,
       i.sma20, i.sma50, i.sma100, i.sma200, i.rsi14,
       ROUND((p.close / i.sma20  - 1) * 100, 2) AS pct_vs_sma20,
       ROUND((p.close / i.sma50  - 1) * 100, 2) AS pct_vs_sma50,
       ROUND((p.close / i.sma100 - 1) * 100, 2) AS pct_vs_sma100,
       ROUND((p.close / i.sma200 - 1) * 100, 2) AS pct_vs_sma200
FROM price_daily p
JOIN security s            ON s.security_id = p.security_id
LEFT JOIN indicator_daily i ON i.security_id = p.security_id AND i.trade_date = p.trade_date;

CREATE OR REPLACE VIEW v_weekly_ind AS
SELECT s.symbol, s.sec_type, s.industry, p.security_id, p.week_start, p.open, p.high, p.low, p.close, p.volume,
       p.is_partial, i.sma20, i.sma50, i.sma100, i.rsi14,
       ROUND((p.close / i.sma20  - 1) * 100, 2) AS pct_vs_sma20,
       ROUND((p.close / i.sma50  - 1) * 100, 2) AS pct_vs_sma50,
       ROUND((p.close / i.sma100 - 1) * 100, 2) AS pct_vs_sma100
FROM price_weekly p
JOIN security s             ON s.security_id = p.security_id
LEFT JOIN indicator_weekly i ON i.security_id = p.security_id AND i.week_start = p.week_start;

CREATE OR REPLACE VIEW v_monthly_ind AS
SELECT s.symbol, s.sec_type, s.industry, p.security_id, p.month_start, p.open, p.high, p.low, p.close, p.volume,
       p.is_partial, i.sma20, i.sma50, i.rsi14,
       ROUND((p.close / i.sma20 - 1) * 100, 2) AS pct_vs_sma20,
       ROUND((p.close / i.sma50 - 1) * 100, 2) AS pct_vs_sma50
FROM price_monthly p
JOIN security s              ON s.security_id = p.security_id
LEFT JOIN indicator_monthly i ON i.security_id = p.security_id AND i.month_start = p.month_start;

CREATE OR REPLACE VIEW v_candle_patterns AS
SELECT s.symbol, s.sec_type, s.industry, c.security_id, c.timeframe, c.bar_date, c.pattern, c.direction
FROM candle_pattern c JOIN security s ON s.security_id = c.security_id;

CREATE OR REPLACE VIEW v_scan_results AS
SELECT r.scan_date, d.priority, r.scan_code, d.name AS scan_name, d.timeframe, s.symbol, s.industry,
       r.security_id, r.close, r.chg_pct, r.vol_ratio, r.rsi_d, r.details
FROM scan_result r
JOIN scan_definition d ON d.scan_code = r.scan_code
JOIN security s        ON s.security_id = r.security_id;

-- ---------------- trades from all brokers (market trades) ----------------
-- One row per fill (Dhan, Zerodha) or per order and day (ICICI gives order-level rows).
-- Re-syncing a trade that is already here only refreshes the brokerage / tax columns.
CREATE TABLE IF NOT EXISTS tradeall (
  id             BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  broker         VARCHAR(12)   NOT NULL COMMENT 'ICICI, DHAN, ZERODHA',
  account        VARCHAR(30)   NOT NULL DEFAULT '' COMMENT 'broker client id',
  segment        VARCHAR(10)   NOT NULL COMMENT 'EQUITY, FNO, CURRENCY, COMMODITY',
  exchange       VARCHAR(10)   NOT NULL COMMENT 'NSE, BSE, NFO, BFO, CDS, MCX',
  trade_date     DATE          NOT NULL,
  trade_time     DATETIME      NULL     COMMENT 'exchange fill time when the broker gives it',
  order_id       VARCHAR(40)   NOT NULL,
  trade_id       VARCHAR(40)   NOT NULL DEFAULT '' COMMENT 'exchange trade id, blank for order-level rows (ICICI)',
  symbol         VARCHAR(40)   NOT NULL COMMENT 'underlying or stock, in the broker code (ICICI uses its own codes e.g. RELIND)',
  trading_symbol VARCHAR(80)   NULL     COMMENT 'full contract name as the broker shows it',
  isin           CHAR(12)      NULL,
  instrument     VARCHAR(4)    NOT NULL COMMENT 'EQ, FUT, CE, PE',
  expiry         DATE          NULL,
  strike         DECIMAL(14,2) NULL,
  side           VARCHAR(4)    NOT NULL COMMENT 'BUY, SELL',
  qty            DECIMAL(16,2) NOT NULL,
  price          DECIMAL(14,4) NOT NULL,
  trade_value    DECIMAL(18,2) NOT NULL COMMENT 'qty x price',
  product        VARCHAR(20)   NULL     COMMENT 'CNC, MIS, NRML, MARGIN, INTRADAY ... as the broker names it',
  order_type     VARCHAR(20)   NULL,
  brokerage      DECIMAL(12,2) NULL,
  stt            DECIMAL(12,2) NULL,
  exch_charges   DECIMAL(12,2) NULL     COMMENT 'exchange transaction charges',
  sebi_fee       DECIMAL(12,2) NULL,
  gst            DECIMAL(12,2) NULL,
  stamp_duty     DECIMAL(12,2) NULL,
  taxes_total    DECIMAL(12,2) NULL     COMMENT 'taxes as one amount when the broker does not split them (ICICI)',
  total_charges  DECIMAL(12,2) NULL     COMMENT 'brokerage + all taxes and charges',
  source         VARCHAR(8)    NOT NULL DEFAULT 'API' COMMENT 'API or CSV',
  raw_json       TEXT          NULL     COMMENT 'the broker row as received',
  created_at     DATETIME      DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_trade (broker, exchange, order_id, trade_id),
  KEY ix_trade_date (trade_date),
  KEY ix_symbol (symbol, trade_date),
  KEY ix_broker_seg (broker, segment, trade_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
