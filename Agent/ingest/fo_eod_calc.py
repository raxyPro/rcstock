# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import srv_mysql as aq


def main():
    global conn, df, pd, sql
    conn=aq.getConn()
    sql="""
INSERT IGNORE INTO tbl_fo_dates (sym, expdt, dt)
SELECT DISTINCT
  sym,
  expdt,
  dt
FROM tblfo
WHERE sym IS NOT NULL
  AND expdt IS NOT NULL
  AND dt IS NOT NULL;
"""
    conn._execute_query(sql)
    conn.commit()
    print("Inserted data into tbl_fo_dates")
    import pandas as pd
    df=pd.read_sql("SELECT * FROM tbl_fo_dates", conn)
    print(df.head())


if __name__ == "__main__":
    main()
