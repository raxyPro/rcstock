# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import srv_db_sql as sdb
import srv_config as ac
import pandas as pd
import yfinance as yf


def main():
    global c, chosen, col, col_map, cols, cols_order, conn, data, desired, lc, metrics, new_cols, part, ticker
    conn = sdb.getConn('yahoo_cash.db')
    #tables=sdb.getTables(conn)
    #print(tables)
    cols=sdb.getColumns(conn,'tblyahoo')
    print(cols)


    ticker = 'RELIANCE.NS'
    data = yf.download(ticker, period='max', progress=False)

    # Robustly flatten MultiIndex columns: prefer the metric name (Open/Close/Volume/Adj Close/etc.)
    if isinstance(data.columns, pd.MultiIndex):
        metrics = {'open','high','low','close','adj close','adj_close','adjusted close','volume','date','dt'}
        new_cols = []
        for col in data.columns:
            # col can be a tuple like ('AAPL','Open') or ('Open','AAPL')
            chosen = None
            for part in col:
                if str(part).strip().lower() in metrics:
                    chosen = part
                    break
            if chosen is None:
                # fallback: take the first non-empty part (or join parts)
                chosen = next((p for p in col if p not in (None, '')), '_'.join(map(str, col)))
            new_cols.append(str(chosen))
        data.columns = new_cols

    data.reset_index(inplace=True)

    # Normalize column names and map to desired names
    col_map = {}
    for c in data.columns:
        lc = str(c).lower()
        if lc in ('date', 'dt'):
            col_map[c] = 'dt'
        elif lc == 'open':
            col_map[c] = 'opn'
        elif lc == 'high':
            col_map[c] = 'hgh'
        elif lc == 'low':
            col_map[c] = 'low'
        elif lc == 'close':
            col_map[c] = 'cls'
        elif lc in ('adj close', 'adj_close', 'adjusted close'):
            col_map[c] = 'pcls'
        elif lc == 'volume':
            col_map[c] = 'vol'

    data.rename(columns=col_map, inplace=True)


    # Ensure Ticker column and a sensible column order
    data['Ticker'] = ticker
    desired = ['dt', 'opn', 'hgh', 'low', 'cls', 'pcls', 'vol', 'Ticker']
    cols_order = [c for c in desired if c in data.columns] + [c for c in data.columns if c not in desired]
    data = data[cols_order]

    print(data.head(10))
    print(data.tail(10))


if __name__ == "__main__":
    main()
