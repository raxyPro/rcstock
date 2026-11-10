import dhanhq
from flask import Flask, render_template, jsonify
from flask_cors import CORS
from datetime import datetime

import importlib
import srv_trade_dh as stdh
importlib.reload(stdh)

app = Flask(__name__)
CORS(app)

import pandas as pd
from dhanhq import dhanhq

from flask import session

access_token="eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzU4MTgxOTI1LCJ0b2tlbkNvbnN1bWVyVHlwZSI6IlNFTEYiLCJ3ZWJob29rVXJsIjoiIiwiZGhhbkNsaWVudElkIjoiMTEwNTYzNjE3NCJ9.zIMjJzw9xCCKfwONkpqn7-lJxdfmoQ16rcXHfcz4UnoLMtHAI9lLCOlnqKcmuGUDYRtAYRwKBcbrduU4mnLkkw"
client_id = "1105636174"
dhan = dhanhq(client_id,access_token)
app.config["dhan"] = dhan



@app.route("/")
def home():
    return render_template("dhantrade.html")

@app.route("/optionchain")
def option_chain():
    dhan=app.config["dhan"]
    expiry_list = dhan.expiry_list("NSE:NIFTY", "NSE")
    option_chain = dhan.option_chain("NSE:NIFTY", "NSE", expiry_list[0])
    return jsonify(option_chain)

if __name__ == "__main__":
    app.run(debug=True)