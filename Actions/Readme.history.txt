ALTER TABLE tblcm
    ADD COLUMN IF NOT EXISTS isin VARCHAR(16) NULL AFTER ss,
    ADD INDEX IF NOT EXISTS idx_tblcm_isin_dt (isin, dt),
    ADD INDEX IF NOT EXISTS idx_tblcm_sym_ss_dt (sym, ss, dt);