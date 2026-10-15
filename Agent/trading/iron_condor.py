# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
# This script checks for existing positions and orders for a defined Iron Condor trade, and places new orders if no existing positions or orders are found. It uses the srv_ic_breeze library to interact with the trading platform.
# the IP Address needs to be checked and updated in the website
# the market order is not allowed to limit is the way forward

from time import time
import pandas as pd
import srv_ic_breeze as ic
import json 


def main():
    global act, cont, current_trade, ddo, ddp, df_order, df_pos, f, fdt, i, isec, legs, oid, order_exists, order_exits, order_find, ost, pos_exists, pos_find, prd, price, qty, tdt, trade_def, trade_file
    isec=ic.isec


    trade_file = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "trade_iron_condor_may26.json")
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
        df_pos=ic.getPFPosDF(ddp)
        print(df_pos)
        print(df_pos.iloc[1])


    order_exits=None
    df_order=None
    fdt = "2026-05-15"
    tdt = "2026-05-16"
    #ddo=ic.getOrderBook("NFO", fdt, tdt)
    ddo={'Success': [{'order_id': '202605151400018734', 'exchange_order_id': '1300000134804371', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'product_type': 'Options', 'action': 'Buy', 'order_type': 'Market', 'stoploss': '0', 'quantity': '65', 'price': '33.15', 'validity': 'Day', 'disclosed_quantity': '0', 'expiry_date': '29-Sep-2026', 'right': 'Call', 'strike_price': 28500.0, 'average_price': '33.15', 'cancelled_quantity': '0', 'pending_quantity': '0', 'status': 'Executed', 'user_remark': '', 'order_datetime': '15-May-2026 12:29:48', 'parent_order_id': '', 'modification_number': None, 'exchange_acknowledgement_date': None, 'SLTP_price': None, 'exchange_acknowledge_number': None, 'initial_limit': None, 'intial_sltp': None, 'LTP': None, 'limit_offset': None, 'mbc_flag': None, 'cutoff_price': None, 'validity_date': None}, {'order_id': '202605151400011383', 'exchange_order_id': '1200000069582548', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'product_type': 'Options', 'action': 'Sell', 'order_type': 'Market', 'stoploss': '0', 'quantity': '845', 'price': '1.95', 'validity': 'IoC', 'disclosed_quantity': '0', 'expiry_date': '26-May-2026', 'right': 'Call', 'strike_price': 26000.0, 'average_price': '1.9', 'cancelled_quantity': '0', 'pending_quantity': '0', 'status': 'Executed', 'user_remark': '', 'order_datetime': '15-May-2026 10:42:37', 'parent_order_id': '', 'modification_number': None, 'exchange_acknowledgement_date': None, 'SLTP_price': None, 'exchange_acknowledge_number': None, 'initial_limit': None, 'intial_sltp': None, 'LTP': None, 'limit_offset': None, 'mbc_flag': None, 'cutoff_price': None, 'validity_date': None}, {'order_id': '202605151400011378', 'exchange_order_id': '1200000069505070', 'exchange_code': 'NFO', 'stock_code': 'NIFTY', 'product_type': 'Options', 'action': 'Sell', 'order_type': 'Market', 'stoploss': '0', 'quantity': '1755', 'price': '1.95', 'validity': 'IoC', 'disclosed_quantity': '0', 'expiry_date': '26-May-2026', 'right': 'Call', 'strike_price': 26000.0, 'average_price': '1.9', 'cancelled_quantity': '0', 'pending_quantity': '0', 'status': 'Executed', 'user_remark': '', 'order_datetime': '15-May-2026 10:42:29', 'parent_order_id': '', 'modification_number': None, 'exchange_acknowledgement_date': None, 'SLTP_price': None, 'exchange_acknowledge_number': None, 'initial_limit': None, 'intial_sltp': None, 'LTP': None, 'limit_offset': None, 'mbc_flag': None, 'cutoff_price': None, 'validity_date': None}], 'Status': 200, 'Error': None}
    #print(ddo)
    if ddo['Success'] == None:
        order_exists=False
    else:
        order_exists=True
        df_order=ic.getOrderBookDF(ddo)
        print(df_order)
        print(df_order.iloc[0])

    print(f"Position exists: {pos_exists}, Order exists: {order_exists}")

    legs = trade_def["legs"]
    for i in range(1, legs+1):
        current_trade=trade_def[f"trade {i}"]
        act=trade_def[f"trade {i}"]['action']
        prd=trade_def[f"trade {i}"]['product_type']
        cont=trade_def[f"trade {i}"]['contract']
        qty=trade_def[f"trade {i}"]['quantity']
        price=trade_def[f"trade {i}"]['price']
        if price=="market":
            price=None
        else:
            price=float(price)
        print(cont)
        pos_find = df_pos.query(f"cont==@cont")
        if pos_find.empty:
            order_find=df_order.query(f"cont==@cont")
            if order_find.empty:
                print(f"No existing position or order found for {cont}. Placing new order.")              
                oid=ic.placeAutoTradeOrder(current_trade)
                if oid=="":
                    print(f"Failed to place order for {cont}. exiting...")
                    exit()
                else:
                    while True:
                        ost=ic.getOrderStatus(oid)
                        if ost in ["Executed", "Cancelled", "Rejected"]:
                            print(f"Order for {cont} is {ost}.")
                            break
                        else:
                            print(f"Order for {cont} is still pending. Status: {ost}. Checking again in 5 seconds...")
                            time.sleep(1)
            else:
                print(f"Existing order found for {cont}. Skipping order placement.")            
        else:
            print(f"Position already exists for {cont}. Skipping order placement.")


if __name__ == "__main__":
    main()
