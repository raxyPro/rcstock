#pip install investpy

import investpy
import pandas as pd
import numpy as np
import sys

def main(stock1_name, stock2_name):
    stock1 = investpy.get_stock_historical_data(stock=stock1_name,country='india', from_date='01/01/2020',to_date='24/03/2021')
    stock2 = investpy.get_stock_historical_data(stock=stock2_name,country='india', from_date='01/01/2020',to_date='24/03/2021')
    new_df = pd.merge(stock1, stock2, on='Date')
    new_df = new_df.drop(['Open_x', 'High_x', 'Low_x', 'Volume_x', 'Currency_x', 'Low_y','Volume_y', 'Currency_y', 'Open_y', 'High_y'], axis = 1)
    new_df['ratio'] = np.log10(new_df['Close_x']/new_df['Close_y'])
    new_df['average'] = new_df['ratio'].%Yrolling(window=14).mean()
    new_df['standard_deviation'] = new_df['ratio'].rolling(window=14).std()
    new_df['z_score'] = round(((new_df['ratio']-new_df['average'])/new_df['standard_deviation']), 2)
    print(new_df.to_string())
    print('--------------------------------------------------------------------')
    trade_initiated = False
    trades = 0
    trade_initiated_at_zscore = None
    capital = 1000000
    profitable_trades, loss_trades, total_pnl = 0, 0, 0
    for index, row in new_df.iterrows():
        if (row['z_score'] >= 2 or row['z_score'] <= -2) and not trade_initiated:
            print('Trade signal generated on %s' % index.to_pydatetime().date().strftime('%d-%m-%Y'))
            trades += 1
            trade_initiated = True
            trade_initiated_at_zscore = row['z_score']
            if row['z_score'] >= 2:
                stock1_qty = int(capital/row['Close_x'])
                stock1_qty = 0 - stock1_qty
                stock2_qty = int(capital/row['Close_y'])
            else:
                stock1_qty = int(capital/row['Close_x'])
                stock2_qty = int(capital/row['Close_y'])
                stock2_qty = 0 - stock2_qty
            stock1_price = row['Close_x']
            stock2_price = row['Close_y']
        elif trade_initiated:
            if (trade_initiated_at_zscore > 0 and row['z_score'] <= 0.2) or (trade_initiated_at_zscore < 0 and row['z_score'] >= -0.2):
                print('Exit trade on %s' % index.to_pydatetime().date().strftime('%d-%m-%Y'))
                stock1_book_price = row['Close_x']
                stock2_book_price = row['Close_y']
                pl_1 = (stock1_book_price - stock1_price) * stock1_qty
                pl_2 = (stock2_book_price - stock2_price) * stock2_qty
                final_pl = pl_1 + pl_2
                if final_pl >= 0:
                    profitable_trades += 1
                else:
                    loss_trades += 1
                total_pnl += final_pl
                print('%s, QTY: %s, ENTRY: %s, EXIT: %s, PNL: %s' % (stock1_name, stock1_qty, stock1_price, stock1_book_price, pl_1))
                print('%s, QTY: %s, ENTRY: %s, EXIT: %s, PNL: %s' % (stock2_name, stock2_qty, stock2_price, stock2_book_price, pl_2))
                print('Trade PNL: %s' % final_pl)
                print('--------------------------------------------------------------------')
                trade_initiated = False
                trade_initiated_at_zscore = None
    print('Total number of trades: %s' % trades)
    print('Profitable Trades: %s' % profitable_trades)
    print('Loss Trades: %s' % loss_trades)
    print('Total P/L: %s' % total_pnl)

if __name__ == "__main__":
   main(sys.argv[1], sys.argv[2])

