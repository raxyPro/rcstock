-- stockdata.tbl_trades_fo
CREATE TABLE `tbl_trades_fo` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `tdate` date NOT NULL COMMENT 'Trade date',
  `cont` varchar(60) COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'Full contract string from broker (e.g. OPT-NIFTY-29-Dec-2026-22000-P-E-I)',
  `exg` varchar(10) COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'Exchange: NSE / BSE',
  `broker` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'IC' COMMENT 'Broker name (e.g. IC, Zerodha, Upstox)',
  `act` enum('Buy','Sell') COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'Buy or Sell',
  `qty` smallint unsigned NOT NULL COMMENT 'Quantity in lots/units',
  `entp` decimal(10,2) NOT NULL COMMENT 'Entry price per unit',
  `ltp` decimal(10,2) DEFAULT NULL COMMENT 'Last traded price (updated mark-to-market)',
  `value` decimal(14,2) NOT NULL COMMENT 'Trade value = qty * entp (broker-reported)',
  `oref` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'Broker order reference number',
  `tcode` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'Strategy code (e.g. nifty-13Mar26-01)',
  `remark` varchar(200) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT 'Optional remarks',
  `status` enum('OPEN','CLOSED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'OPEN' COMMENT 'Position status',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_oref` (`oref`),
  KEY `idx_tcode` (`tcode`),
  KEY `idx_tdate` (`tdate`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB AUTO_INCREMENT=401 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='IC Broker open positions — sourced from icOpen sheet'

the above table hold the fo trades data from icicidirect now suggest ennhacemnt to accomodate the following 
data from dhan 

