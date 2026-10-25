-- =====================================================================
-- rcstock folio: clients, portfolios, holdings (stocks + mutual funds),
-- notes and client reports. Lives in the same rcstock database as market
-- and only READS market's tables (security, price_daily, indicators, scans).
-- Every folio table starts with folio_ so the two modules never collide.
-- Safe to re-run (folio init-db).
-- =====================================================================

CREATE TABLE IF NOT EXISTS folio_client (
  client_id   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name        VARCHAR(120) NOT NULL,
  email       VARCHAR(200) NULL,
  phone       VARCHAR(40)  NULL,
  relation    VARCHAR(10)  NOT NULL DEFAULT 'CLIENT' COMMENT 'SELF | FAMILY | CLIENT',
  notes       VARCHAR(1000) NULL COMMENT 'private notes about the client (never in reports)',
  active      TINYINT(1)   NOT NULL DEFAULT 1,
  created_at  DATETIME     DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS folio_portfolio (
  portfolio_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  client_id    INT UNSIGNED NOT NULL,
  name         VARCHAR(120) NOT NULL,
  purpose      VARCHAR(255) NULL COMMENT 'e.g. long-term compounding, retirement, trading',
  active       TINYINT(1)   NOT NULL DEFAULT 1,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  KEY ix_fp_client (client_id),
  CONSTRAINT fk_fp_client FOREIGN KEY (client_id) REFERENCES folio_client(client_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- mutual fund schemes (AMFI list, loaded by `folio mf`) and their NAVs
CREATE TABLE IF NOT EXISTS folio_mf_scheme (
  scheme_code  INT UNSIGNED NOT NULL PRIMARY KEY COMMENT 'AMFI scheme code',
  name         VARCHAR(255) NOT NULL,
  amc          VARCHAR(120) NULL,
  category     VARCHAR(150) NULL COMMENT 'e.g. Equity Scheme - Mid Cap Fund',
  isin_growth  CHAR(12)     NULL COMMENT 'ISIN div payout / growth',
  isin_reinv   CHAR(12)     NULL COMMENT 'ISIN div reinvestment',
  last_nav     DECIMAL(16,4) NULL,
  last_nav_date DATE        NULL,
  last_seen    DATE         NULL COMMENT 'last AMFI file that listed it',
  KEY ix_mf_name (name(60))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS folio_mf_nav (
  scheme_code INT UNSIGNED  NOT NULL,
  nav_date    DATE          NOT NULL,
  nav         DECIMAL(16,4) NOT NULL,
  source      VARCHAR(10)   NOT NULL DEFAULT 'amfi' COMMENT 'amfi | mfapi | manual',
  PRIMARY KEY (scheme_code, nav_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- one row = one purchase lot. The same stock / fund can be bought many times:
-- lot_no counts 1, 2, 3 ... per portfolio and asset, so each buy keeps its own date and price.
CREATE TABLE IF NOT EXISTS folio_holding (
  holding_id   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  portfolio_id INT UNSIGNED NOT NULL,
  asset_type   VARCHAR(2)   NOT NULL COMMENT 'EQ = stock (NSE or BSE) | MF = mutual fund',
  security_id  INT UNSIGNED NULL COMMENT 'EQ: market security.security_id',
  scheme_code  INT UNSIGNED NULL COMMENT 'MF: folio_mf_scheme.scheme_code',
  lot_no       SMALLINT UNSIGNED NOT NULL,
  buy_date     DATE          NOT NULL,
  qty          DECIMAL(18,4) NOT NULL COMMENT 'shares, or MF units',
  price        DECIMAL(16,4) NOT NULL COMMENT 'buy price per share, or NAV per unit',
  remark       VARCHAR(500)  NULL,
  created_at   DATETIME      DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_fh_pf (portfolio_id, asset_type),
  KEY ix_fh_sec (security_id),
  KEY ix_fh_mf (scheme_code),
  CONSTRAINT fk_fh_pf FOREIGN KEY (portfolio_id) REFERENCES folio_portfolio(portfolio_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- your notes: about a client, a portfolio, or one holding (stock / fund) in a portfolio.
-- in_report = 1 puts the note in the client report.
CREATE TABLE IF NOT EXISTS folio_note (
  note_id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  client_id    INT UNSIGNED NOT NULL,
  portfolio_id INT UNSIGNED NULL,
  asset_type   VARCHAR(2)   NULL,
  security_id  INT UNSIGNED NULL,
  scheme_code  INT UNSIGNED NULL,
  note_date    DATE         NOT NULL,
  verdict      VARCHAR(6)   NULL COMMENT 'holding reviews: HOLD | ADD | TRIM | EXIT | WATCH',
  body         TEXT         NOT NULL,
  in_report    TINYINT(1)   NOT NULL DEFAULT 1,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  KEY ix_fn_client (client_id, note_date),
  KEY ix_fn_pf (portfolio_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- every report you save or send, kept exactly as the client received it
CREATE TABLE IF NOT EXISTS folio_report (
  report_id    INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  client_id    INT UNSIGNED NOT NULL,
  as_of        DATE         NOT NULL,
  title        VARCHAR(200) NOT NULL,
  intro        TEXT         NULL,
  portfolio_ids VARCHAR(255) NOT NULL COMMENT 'comma separated',
  options      VARCHAR(255) NULL COMMENT 'JSON: review, lots, notes_since',
  html         MEDIUMTEXT   NOT NULL,
  status       VARCHAR(8)   NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT | SENT | FAILED',
  sent_to      VARCHAR(400) NULL,
  sent_at      DATETIME     NULL,
  error        VARCHAR(500) NULL,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  KEY ix_fr_client (client_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
