from flask import Flask, render_template, jsonify
import datetime
import time
from threading import Thread, Event

app = Flask(__name__)
stop_flag = Event()

# Assume 'sb' object with getCashQuotes and getFOQuotes functions is available
# You would typically import your trading library here
# For this example, we'll mock the functions to return sample data

def mock_getCashQuotes(mode, symbol):
    if mode == "API" and symbol == "NIFTY":
        now = datetime.datetime.now()
        return True, {'Success': [{'ltp': 22550.75 + (time.time() % 5 - 2.5), 'ltt': now.strftime("%H:%M:%S")}]}
    else:
        return False, {}

def mock_getFOQuotes(mode, payload):
    if mode == "API":
        now = datetime.datetime.now()
        if payload['stock_code'] == "NIFTY" and payload['strike_price'] == "22400" and payload['expiry_date'] == "2025-04-09":
            if payload['right'] == "call":
                return True, {'Success': [{'ltp': 185.20 + (time.time() % 3 - 1.5), 'ltt': now.strftime("%H:%M:%S")}]}
            elif payload['right'] == "put":
                return True, {'Success': [{'ltp': 95.80 + (time.time() % 4 - 2), 'ltt': now.strftime("%H:%M:%S")}]}
    return False, {}

sb = type('SB', (), {'getCashQuotes': mock_getCashQuotes, 'getFOQuotes': mock_getFOQuotes})()
import srv_breeze as sb

def fetch_quotes():
    mode = "API"
    quotes_data = {}

    # Get Nifty Spot Quote
    res_nifty, q_nifty = sb.getCashQuotes(mode, 'NIFTY')
    if 'Success' in q_nifty:
        quotes_data['nifty'] = {'ltp': q_nifty['Success'][0]['ltp'], 'ltt': q_nifty['Success'][0]['ltt']}
    else:
        quotes_data['nifty'] = None

    # Get Nifty 22400 Call Option Quote
    payload_call = {"stock_code": "NIFTY", "exchange_code": "NFO", "product_type": "options",
                    "expiry_date": "2025-04-09", "strike_price": "22400", "right": "call"}
    res_call, q_call = sb.getFOQuotes(mode, payload_call)
    if res_call and 'Success' in q_call:
        quotes_data['call'] = {'ltp': q_call['Success'][0]['ltp'], 'ltt': q_call['Success'][0]['ltt']}
    else:
        quotes_data['call'] = None

    # Get Nifty 22400 Put Option Quote
    payload_put = {"stock_code": "NIFTY", "exchange_code": "NFO", "product_type": "options",
                   "expiry_date": "2025-04-09", "strike_price": "22400", "right": "put"}
    res_put, q_put = sb.getFOQuotes(mode, payload_put)
    if res_put and 'Success' in q_put:
        quotes_data['put'] = {'ltp': q_put['Success'][0]['ltp'], 'ltt': q_put['Success'][0]['ltt']}
    else:
        quotes_data['put'] = None

    return quotes_data

@app.route('/')
def index():
    return render_template('quotes.html')

@app.route('/getquote')
def get_quote():
    quotes = fetch_quotes()
    return jsonify(quotes)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')