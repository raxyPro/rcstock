"""REST API over srvBreeze.   Start:  api_breeze.bat   (or python api_breeze.py --port 5055)

  GET  /health                                   no auth
  GET  /breeze/functions                         all calls, kind (read/trade) and parameters
  GET  /breeze/profiles                          profiles + session status
  GET  /breeze/<profile>/<function>?a=1&b=2      read calls      e.g. /breeze/ic-rax/portfolio_positions
  POST /breeze/<profile>/<function>   {json}     trade calls
  GET  /breeze/<profile>/contract_quote?cont=NIFTY|2026-11-25|24000|Put
  POST /breeze/<profile>/place_contract_order    {"cont": "...", "action": "buy", "quantity": 75}

  raw=1 returns the untouched Breeze response.   Header  X-API-Key: <BREEZE_API_TOKEN or BROKER_API_TOKEN>
Settings (.env):  BREEZE_API_HOST (127.0.0.1), BREEZE_API_PORT (5055)
"""
import broker_api
import srvBreeze

app = broker_api.create_app(srvBreeze)

if __name__ == "__main__":
    broker_api.serve(srvBreeze)
