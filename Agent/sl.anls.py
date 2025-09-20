"""
Streamlit app to aggregate OHLCV data from a SQLite DB (tbldhan) by arbitrary month periods.
- Enter SYMBOL and PERIOD (e.g. 1M, 3M, 6M)
- App queries the DB, aggregates with get_agg, shows results and allows CSV download

Run: streamlit run streamlit_dhan_agg.py
"""

import sqlite3
import streamlit as st
import pandas as pd
import io
import agent_config as ac
import agent_anlys as aal


st.set_page_config(page_title="Dhan OHLC Aggregator", layout="wide")
st.title("Dhan OHLC Aggregator — period-based OHLCV")

# --- Config / DB path ---
dhan_db = ac.temp_dir + "dhan.db"

@st.cache_data(show_spinner=False)
def load_symbol_data(symbol: str):
    conn = sqlite3.connect(dhan_db)
    try:
        query = "SELECT * FROM tbldhan WHERE sym = ? ORDER BY dt_num"
        df = pd.read_sql_query(query, conn, params=(symbol,))
        return df
    finally:
        conn.close()




# --- UI controls ---
with st.sidebar:
    st.header("Query")
    symbol = st.text_input("Symbol (e.g. DIXON)", value="DIXON")
    per = st.selectbox("Period", options=['1M','3M','6M','12M'], index=2)
    show_raw = st.checkbox("Show raw time-series data", value=False)
    max_rows = st.slider("Max rows to show for raw data", min_value=50, max_value=5000, value=500)

st.write(f"**Symbol:** {symbol} — **Period:** {per}")

# Load data
raw_df = load_symbol_data(symbol)
if raw_df.empty:
    st.warning(f"No data found for symbol '{symbol}'. Check spelling or DB contents.")
else:
    if show_raw:
        st.subheader("Raw time-series (head)")
        st.dataframe(raw_df.head(max_rows))

    # Aggregate
    try:
        agg = aal.get_agg(raw_df, per)
    except Exception as e:
        st.error(f"Aggregation error: {e}")
        raise

    if agg.empty:
        st.info("No aggregated periods produced (data may be too short for the selected period).")
    else:
        st.subheader("Aggregated periods")
        result = agg[['sym', 'year', 'month_num','pcls', 'opn', 'cls', 'gn','gn_p']]
        st.dataframe(result)

        # Simple charts
        st.subheader("Price chart (aggregated closes)")
        st.line_chart(agg.set_index('dt_first')['cls'])

        st.subheader("Gain % by period")
        st.bar_chart(agg.set_index('dt_first')['gn_p'])

        # Download CSV
        csv_buf = io.StringIO()
        agg.to_csv(csv_buf, index=False)
        csv_bytes = csv_buf.getvalue().encode('utf-8')
        st.download_button("Download aggregated CSV", data=csv_bytes, file_name=f"{symbol}_{per}_agg.csv", mime='text/csv')


st.markdown("---")
st.caption("App powered by local SQLite DB (tbldhan). Ensure agent_config.ac.temp_dir points to the correct directory containing dhan.db.")
