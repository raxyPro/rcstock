"""REST API over srvYahoo (Yahoo Finance, read-only).   Start:  api_yahoo.bat   (or python api_yahoo.py --port 5058)

  GET  /health                                     no auth
  GET  /yahoo/functions                            all calls + helpers with parameters
  GET  /yahoo/yahoo/<function>?symbol=TCS&...      e.g. /yahoo/yahoo/fundamentals?symbol=TCS
                                                        /yahoo/yahoo/financials?symbol=INFY&statement=income&freq=quarterly
                                                        /yahoo/yahoo/prices?symbol=RELIANCE&period=1y&indicators=1
  raw=1 returns the untouched yfinance result (where it is JSON-able).
  Header  X-API-Key: <YAHOO_API_TOKEN or BROKER_API_TOKEN>
Settings (.env):  YAHOO_API_HOST (127.0.0.1), YAHOO_API_PORT (5058)
"""
import broker_api
import srvYahoo

app = broker_api.create_app(srvYahoo)

if __name__ == "__main__":
    broker_api.serve(srvYahoo)
