# gets and saves icici direct data into database
import pandas as pd
import srv_mysql as aq

import srv_ic_breeze as ic

# 54837194
setickey = False
if setickey:
    ic.genSaveBreezeKey("icRax", "54837194")


def _to_none(value):
    return None if pd.isna(value) else value


def updatepf2Table():
    table_name = "stockdata.tblpfmaster"
    file_name = r"C:\Users\Hp\ramsc-od\OneDrive\Data\master\pf_equity_master.csv"

    conn = aq.getConn()
    cur = conn.cursor()

    df = pd.read_csv(file_name)
    df.columns = df.columns.str.strip()

    cols_to_fix = ["avg", "qty", "inv"]
    df[cols_to_fix] = df[cols_to_fix].replace({",": ""}, regex=True).astype(float)

    print(df.columns)

    dbcols = "(ac,brk,ncode,bcode,exg,icode,qty,avgp,inva,remark)"
    sql = f"insert into {table_name} {dbcols} values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"

    for i, row in df.iterrows():
        values = (
            _to_none(row["ac"]),
            _to_none(row["brk"]),
            _to_none(row["nsecode"]),
            _to_none(row["bsecode"]),
            _to_none(row["exg"]),
            _to_none(row["ic"]),
            _to_none(row["qty"]),
            _to_none(row["avg"]),
            _to_none(row["inv"]),
            _to_none(row["pf_remark"]),
        )
        try:
            cur.execute(sql, values)
            print(f"Inserted row {i} successfully.")
        except Exception as e:
            print(f"Error executing SQL at row {i}: {e}")

    conn.commit()

    cur.execute(f"select * from {table_name}")
    result_df = pd.DataFrame(cur.fetchall(), columns=[desc[0] for desc in cur.description])
    print(result_df.head())

    cur.close()
    conn.close()


if __name__ == "__main__":
    updatepf2Table()
