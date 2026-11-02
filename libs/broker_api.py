"""Shared pieces for every broker library (srvBreeze, srvDhan, srvZerodha).

  parse_date(v)                    '2026-10-30' / '30-Oct-2026' / date -> datetime.date
  BrokerClient(url, broker, prof)  remote client with the same method names as the srv<Broker> class
  create_app(module) / serve(...)  Flask REST API for one broker module

A broker module must provide:
  BROKER      'breeze' | 'dhan' | 'zerodha'
  FUNCTIONS   {name: (sdk_method, 'read'|'trade', description)}
  HELPERS     {name: 'read'|'trade'}      extra methods on the class (contract_quote, ...)
  SERVICE     the class, SERVICE(profile) -> object with call(name, raw=False, **params)
  Error, SessionError, TradingDisabled    exception classes
  functions() list of {name, kind, desc, params}
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

import pandas as pd

import broker_cfg

DEFAULT_PORTS = {"breeze": 5055, "dhan": 5056, "zerodha": 5057, "yahoo": 5058}
_DATE_FORMATS = ["%Y-%m-%d", "%d-%b-%Y", "%d-%B-%Y", "%d%b%Y", "%d%b%y", "%d-%m-%Y", "%d/%m/%Y",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"]


def parse_date(value):
    """Returns datetime.date, or None if empty / not a recognised date."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s[:19] if "T" in s or " " in s else s, fmt).date()
        except ValueError:
            continue
    try:
        return pd.to_datetime(s).date()
    except Exception:
        return None


def ymd(value):
    d = parse_date(value)
    return d.strftime("%Y-%m-%d") if d else value


def api_token(broker):
    return broker_cfg.env_first(f"{broker.upper()}_API_TOKEN", "BROKER_API_TOKEN")


def jsonable(data):
    """DataFrame / dict / list / scalar -> (type, json-safe data, rows)."""
    if isinstance(data, pd.DataFrame):
        payload = json.loads(data.to_json(orient="records", date_format="iso"))
        return "table", payload, len(payload)
    payload = json.loads(json.dumps(data, default=str))
    return ("object" if isinstance(data, dict) else "value"), payload, None


# --------------------------------------------------------------------------- remote client
class BrokerClient:
    """Calls api_<broker>.py over HTTP; same method names as the srv<Broker> class.
        b = BrokerClient("http://127.0.0.1:5056", "dhan", "dhan-rax")
        df = b.positions()
    """

    def __init__(self, base_url, broker, profile, token=None, timeout=90):
        self.base = base_url.rstrip("/")
        self.broker = broker
        self.profile = profile
        self.token = token or api_token(broker)
        self.timeout = timeout
        self._kinds = None

    def __repr__(self):
        return f"BrokerClient('{self.base}', '{self.broker}', '{self.profile}')"

    def request(self, method, path, params=None, body=None, auth=True):
        """Low level: returns (http_status, json_dict)."""
        url = f"{self.base}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(
                {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items()})
        data = json.dumps(body, default=str).encode() if body is not None else None
        headers = {"Content-Type": "application/json"}
        if auth and self.token:
            headers["X-API-Key"] = self.token
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode() or "{}")
            except ValueError:
                return e.code, {"status": "error", "msg": f"HTTP {e.code}"}

    def _ok(self, method, path, params=None, body=None):
        code, out = self.request(method, path, params, body)
        if out.get("status") != "ok":
            raise RuntimeError(f"HTTP {code}: {out.get('msg', out)}")
        return out

    def health(self):
        return self._ok("GET", "/health")

    def profiles(self):
        return pd.DataFrame(self._ok("GET", f"/{self.broker}/profiles")["data"])

    def functions(self):
        return self._ok("GET", f"/{self.broker}/functions")["data"]

    def kind(self, name):
        if self._kinds is None:
            self._kinds = {f["name"]: f["kind"] for f in self.functions()}
        return self._kinds.get(name, "read")

    def call(self, name, raw=False, **params):
        q = {"raw": 1} if raw else {}
        path = f"/{self.broker}/{self.profile}/{name}"
        if self.kind(name) == "trade":
            out = self._ok("POST", path, q, params)
        else:
            out = self._ok("GET", path, {**params, **q})
        if not raw and out.get("type") == "table":
            return pd.DataFrame(out["data"])
        return out["data"]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda raw=False, **p: self.call(name, raw=raw, **p)


