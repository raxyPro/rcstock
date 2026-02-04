#this is to get live data from ic_breesze
import ast
import os
import mysql.connector
from datetime import datetime, timezone
import srv_trade as st
import pandas as pd

agent_mode="Live" #Live or EOD , Live means during market hours where each to fetch data and eod data to fetch for the day and kept in offline files
st.setBreezeKey('54600913')  # 04-Feb-25
exit(1)
sym = "NIFTY"
expdt = ["2026-02-03","2026-02-10","2026-02-17","2026-02-24"]
syms = sym if isinstance(sym, list) else [sym]
expdts = expdt if isinstance(expdt, list) else [expdt]

data_list = []
for s in syms:
    for e in expdts:
        fn = f"oc_{s}_{e}.txt"
        if agent_mode == "EOD" and os.path.exists(fn):
            with open(fn, 'r', encoding='utf-8') as f:
                data = f.read().strip()
        else:
            ch = st.get_option_chain(s, e)
            data = str(ch)
            with open(fn, 'w', encoding='utf-8') as f:
                f.write(data)
        data_list.append(data)

# Parse payloads and build combined DataFrame
df_parts = []
last_obj = None
for data in data_list:
    obj = ast.literal_eval(data)
    last_obj = obj
    rows = obj.get('rows', [])
    if rows:
        df_parts.append(pd.json_normalize(rows, sep='_'))
df = pd.concat(df_parts, ignore_index=True) if df_parts else pd.DataFrame()


# Optional: keep meta for reference
meta = last_obj.get('meta', {}) if last_obj else {}

#print(df.head())
print("df columns:", ", ".join(df.columns.astype(str).tolist()))
print("df row 0:", df.iloc[0].to_dict())

# Build a new, slim option chain DataFrame
df2 = pd.DataFrame({
    'sym': df.get('call_stock'),
    'expdt': df.get('call_expiry'),
    'stk': df.get('strike'),
    'cltp': df.get('call_ltp'),
    'cltt': df.get('call_ltt'),
    'pltp': df.get('call_ltp'),
    'pltt': df.get('call_ltt'),
})




lst_upd = datetime.now(timezone.utc).isoformat()
df2_db = df2.copy()
df2_db["expdt"] = pd.to_datetime(df2_db["expdt"], format="%d-%b-%Y", errors="coerce").dt.date
df2_db["cltt"] = pd.to_datetime(df2_db["cltt"], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
df2_db["pltt"] = pd.to_datetime(df2_db["pltt"], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
df2_db["lst_upd"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
lot = 75
today = datetime.now().date()
df2_db["dtoe"] = df2_db["expdt"].apply(lambda d: (d - today).days if d else None)
df2_db["ppl_c"] = df2_db["cltp"] * lot
df2_db["ppl_p"] = df2_db["pltp"] * lot
df2_db = df2_db.astype(object).where(pd.notna(df2_db), None)

# Save df2 to MySQL (assumes table exists)
conn = mysql.connector.connect(
    host=os.getenv("DB_HOST", "127.0.0.1"),
    user=os.getenv("DB_USER", "rax"),
    password=os.getenv("DB_PASS", "512"),
    database=os.getenv("DB_NAME", "stockdata"),
    port=int(os.getenv("DB_PORT", "3306")),
)
cur = conn.cursor()
cur.execute("DELETE FROM oc_live")

insert_sql = """
    INSERT INTO oc_live
    (sym, expdt, stk, cltp, cltt, pltp, pltt, dtoe, ppl_c, ppl_p, lst_upd)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""
cur.executemany(
    insert_sql,
    df2_db[["sym", "expdt", "stk", "cltp", "cltt", "pltp", "pltt", "dtoe", "ppl_c", "ppl_p", "lst_upd"]]
    .itertuples(index=False, name=None),
)
conn.commit()
cur.close()
conn.close()

print(f"Saved {len(df2_db)} rows to MySQL at {lst_upd}")
