"""REST API over srvDhan.   Start:  api_dhan.bat   (or python api_dhan.py --port 5056)

  GET  /health                                   no auth
  GET  /dhan/functions                         all calls, kind (read/trade) and parameters
  GET  /dhan/profiles                          profiles + session status
  GET  /dhan/<profile>/<function>?a=1&b=2      read calls
  POST /dhan/<profile>/<function>   {json}     trade calls
  dict/list parameters in a GET query are passed as JSON, e.g. securities={"NSE_EQ":[1333]}

  raw=1 returns the untouched SDK response.   Header  X-API-Key: <DHAN_API_TOKEN or BROKER_API_TOKEN>
Settings (.env):  DHAN_API_HOST (127.0.0.1), DHAN_API_PORT (5056)
"""
import broker_api
import srvDhan

app = broker_api.create_app(srvDhan)

if __name__ == "__main__":
    broker_api.serve(srvDhan)
