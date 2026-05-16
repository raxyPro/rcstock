import srv_trade as st
import pandas as pd
import srv_ic_breeze as ic
import json 
isec=ic.getBreezeKey("icRax")


trade_file="trade_iron_condor_may26.json"
trade_def={}
with open(trade_file, "r") as f:
    trade_def = json.load(f)
    
if trade_def=={}:
    print(f"Failed to load trade definition from {trade_file}. Exiting.")
    exit(1)

#print(trade_def)
pos_exists=None
df_pos=None
#dd=ic.getPFPos()
ddp={'Success': [{'segment': 'fno', 'product_type': 'Futures', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'expiry_date': '28-Jul-2026', 'strike_price': '0', 'right': 'Others', 'action': 'Buy', 'quantity': '325', 'average_price': '23666.28', 'settlement_id': None, 'margin_amount': None, 'ltp': '23865', 'price': '0.05', 'stock_index_indicator': 'Index', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'NIFTY', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'expiry_date': '28-Jul-2026', 'strike_price': '23400', 'right': 'Put', 'action': 'Buy', 'quantity': '325', 'average_price': '610.23', 'settlement_id': None, 'margin_amount': None, 'ltp': '535.95', 'price': '0.05', 'stock_index_indicator': 'Index', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'NIFTY', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'expiry_date': '29-Sep-2026', 'strike_price': '28500', 'right': 'Call', 'action': 'Sell', 'quantity': '2405', 'average_price': '30.38', 'settlement_id': None, 'margin_amount': None, 'ltp': '30.15', 'price': '0.05', 'stock_index_indicator': 'Index', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'NIFTY', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'expiry_date': '28-Jul-2026', 'strike_price': '24500', 'right': 'Call', 'action': 'Sell', 'quantity': '325', 'average_price': '371.01', 'settlement_id': None, 'margin_amount': None, 'ltp': '412.7', 'price': '0.05', 'stock_index_indicator': 'Index', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'NIFTY', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'expiry_date': '30-Jun-2026', 'strike_price': '21000', 'right': 'Put', 'action': 'Sell', 'quantity': '1885', 'average_price': '47.76', 'settlement_id': None, 'margin_amount': None, 'ltp': '48', 'price': '0.05', 'stock_index_indicator': 'Index', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'NIFTY', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'DIXTEC', 'expiry_date': '26-May-2026', 'strike_price': '11200', 'right': 'Call', 'action': 'Buy', 'quantity': '200', 'average_price': '644.94', 'settlement_id': None, 'margin_amount': None, 'ltp': '243', 'price': '0.02', 'stock_index_indicator': 'Stock', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'DIXTEC', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'DIXTEC', 'expiry_date': '26-May-2026', 'strike_price': '11600', 'right': 'Call', 'action': 'Sell', 'quantity': '200', 'average_price': '460.28', 'settlement_id': None, 'margin_amount': None, 'ltp': '129', 'price': '0.02', 'stock_index_indicator': 'Stock', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'DIXTEC', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'HDFBAN', 'expiry_date': '28-Jul-2026', 'strike_price': '800', 'right': 'Call', 'action': 'Buy', 'quantity': '5850', 'average_price': '28', 'settlement_id': None, 'margin_amount': None, 'ltp': '21.8', 'price': '0.01', 'stock_index_indicator': 'Stock', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'HDFBAN', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'ORAFIN', 'expiry_date': '26-May-2026', 'strike_price': '9530', 'right': 'Call', 'action': 'Sell', 'quantity': '300', 'average_price': '204.78', 'settlement_id': None, 'margin_amount': None, 'ltp': '55', 'price': '0.02', 'stock_index_indicator': 'Stock', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'ORAFIN', 'order_segment_code': None}, {'segment': 'fno', 'product_type': 'Options', 'exchange_code': 'NFO', 'stock_code': 'ORAFIN', 'expiry_date': '26-May-2026', 'strike_price': '9130', 'right': 'Call', 'action': 'Buy', 'quantity': '300', 'average_price': '345.09', 'settlement_id': None, 'margin_amount': None, 'ltp': '147.6', 'price': '0.02', 'stock_index_indicator': 'Stock', 'cover_quantity': '0', 'stoploss_trigger': '0', 'stoploss': None, 'take_profit': None, 'available_margin': None, 'squareoff_mode': None, 'mtf_sell_quantity': None, 'mtf_net_amount_payable': None, 'mtf_expiry_date': None, 'order_id': '', 'cover_order_flow': None, 'cover_order_executed_quantity': None, 'pledge_status': None, 'pnl': None, 'underlying': 'ORAFIN', 'order_segment_code': None}], 'Status': 200, 'Error': None}
if ddp['Success'] == None:
    pos_exists=False
else:
    pos_exists=True
    df_pos=ic.getPFPos_df(ddp)
    print(df_pos)



order_exits=Nonedf_order=None
fdt = "2026-05-15"
tdt = "2026-05-16"
ddo=ic.getOrderBook("NFO", fdt, tdt)
print(ddo)
exit(1)
if ddo['Success'] != None:
   df=ic.getOrderBook_df(ddo)
   print(df.columns)

print(df_pos)
legs = trade_def["legs"]
for i in range(1, legs+1):
    trade_str = trade_def[f"trade {i}"]
    act=trade_str.split()[0]
    cont=trade_str.split()[1]
    price=trade_str.split()[2]
    if price=="market":
        price=None
    else:
        price=float(price)
    print(cont)
    result = df_pos.query(f"cont==@cont")
    if result.empty:
        import datetime
        print(f"Placing order for {cont} at price {price} with action {act}")
        if ddo['Success'] == None:
            print(f"Failed to fetch order book for {cont}. Skipping order placement.")
            continue
        else:
            pass
            
    else:
        print(f"Position already exists for {cont}. Skipping order placement.")