# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#back test script for 50 SMA with stop loss and stop profit
import sqlite3
import srv_config as ac
import pandas as pd

def entry_condition(row, pos):
    # Entry: bullish cross (price > SMA and not already in position)
    return (row['cls'] > row['sma50']) and not pos

def exit_condition(row, buy_price, pos, stop_loss, stop_profit):
    # Exit: stop loss, stop profit, or bearish cross
    if not pos:
        return None
    if row['cls'] <= buy_price * (1 - stop_loss / 100):
        return 'stop_loss'
    if row['cls'] >= buy_price * (1 + stop_profit / 100):
        return 'stop_profit'
    if row['cls'] < row['sma50']:
        return 'sma_cross'
    return None

def run_strategy(df2, stop_loss=10, stop_profit=100, inv_amount=100000):
    pos = False
    buy_price = 0
    buy_qty = 0
    buy_date = None
    profit_total = 0
    trade_log = []

    for i, row in df2.iterrows():
        if pos:
            reason = exit_condition(row, buy_price, pos, stop_loss, stop_profit)
            if reason:
                sell_date = row['dt']
                sell_price = row['cls']
                profit = (sell_price - buy_price) * buy_qty
                trade_log.append({
                    'buy_date': buy_date,
                    'buy_price': buy_price,
                    'buy_qty': buy_qty,
                    'inv_amount': inv_amount,
                    'sell_date': sell_date,
                    'sell_price': sell_price,
                    'profit': profit,
                    'reason': reason
                })
                profit_total += profit
                pos = False
                continue

        if entry_condition(row, pos):
            buy_date = row['dt']
            buy_price = row['cls']
            buy_qty = inv_amount // buy_price
            pos = True

    # If still holding position at the end, close it at last price
    if pos:
        sell_date = df2.iloc[-1]['dt']
        sell_price = df2.iloc[-1]['cls']
        profit = (sell_price - buy_price) * buy_qty
        trade_log.append({
            'buy_date': buy_date,
            'buy_price': buy_price,
            'buy_qty': buy_qty,
            'inv_amount': inv_amount,
            'sell_date': sell_date,
            'sell_price': sell_price,
            'profit': profit,
            'reason': 'end_of_data'
        })
        profit_total += profit

    trades_df = pd.DataFrame(trade_log)
    total_trades = len(trades_df)
    total_winning = (trades_df['profit'] > 0).sum()
    total_losing = (trades_df['profit'] < 0).sum()

    return total_trades, total_winning, total_losing, profit_total, trades_df

# --- Example usage ---
if __name__ == "__main__":
    # loading DB
    dhan_db = ac.temp_dir + "dhan.db"
    conn = sqlite3.connect(dhan_db)
    #running Analysis
    sym = 'DIXON'
    qry=f"select * from tbldhan where sym='{sym}' order by dt_num"
    df2 = pd.read_sql_query(qry, conn)
    df2=df2.tail(200)
    df2['sma50'] = df2['cls'].rolling(window=50).mean()
    cols = ['dt', 'sym', 'opn', 'hgh', 'low', 'cls', 'tvol', 'sma50']
    #print(df2[cols].tail(100))
    stop_loss = 10
    stop_profit = 100

    total_trades, total_winning, total_losing, profit_total, trades_df = run_strategy(
        df2, stop_loss=stop_loss, stop_profit=stop_profit, inv_amount=100000
    )
    print(f"Results for {sym} with Stop Loss: {stop_loss}%, Stop Profit: {stop_profit}%")
    pd.set_option('display.max_rows', None)
    print(trades_df)
    print(f"Total Trades: {total_trades}, Winning Trades: {total_winning}, Losing Trades: {total_losing}, Total Profit: {profit_total}")
    MULTIPLE=False
    if MULTIPLE:
        # Run strategy for SL from 5 to 20 and Profit from 10 to 50
        results = []
        for stop_loss in range(5, 21, 5):
            
            for stop_profit in range(10, 51, 10):
                print("Processing for Stop Loss:", stop_loss," Stop Profit:", stop_profit)
                total_trades, total_winning, total_losing, profit_total, trades_df = run_strategy(
                    df2, stop_loss=stop_loss, stop_profit=stop_profit, inv_amount=100000
                )
                winning_amount = trades_df[trades_df['profit'] > 0]['profit'].sum()
                losing_amount = trades_df[trades_df['profit'] < 0]['profit'].sum()
                results.append({
                    'Stop Loss (%)': stop_loss,
                    'Stop Profit (%)': stop_profit,
                    'Total Trades': total_trades,
                    'Winning Trades': total_winning,
                    'Losing Trades': total_losing,
                    'Winning Amount': winning_amount,
                    'Losing Amount': losing_amount,
                    'Total Profit': profit_total
                })

        results_df = pd.DataFrame(results)
        print(results_df.sort_values(by='Total Profit', ascending=False).to_string(index=False))
