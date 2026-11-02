"""REST API over srvZerodha.   Start:  api_zerodha.bat   (or python api_zerodha.py --port 5057)

  GET  /health                                   no auth
  GET  /zerodha/functions                         all calls, kind (read/trade) and parameters
  GET  /zerodha/profiles                          profiles + session status
  GET  /zerodha/<profile>/<function>?a=1&b=2      read calls
  POST /zerodha/<profile>/<function>   {json}     trade calls
  dict/list parameters in a GET query are passed as JSON, e.g. securities={"NSE_EQ":[1333]}

  raw=1 returns the untouched SDK response.   Header  X-API-Key: <ZERODHA_API_TOKEN or BROKER_API_TOKEN>
Settings (.env):  ZERODHA_API_HOST (127.0.0.1), ZERODHA_API_PORT (5057)
"""
import broker_api
import srvZerodha

app = broker_api.create_app(srvZerodha)

if __name__ == "__main__":
    broker_api.serve(srvZerodha)
