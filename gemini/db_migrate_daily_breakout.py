"""
db_migrate_daily_breakout.py
Creates the 6 MySQL tables for the daily_breakout system in `rcstock`
and seeds the initial strategy config, 15 active positions, and 7 ledger entries.

Usage:
    python db_migrate_daily_breakout.py
"""

import os
import mysql.connector

# --- REPLACE lines 11-39 in db_migrate_daily_breakout.py ---
from dotenv import find_dotenv, load_dotenv

LOCAL_ENV = find_dotenv(usecwd=True) or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(LOCAL_ENV, override=True)

BASE_DIR = os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock").strip()
MARKET_ENV = os.getenv("MARKET_ENV", os.path.join(BASE_DIR, "market", ".env")).strip()


def load_env(filepath: str) -> dict:
    cfg = {}
    if not os.path.exists(filepath):
        return cfg
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


def get_rcstock_conn():
    env = load_env(MARKET_ENV)
    return mysql.connector.connect(
        host=os.getenv("DB_HOST") or env.get("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT") or env.get("DB_PORT", 3306)),
        user=os.getenv("DB_USER") or env.get("DB_USER"),
        password=os.getenv("DB_PASS") or env.get("DB_PASS"),
        database=os.getenv("DB_NAME") or env.get("DB_NAME", "rcstock"),
        use_pure=True,
    )

