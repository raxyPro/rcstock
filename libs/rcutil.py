import pandas as pd
import numpy as np
from datetime import datetime,timedelta,timezone
def breezeInit(todayKey): #' 25-Feb-26'
  ist_offset = timezone(timedelta(hours=5, minutes=30))
  dt_ist=datetime.now(ist_offset)

  from breeze_connect import BreezeConnect
  isec = BreezeConnect(api_key="y6W095C7=29181$pJ480750n6`b1334z")
  try:
      isec.generate_session(api_secret="820E21)x636e422~9261L30e0~0s1kMB",session_token=todayKey) 
      print(isec)
  except Exception as e:
      return False, print(e),isec
  finally:
      return True, f"Init Success {dt_ist}",isec
def getShortColName(col):
    rcol=[]
    new_col_map = {'segment':'seg',
                   'product_type':'prd',
                   'exchange_code':'exg',
                   'stock_code':'ic_sym',
                   'expiry_date':'expdt',
                   'average_price':'avg',
                   'strike_price':'stk',
                   'open_interest':'oi',
                   'quantity':'qty',
                   'action':'act',
                   'best_bid_price':'bbp',
                   'best_offer_price':'bop',
                   'best_bid_quantity':'bbq',
                   'best_offer_quantity':'boq',
                   'ltp_percent_change':'lptc',
                   'upper_circuit':'uc',
                   'lower_circuit':'lc',
                   'total_quantity_traded':'tqt',
                   'total_buy_qty':'totbq',
                   'total_sell_qty':'totsq',
                   'previous_close':'pcls',
                   'average_cost':'avg',
                   'brokerage_amount':'brk',
                   'total_taxes':'taxtot',
                   'order_type':'otype'
                   }
    for c in col:
        if c in new_col_map:
           new = new_col_map[c]
           rcol.append(new)
        else:
           rcol.append(c)
    return rcol

def getQuotes(isec,sym,exg,prd,exp,right,stk):
   dd=isec.get_quotes(stock_code=f'{sym}',exchange_code=f'{exg}',expiry_date=f'{exp}',strike_price=stk,right=f"{right}",product_type=f'{prd}')
   # Check if the API call was successful and contains 'Success' data
   if dd and dd.get('Status') == 200 and dd.get('Success'):
      ltp=dd['Success'][0]['ltp']
      ltt=dd['Success'][0]['ltt']
      #print(ltp,ltt)
      format_string = "%d-%b-%Y %H:%M:%S"
      from datetime import datetime
      from zoneinfo import ZoneInfo
      dt_naive = datetime.strptime(ltt, format_string)
      # Get current time in IST
      ist_now = datetime.now(ZoneInfo("Asia/Kolkata"))
      dt = dt_naive.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
      #print(dt,ist_now)
      dtf=ist_now-dt
      return ltp,dtf.days,dtf.total_seconds()
   else:
      # Handle the error case, print an informative message and return None for the values
      error_message = dd.get('Error', 'Unknown API error or malformed response.') if dd else 'API response was empty or malformed.'
      print(f"Error fetching quotes for {sym} (Exchange: {exg}, Product: {prd}, Expiry: {exp}, Right: {right}, Strike: {stk}): {error_message}")
      return None, None, None # Return None for all values if there's an error
   #print(f"Days: {dtf.days}")               # 3
   #print(f"Total Seconds: {dtf.total_seconds()}") # 263255.0
#Open Position
def get_pfpos(isec):
   
   nifty_ltp=isec.get_quotes(stock_code='NIFTY',exchange_code='NSE')['Success'][0]['ltp']
   dfp=pd.DataFrame(isec.get_portfolio_positions()['Success'])
   dfp['cash']=nifty_ltp
   dfp['remark']=''
   dfp.drop(columns=['settlement_id','margin_amount','stock_index_indicator','cover_quantity','stoploss_trigger','stoploss'],inplace=True)
   dfp.drop(columns=['available_margin','squareoff_mode','mtf_sell_quantity','mtf_net_amount_payable','mtf_expiry_date'],inplace=True)
   dfp.drop(columns=['cover_order_executed_quantity','pledge_status','underlying','cover_order_flow','order_segment_code','take_profit','order_id'],inplace=True)
   #print(dfp.columns)
   dfp['pl'] = (dfp['ltp'].astype(float) - dfp['average_price'].astype(float)) * dfp['quantity'].astype(int)
   dfp['pl'] = np.where(dfp['action'] == 'Sell', -1, 1) * dfp['pl']
   dfp.columns=getShortColName(dfp.columns)
   
   return dfp