# --------------------------------------------------------------------------- Flask app
def _maybe_json(v):
    if isinstance(v, str) and v[:1] in ("{", "[") and v[-1:] in ("}", "]"):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def create_app(mod):
    import hmac
    from flask import Flask, jsonify, request

    broker = mod.BROKER
    token = api_token(broker)
    app = Flask(f"api_{broker}")
    clients = {}

    def client(profile):
        key = broker_cfg.resolve_name(profile)
        broker_cfg.get_profile(key, broker)  # raises if the profile is another broker
        if key not in clients:
            clients[key] = mod.SERVICE(key)
        return clients[key]

    def ok(data, **meta):
        typ, payload, rows = jsonable(data)
        out = dict(status="ok", type=typ, data=payload, **meta)
        if rows is not None:
            out["rows"] = rows
        return jsonify(out)

    def err(msg, code=400):
        return jsonify(status="error", msg=str(msg)), code

    @app.before_request
    def check_auth():
        if request.path == "/health":
            return None
        if not token:
            if request.remote_addr not in ("127.0.0.1", "::1"):
                return err(f"{broker.upper()}_API_TOKEN / BROKER_API_TOKEN not set in .env - localhost only", 401)
            return None
        given = request.headers.get("X-API-Key", "") or request.args.get("api_key", "")
        if not hmac.compare_digest(given, token):
            return err("invalid or missing X-API-Key", 401)
        return None

    @app.get("/health")
    def health():
        return jsonify(status="ok", service=f"api_{broker}", time=datetime.now().isoformat(timespec="seconds"))

    @app.get(f"/{broker}/functions")
    def list_functions():
        rows = mod.functions()
        rows += [{"name": n, "kind": k, "desc": "rcstock helper", "params": []} for n, k in mod.HELPERS.items()]
        return ok(rows)

    @app.get(f"/{broker}/profiles")
    def profiles():
        sessions = broker_cfg.all_sessions()
        rows = []
        for k, p in broker_cfg.load_all().items():
            if p.get("broker") != broker:
                continue
            s = sessions.get(k, {})
            rows.append({"profile": k, "name": p.get("name", ""), "allow_trading": bool(p.get("allow_trading")),
                         "session_valid": broker_cfg.session_valid(s) or not getattr(mod, "NEEDS_LOGIN", True), "login": f"{s.get('date', '')} {s.get('time', '')}".strip(),
                         "expires": s.get("expires", ""), "client_code": s.get("client_code", "")})
        return ok(rows)

    @app.route(f"/{broker}/<profile>/<function>", methods=["GET", "POST"])
    def run(profile, function):
        t0 = time.time()
        params = {k: _maybe_json(v) for k, v in request.args.items()}
        if request.method == "POST":
            body = request.get_json(silent=True) or {}
            if not isinstance(body, dict):
                return err("JSON body must be an object")
            params.update(body)
        raw = str(params.pop("raw", "0")).lower() in ("1", "true", "yes")
        params.pop("api_key", None)

        kind = mod.FUNCTIONS[function][1] if function in mod.FUNCTIONS else mod.HELPERS.get(function)
        if kind is None:
            return err(f"unknown function '{function}' - see /{broker}/functions", 404)
        if kind == "trade" and request.method != "POST":
            return err(f"'{function}' changes orders/funds - use POST", 405)
        try:
            b = client(profile)
            if function in mod.FUNCTIONS:
                data = b.call(function, raw=raw, **params)
            else:
                data = getattr(b, function)(**({**params, "raw": True} if raw else params))
        except broker_cfg.BrokerConfigError as e:
            return err(e, 404)
        except mod.SessionError as e:
            return err(e, 401)
        except mod.TradingDisabled as e:
            return err(e, 403)
        except (mod.Error, KeyError, TypeError, ValueError) as e:
            return err(f"{type(e).__name__}: {e}", 400)
        except Exception as e:  # SDK / network errors
            return err(f"{type(e).__name__}: {e}", 500)
        return ok(data, profile=broker_cfg.resolve_name(profile), function=function,
                  secs=round(time.time() - t0, 2))

    return app


def serve(mod):
    import argparse
    broker = mod.BROKER
    ap = argparse.ArgumentParser(description=f"{broker} REST API")
    ap.add_argument("--host", default=os.environ.get(f"{broker.upper()}_API_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int,
                    default=int(os.environ.get(f"{broker.upper()}_API_PORT", DEFAULT_PORTS.get(broker, 5060))))
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()
    app = create_app(mod)
    if not api_token(broker):
        print(f"WARNING: {broker.upper()}_API_TOKEN / BROKER_API_TOKEN not set in .env - localhost calls only.")
    print(f"{broker} API on http://{a.host}:{a.port}   profiles: {', '.join(broker_cfg.list_profiles(broker))}")
    app.run(host=a.host, port=a.port, debug=a.debug, threaded=True)