DDL_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS db_strategy_config (
        strategy_id           INT AUTO_INCREMENT PRIMARY KEY,
        strategy_name         VARCHAR(64) NOT NULL UNIQUE,
        total_capital_inr     DECIMAL(14,2) NOT NULL DEFAULT 1000000.00,
        max_concurrent_slots  INT NOT NULL DEFAULT 15,
        capital_per_slot_inr  DECIMAL(12,2) NOT NULL DEFAULT 125000.00,
        max_risk_per_trade_inr DECIMAL(12,2) NOT NULL DEFAULT 10000.00,
        sector_cap_max        INT NOT NULL DEFAULT 3,
        trailing_sl_pct       DECIMAL(6,4) NOT NULL DEFAULT 0.0350,
        intraday_sl_buffer_pct DECIMAL(6,4) NOT NULL DEFAULT 0.0150,
        poll_interval_sec     INT NOT NULL DEFAULT 30,
        market_open           TIME NOT NULL DEFAULT '09:16:00',
        market_close          TIME NOT NULL DEFAULT '15:25:00',
        eod_sl_check_time     TIME NOT NULL DEFAULT '15:15:00',
        dry_run               TINYINT(1) NOT NULL DEFAULT 1,
        updated_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS db_scan_candidates (
        candidate_id          BIGINT AUTO_INCREMENT PRIMARY KEY,
        strategy_id           INT NOT NULL,
        scan_date             DATE NOT NULL,
        security_id           INT NULL,
        symbol                VARCHAR(32) NOT NULL,
        sector                VARCHAR(48) NOT NULL,
        exchange              VARCHAR(10) NOT NULL DEFAULT 'NSE',
        scan_rank             INT NOT NULL,
        tier                  ENUM('A+ Breakout', '3-TF Leader') NOT NULL,
        status                ENUM('PENDING_ENTRY', 'STANDBY', 'TRIGGERED', 'INVALIDATED', 'EXPIRED') NOT NULL DEFAULT 'PENDING_ENTRY',
        entry_min             DECIMAL(12,2) NOT NULL,
        entry_max             DECIMAL(12,2) NOT NULL,
        initial_sl            DECIMAL(12,2) NOT NULL,
        target_1              DECIMAL(12,2) NOT NULL,
        target_1_exit_pct     DECIMAL(5,4) NOT NULL DEFAULT 0.5000,
        target_2              DECIMAL(12,2) NOT NULL,
        allocated_capital     DECIMAL(12,2) NOT NULL,
        recommended_qty       INT NOT NULL,
        score                 DECIMAL(6,2) NOT NULL DEFAULT 0.00,
        vol_ratio             DECIMAL(6,2) NULL,
        rsi14                 DECIMAL(5,2) NULL,
        sma50_d               DECIMAL(12,2) NULL,
        notes                 VARCHAR(255) NULL,
        created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_scan_sym (strategy_id, scan_date, symbol),
        INDEX idx_active_queue (strategy_id, status, scan_rank),
        CONSTRAINT fk_cand_strat FOREIGN KEY (strategy_id) REFERENCES db_strategy_config(strategy_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS db_positions (
        position_id           BIGINT AUTO_INCREMENT PRIMARY KEY,
        strategy_id           INT NOT NULL,
        candidate_id          BIGINT NULL,
        security_id           INT NULL,
        symbol                VARCHAR(32) NOT NULL,
        sector                VARCHAR(48) NOT NULL,
        exchange              VARCHAR(10) NOT NULL DEFAULT 'NSE',
        tier                  VARCHAR(24) NOT NULL DEFAULT '3-TF Leader',
        status                ENUM('OPEN', 'PARTIAL_EXIT', 'STOPPED_OUT', 'TARGET_ACHIEVED', 'CLOSED') NOT NULL DEFAULT 'OPEN',
        entry_date            DATE NOT NULL,
        initial_qty           INT NOT NULL,
        filled_qty            INT NOT NULL,
        avg_buy_price         DECIMAL(12,2) NOT NULL,
        initial_sl            DECIMAL(12,2) NOT NULL,
        current_sl            DECIMAL(12,2) NOT NULL,
        target_1              DECIMAL(12,2) NOT NULL,
        target_1_exit_pct     DECIMAL(5,4) NOT NULL DEFAULT 0.5000,
        target_2              DECIMAL(12,2) NOT NULL,
        move_sl_be_after_t1   TINYINT(1) NOT NULL DEFAULT 1,
        trailing_sl_pct       DECIMAL(6,4) NOT NULL DEFAULT 0.0350,
        t1_booked             TINYINT(1) NOT NULL DEFAULT 0,
        highest_ltp           DECIMAL(12,2) NOT NULL,
        realized_pnl          DECIMAL(14,2) NOT NULL DEFAULT 0.00,
        closed_date           DATE NULL,
        created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_open_positions (strategy_id, status),
        INDEX idx_sector_cap (strategy_id, sector, status),
        CONSTRAINT fk_pos_strat FOREIGN KEY (strategy_id) REFERENCES db_strategy_config(strategy_id),
        CONSTRAINT fk_pos_cand FOREIGN KEY (candidate_id) REFERENCES db_scan_candidates(candidate_id) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS db_trade_ledger (
        ledger_id             BIGINT AUTO_INCREMENT PRIMARY KEY,
        strategy_id           INT NOT NULL,
        position_id           BIGINT NOT NULL,
        exec_time             DATETIME NOT NULL,
        symbol                VARCHAR(32) NOT NULL,
        sector                VARCHAR(48) NOT NULL,
        side                  ENUM('BUY', 'SELL') NOT NULL,
        action_reason         VARCHAR(64) NOT NULL,
        qty                   INT NOT NULL,
        price                 DECIMAL(12,2) NOT NULL,
        buy_price_ref         DECIMAL(12,2) NOT NULL,
        gross_value           DECIMAL(14,2) NOT NULL,
        realized_pnl          DECIMAL(14,2) NOT NULL DEFAULT 0.00,
        order_ref             VARCHAR(64) NULL,
        is_dry_run            TINYINT(1) NOT NULL DEFAULT 1,
        created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_ledger_time (strategy_id, exec_time),
        INDEX idx_ledger_sym (symbol),
        CONSTRAINT fk_led_strat FOREIGN KEY (strategy_id) REFERENCES db_strategy_config(strategy_id),
        CONSTRAINT fk_led_pos FOREIGN KEY (position_id) REFERENCES db_positions(position_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS db_sl_trail_log (
        trail_id              BIGINT AUTO_INCREMENT PRIMARY KEY,
        position_id           BIGINT NOT NULL,
        changed_at            DATETIME NOT NULL,
        trigger_ltp           DECIMAL(12,2) NOT NULL,
        old_sl                DECIMAL(12,2) NOT NULL,
        new_sl                DECIMAL(12,2) NOT NULL,
        reason                VARCHAR(48) NOT NULL,
        CONSTRAINT fk_trail_pos FOREIGN KEY (position_id) REFERENCES db_positions(position_id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS db_eod_portfolio_log (
        eod_id                BIGINT AUTO_INCREMENT PRIMARY KEY,
        strategy_id           INT NOT NULL,
        trade_date            DATE NOT NULL,
        available_cash        DECIMAL(14,2) NOT NULL,
        deployed_capital      DECIMAL(14,2) NOT NULL,
        realized_pnl_cum      DECIMAL(14,2) NOT NULL,
        unrealized_pnl        DECIMAL(14,2) NOT NULL,
        total_equity          DECIMAL(14,2) NOT NULL,
        open_positions_cnt    INT NOT NULL,
        stale_positions_cnt   INT NOT NULL DEFAULT 0,
        created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_eod_date (strategy_id, trade_date),
        CONSTRAINT fk_eod_strat FOREIGN KEY (strategy_id) REFERENCES db_strategy_config(strategy_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
]

ACTIVE_POSITIONS_SEED = [
    # (symbol, sector, tier, status, entry_date, init_qty, rem_qty, avg_buy, init_sl, curr_sl, t1, t2, t1_booked, highest_ltp, realized_pnl)
    ("APOLLOHOSP", "Healthcare", "A+ Breakout", "OPEN", "2026-12-01", 13, 13, 9112.50, 8780.0, 8780.0, 9520.0, 9800.0, 0, 9383.50, 0.00),
    ("EICHERMOT", "Auto", "3-TF Leader", "PARTIAL_EXIT", "2026-11-30", 15, 8, 8005.50, 7600.0, 8005.50, 8250.0, 8450.0, 1, 8325.00, 1585.01),
    ("TECHM", "IT", "3-TF Leader", "PARTIAL_EXIT", "2026-12-08", 135, 68, 918.69, 865.0, 918.69, 965.0, 1005.0, 1, 965.00, 3102.77),
    ("DRREDDY", "Pharma", "3-TF Leader", "PARTIAL_EXIT", "2026-11-30", 90, 45, 1382.00, 1335.0, 1382.00, 1425.0, 1460.0, 1, 1446.80, 2624.40),
    ("BEL", "Defence", "3-TF Leader", "OPEN", "2026-12-02", 277, 277, 414.90, 395.0, 395.0, 435.0, 455.0, 0, 419.20, 0.00),
    ("CIPLA", "Pharma", "A+ Breakout", "OPEN", "2026-12-09", 46, 46, 1487.05, 1410.0, 1410.0, 1555.0, 1610.0, 0, 1499.90, 0.00),
    ("MAXHEALTH", "Healthcare", "3-TF Leader", "OPEN", "2026-12-03", 100, 100, 1092.40, 1050.0, 1050.0, 1145.0, 1190.0, 0, 1092.40, 0.00),
    ("SBIN", "Banking", "3-TF Leader", "OPEN", "2026-12-10", 81, 81, 1135.80, 1085.0, 1085.0, 1195.0, 1235.0, 0, 1135.80, 0.00),
    ("BSE", "Financial Services", "A+ Breakout", "OPEN", "2026-12-02", 25, 25, 4036.40, 3790.0, 3790.0, 4250.0, 4450.0, 0, 4048.00, 0.00),
    ("AXISBANK", "Banking", "3-TF Leader", "PARTIAL_EXIT", "2026-12-04", 90, 45, 1453.57, 1380.0, 1386.90, 1510.0, 1560.0, 1, 1455.30, 3078.00),
    ("LT", "Infrastructure", "3-TF Leader", "OPEN", "2026-12-01", 29, 29, 4179.00, 3980.0, 3980.0, 4320.0, 4450.0, 0, 4179.00, 0.00),
    ("ABB", "Capital Goods", "3-TF Leader", "OPEN", "2026-12-03", 15, 15, 7489.00, 7080.0, 7080.0, 7850.0, 8200.0, 0, 7509.50, 0.00),
    ("ICICIBANK", "Banking", "A+ Breakout", "OPEN", "2026-12-10", 74, 74, 1673.50, 1585.0, 1585.0, 1735.0, 1800.0, 0, 1673.50, 0.00),
    ("ABCAPITAL", "Financial Services", "3-TF Leader", "OPEN", "2026-12-03", 250, 250, 414.55, 396.0, 396.0, 435.0, 455.0, 0, 415.00, 0.00),
    ("ADANIPORTS", "Infrastructure", "3-TF Leader", "OPEN", "2026-12-10", 65, 65, 1909.73, 1825.0, 1825.0, 1995.0, 2060.0, 0, 1909.73, 0.00),
]

HISTORICAL_CLOSED_POSITIONS = [
    ("HCLTECH", "IT", "A+ Breakout", "TARGET_ACHIEVED", "2026-11-30", 86, 0, 1442.32, 1375.0, 1442.32, 1515.0, 1575.0, 1, 1577.60, 10817.08, "2026-12-09"),
    ("RELIANCE", "Energy", "A+ Breakout", "STOPPED_OUT", "2026-11-30", 90, 0, 1382.44, 1325.0, 1325.00, 1440.0, 1485.0, 0, 1389.10, -6978.60, "2026-12-09"),
]

LEDGER_SEED = [
    ("2026-12-04 10:44:46", "AXISBANK", "Banking", "SELL", "SELL (Target 1 - 50%)", 45, 1455.30, 1386.90, 3078.00),
    ("2026-12-09 09:16:29", "HCLTECH", "IT", "SELL", "SELL (Target 1 - 50%)", 43, 1558.60, 1442.32, 5000.04),
    ("2026-12-09 09:16:30", "DRREDDY", "Pharma", "SELL", "SELL (Target 1 - 50%)", 45, 1441.20, 1382.88, 2624.40),
    ("2026-12-09 09:42:53", "HCLTECH", "IT", "SELL", "SELL (Target 2 Full)", 43, 1577.60, 1442.32, 5817.04),
    ("2026-12-09 12:17:46", "TECHM", "IT", "SELL", "SELL (Target 1 - 50%)", 67, 965.00, 918.69, 3102.77),
    ("2026-12-09 13:06:27", "RELIANCE", "Energy", "SELL", "SELL (Hard Intraday SL)", 90, 1304.90, 1382.44, -6978.60),
    ("2026-12-10 09:29:57", "EICHERMOT", "Auto", "SELL", "SELL (Target 1 - 50%)", 7, 8261.00, 8034.57, 1585.01),
]


def lookup_security_id(cur, symbol: str):
    cur.execute(
        "SELECT security_id FROM security WHERE symbol = %s AND active = 1 ORDER BY CASE WHEN sec_type = 'EQ' THEN 0 ELSE 1 END LIMIT 1",
        (symbol,),
    )
    row = cur.fetchone()
    return row[0] if row else None


def main():
    cn = get_rcstock_conn()
    cur = cn.cursor()
    try:
        for ddl in DDL_STATEMENTS:
            cur.execute(ddl)
        cn.commit()
        print("Created/verified 6 daily_breakout tables.")

        cur.execute(
            """
            INSERT INTO db_strategy_config
                (strategy_name, total_capital_inr, max_concurrent_slots, capital_per_slot_inr, max_risk_per_trade_inr, sector_cap_max)
            VALUES ('rcstock_mtf_positional_v1', 1000000.00, 15, 125000.00, 10000.00, 3)
            ON DUPLICATE KEY UPDATE strategy_id = LAST_INSERT_ID(strategy_id)
            """
        )
        strategy_id = cur.lastrowid
        cn.commit()

        cur.execute("SELECT COUNT(*) FROM db_positions WHERE strategy_id = %s", (strategy_id,))
        if cur.fetchone()[0] > 0:
            print("Positions already seeded; skipping duplicate data insert.")
            return

        pos_id_map = {}

        # 1. Seed 15 Active Positions
        for p in ACTIVE_POSITIONS_SEED:
            sym, sec, tier, status, edate, iqty, rqty, avg_p, isl, csl, t1, t2, t1b, hltp, rpnl = p
            sec_id = lookup_security_id(cur, sym)
            cur.execute(
                """
                INSERT INTO db_positions
                    (strategy_id, security_id, symbol, sector, tier, status, entry_date,
                     initial_qty, filled_qty, avg_buy_price, initial_sl, current_sl,
                     target_1, target_2, t1_booked, highest_ltp, realized_pnl)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (strategy_id, sec_id, sym, sec, tier, status, edate, iqty, rqty, avg_p, isl, csl, t1, t2, t1b, hltp, rpnl),
            )
            pos_id_map[sym] = cur.lastrowid

        # 2. Seed Historical Closed Positions
        for p in HISTORICAL_CLOSED_POSITIONS:
            sym, sec, tier, status, edate, iqty, rqty, avg_p, isl, csl, t1, t2, t1b, hltp, rpnl, cdate = p
            sec_id = lookup_security_id(cur, sym)
            cur.execute(
                """
                INSERT INTO db_positions
                    (strategy_id, security_id, symbol, sector, tier, status, entry_date,
                     initial_qty, filled_qty, avg_buy_price, initial_sl, current_sl,
                     target_1, target_2, t1_booked, highest_ltp, realized_pnl, closed_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (strategy_id, sec_id, sym, sec, tier, status, edate, iqty, rqty, avg_p, isl, csl, t1, t2, t1b, hltp, rpnl, cdate),
            )
            pos_id_map[sym] = cur.lastrowid

        # 3. Seed Historical Ledger Rows
        for exec_time, sym, sec, side, reason, qty, price, buy_ref, pnl in LEDGER_SEED:
            pid = pos_id_map[sym]
            gross = round(qty * price, 2)
            cur.execute(
                """
                INSERT INTO db_trade_ledger
                    (strategy_id, position_id, exec_time, symbol, sector, side, action_reason,
                     qty, price, buy_price_ref, gross_value, realized_pnl, order_ref)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'MIGRATED_SEED')
                """,
                (strategy_id, pid, exec_time, sym, sec, side, reason, qty, price, buy_ref, gross, pnl),
            )

        cn.commit()
        print(f"Seeded {len(ACTIVE_POSITIONS_SEED)} active positions, {len(HISTORICAL_CLOSED_POSITIONS)} closed positions, and {len(LEDGER_SEED)} ledger records.")
    finally:
        cur.close()
        cn.close()


if __name__ == "__main__":
    main()