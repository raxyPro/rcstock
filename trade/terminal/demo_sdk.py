"""
A pretend BreezeConnect for `python app.py --demo`: same method names and the same reply shape
({"Status": 200, "Success": ..., "Error": None}), with made-up but sensible prices.
Nothing here talks to ICICI. Market orders fill at once; limit orders fill when the price crosses.
"""
from __future__ import annotations

import datetime as dt
import math
import random
import time

NAMES = {"SBIN": ("STABAN", "STATE BANK OF INDIA"), "RELIANCE": ("RELIND", "RELIANCE INDUSTRIES"),
         "INFY": ("INFTEC", "INFOSYS"), "HDFCBANK": ("HDFBAN", "HDFC BANK"), "TCS": ("TCS", "TATA CONSULTANCY"),
         "ICICIBANK": ("ICIBAN", "ICICI BANK")}
BASE = {"NIFTY": 25120.0, "CNXBAN": 56300.0, "NIFFIN": 26800.0, "STABAN": 872.0, "RELIND": 1452.0,
        "INFTEC": 1528.0, "HDFBAN": 1002.0, "TCS": 3105.0, "ICIBAN": 1418.0}
VOL = {"NIFTY": 0.13, "CNXBAN": 0.15, "NIFFIN": 0.14}
STEP = {"NIFTY": 50, "CNXBAN": 100, "NIFFIN": 50}


def _resp(success):
    return {"Status": 200, "Success": success, "Error": None}


def _err(msg):
    return {"Status": 500, "Success": None, "Error": msg}


def _d(s) -> dt.date:
    s = str(s)
    return dt.date.fromisoformat(s[:10]) if s[4] == "-" else dt.datetime.strptime(s[:11], "%d-%b-%Y").date()


def _bfmt(d: dt.date) -> str:
    return d.strftime("%d-%b-%Y")


def last_tuesday(y, m) -> dt.date:
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - 1) % 7)


def _ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(spot, k, days, vol, right):
    t = max(days, 0.3) / 365
    if spot <= 0:
        return 0
    d1 = (math.log(spot / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    d2 = d1 - vol * math.sqrt(t)
    call = spot * _ncdf(d1) - k * _ncdf(d2)
    return max(0.05, call if right == "call" else call - spot + k)


class DemoBreeze:
    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.t0 = time.time()
        self.drift = {c: self.rng.uniform(-0.004, 0.004) for c in BASE}
        self.orders: dict[str, dict] = {}
        self.n = 0
        today = dt.date.today()
        self.today = today
        # a couple of positions so the Positions tab has something to show
        exp = self._monthly(today)[0]
        weekly = self._weekly(today)[0]
        self._seed_fill("NIFTY", "NFO", "options", "sell", 65, weekly, "call", 25300)
        self._seed_fill("NIFTY", "NFO", "options", "sell", 65, weekly, "put", 24950)
        self._seed_fill("STABAN", "NFO", "futures", "buy", 750, exp, "others", 0)
        self._seed_fill("STABAN", "NSE", "margin", "buy", 30, None, "", 0)
        self.history = self._fake_history(today)

    # ----------------------------------------------------------------- market model
    def spot(self, code):
        base = BASE.get(code, 500.0)
        mins = (time.time() - self.t0) / 60
        wiggle = math.sin(mins / 3 + len(code)) * 0.0015 + self.rng.uniform(-0.0004, 0.0004)
        return round(base * (1 + self.drift[code] + wiggle) if code in self.drift else base, 2)

    def _monthly(self, today):
        out, y, m = [], today.year, today.month
        while len(out) < 3:
            d = last_tuesday(y, m)
            if d >= today:
                out.append(d)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        return out

    def _weekly(self, today):
        d = today + dt.timedelta(days=(1 - today.weekday()) % 7)
        return [d + dt.timedelta(days=7 * i) for i in range(6)]

    def expiries(self, code):
        today = dt.date.today()
        months = self._monthly(today)
        if code == "NIFTY":
            return sorted(set(months) | set(self._weekly(today)))
        return months

    def opt_price(self, code, expiry: dt.date, strike, right):
        s = self.spot(code)
        days = (expiry - dt.date.today()).days + 0.5
        return round(round(bs(s, strike, days, VOL.get(code, 0.26), right) * 20) / 20, 2)

    def fut_price(self, code, expiry: dt.date):
        days = (expiry - dt.date.today()).days
        return round(self.spot(code) * (1 + 0.065 * days / 365), 1)

    def _step(self, code):
        if code in STEP:
            return STEP[code]
        s = BASE.get(code, 500)
        return 5 if s < 500 else (10 if s < 1000 else (20 if s < 2500 else 50))

    def price_of(self, o):
        if o["exchange_code"] == "NSE":
            return self.spot(o["stock_code"])
        exp = _d(o["expiry_date"])
        if o["right"].lower() == "others":
            return self.fut_price(o["stock_code"], exp)
        return self.opt_price(o["stock_code"], exp, float(o["strike_price"]), o["right"].lower())

    # ----------------------------------------------------------------- session
    def generate_session(self, api_secret="", session_token=""):
        return None

    def get_customer_details(self, api_session=""):
        return _resp({"idirect_userid": "DEMO1234", "idirect_user_name": "DEMO USER (no real account)",
                      "idirect_ORD_TYP": "N", "idirect_lastlogin_time": dt.datetime.now().strftime("%d-%b-%Y %H:%M:%S"),
                      "exg_trade_date": {"NSE": _bfmt(dt.date.today()), "NFO": _bfmt(dt.date.today())},
                      "exg_status": {"NSE": "O", "NFO": "O"},
                      "segments_allowed": {"Trading": "Y", "Equity": "Y", "Derivatives": "Y", "Currency": "N"}})

    def get_funds(self):
        return _resp({"bank_account": "XXXXXXXX1234", "total_bank_balance": 1250000.0, "allocated_equity": 300000.0,
                      "allocated_fno": 800000.0, "block_by_trade_equity": 26160.0, "block_by_trade_fno": 312400.0,
                      "unallocated_balance": "150000.0"})

    def get_names(self, exchange_code="", stock_code=""):
        code, name = NAMES.get(stock_code.upper(), (None, None))
        if not code:
            return {"Status": 500, "Error": "Result Not Found"}
        return {"exchange_code": exchange_code, "exchange_stock_code": stock_code.upper(), "isec_stock_code": code,
                "isec_token": "3045", "company name": name}

    # ----------------------------------------------------------------- quotes
    def get_quotes(self, stock_code="", exchange_code="", expiry_date="", product_type="", right="", strike_price=""):
        if stock_code not in BASE:
            return _err("No Data Found")
        if product_type == "cash":
            s = self.spot(stock_code)
            prev = BASE[stock_code]
            return _resp([{"exchange_code": "NSE", "stock_code": stock_code, "ltp": s, "open": round(prev * 1.001, 2),
                           "high": round(max(s, prev) * 1.004, 2), "low": round(min(s, prev) * 0.995, 2),
                           "previous_close": prev, "ltp_percent_change": round((s / prev - 1) * 100, 2),
                           "best_bid_price": round(s - 0.05, 2), "best_offer_price": round(s + 0.05, 2),
                           "total_quantity_traded": 1834500}])
        exp = _d(expiry_date)
        px = self.fut_price(stock_code, exp) if product_type == "futures" else \
            self.opt_price(stock_code, exp, float(strike_price), right)
        return _resp([{"exchange_code": "NFO", "stock_code": stock_code, "ltp": px, "expiry_date": _bfmt(exp)}])

    def get_option_chain_quotes(self, stock_code="", exchange_code="", expiry_date="", product_type="", right="",
                                strike_price=""):
        if stock_code not in BASE:
            return _err("No Data Found")
        s = self.spot(stock_code)
        if product_type == "futures":
            rows = []
            for e in self._monthly(dt.date.today()):
                p = self.fut_price(stock_code, e)
                rows.append({"stock_code": stock_code, "expiry_date": _bfmt(e), "right": "Others", "ltp": p,
                             "best_bid_price": p - 0.5, "best_offer_price": p + 0.5, "ltp_percent_change": 0.42,
                             "open_interest": self.rng.randint(1, 20) * 100000, "chnge_oi": self.rng.randint(-50, 50) * 1000,
                             "total_quantity_traded": self.rng.randint(1, 90) * 10000, "spot_price": s})
            return _resp(rows)
        exp = _d(expiry_date)
        if exp not in self.expiries(stock_code):
            return _err("No Data Found")
        step = self._step(stock_code)
        atm = round(s / step) * step
        strikes = [float(strike_price)] if strike_price else [atm + i * step for i in range(-25, 26)]
        rows = []
        for k in strikes:
            p = self.opt_price(stock_code, exp, k, right)
            dist = abs(k - atm) / step
            rows.append({"stock_code": stock_code, "expiry_date": _bfmt(exp), "right": right.title(), "strike_price": k,
                         "ltp": p, "best_bid_price": max(0.05, round(p - 0.1, 2)), "best_offer_price": round(p + 0.1, 2),
                         "open_interest": int(4_000_000 / (1 + dist) * self.rng.uniform(0.6, 1.4)),
                         "chnge_oi": int(self.rng.uniform(-1, 1) * 300_000 / (1 + dist)),
                         "ltp_percent_change": round(self.rng.uniform(-30, 30), 2),
                         "total_quantity_traded": int(9_000_000 / (1 + dist)), "spot_price": s})
        return _resp(rows)

    # ----------------------------------------------------------------- orders
    def _new_order(self, **o):
        self.n += 1
        oid = f"2026{dt.date.today():%m%d}{self.n:08d}"
        o.update(order_id=oid, order_datetime=dt.datetime.now().strftime("%d-%b-%Y %H:%M:%S"),
                 status="Ordered", average_price="0", pending_quantity=o["quantity"], cancelled_quantity="0")
        self.orders[oid] = o
        return o

    def _seed_fill(self, code, exch, product, action, qty, expiry, right, strike):
        o = self._new_order(stock_code=code, exchange_code=exch, product_type=product, action=action.title(),
                            order_type="Market", quantity=str(qty), price="0", validity="Day",
                            expiry_date=_bfmt(expiry) if expiry else "", right=right.title() if right else "",
                            strike_price=str(strike))
        px = self.price_of(o) * (1.03 if action == "sell" else 0.98)
        o.update(status="Executed", average_price=str(round(px, 2)), pending_quantity="0")

    def _tick(self, o):
        if o["status"] != "Ordered":
            return
        px = self.price_of(o)
        lim = float(o["price"] or 0)
        buy = o["action"].lower() == "buy"
        if o["order_type"].lower() == "market" or (buy and px <= lim) or (not buy and px >= lim):
            o.update(status="Executed", average_price=str(round(px if o["order_type"].lower() == "market" else lim, 2)),
                     pending_quantity="0")

    def place_order(self, stock_code="", exchange_code="", product="", action="", order_type="", stoploss="",
                    quantity="", price="", validity="", validity_date="", disclosed_quantity="", expiry_date="",
                    right="", strike_price="", user_remark="", **kw):
        if stock_code not in BASE:
            return _err("Invalid stock code")
        o = self._new_order(stock_code=stock_code, exchange_code=exchange_code.upper(), product_type=product.title(),
                            action=action.title(), order_type=order_type.title(), quantity=str(quantity),
                            price=str(price or 0), validity=validity.title(),
                            expiry_date=_bfmt(_d(expiry_date)) if expiry_date else "",
                            right=right.title(), strike_price=str(strike_price or 0))
        if self.rng.random() < 0.05:
            o.update(status="Rejected", cancellation_reason="Demo: random rejection (5% chance) to test retries")
        else:
            self._tick(o)
        return _resp({"order_id": o["order_id"], "message": "Successfully Placed the order"})

    def get_order_detail(self, exchange_code="", order_id=""):
        o = self.orders.get(order_id)
        if not o:
            return _err("No Data Found")
        self._tick(o)
        return _resp([dict(o)])

    def get_order_list(self, exchange_code="", from_date="", to_date=""):
        rows = []
        for o in self.orders.values():
            self._tick(o)
            if o["exchange_code"] == exchange_code.upper():
                rows.append(dict(o))
        return _resp(rows) if rows else _err("No Data Found")

    def cancel_order(self, exchange_code="", order_id=""):
        o = self.orders.get(order_id)
        if not o or o["status"] != "Ordered":
            return _err("Order cannot be cancelled")
        o.update(status="Cancelled", cancelled_quantity=o["pending_quantity"], pending_quantity="0")
        return _resp({"order_id": order_id, "message": "Successfully cancelled"})

    def modify_order(self, order_id="", exchange_code="", order_type="", stoploss="", quantity="", price="",
                     validity="", disclosed_quantity="", validity_date=""):
        o = self.orders.get(order_id)
        if not o or o["status"] != "Ordered":
            return _err("Order has already been executed and cannot be modified.")
        o["order_type"] = order_type.title()
        if price:
            o["price"] = str(price)
        if quantity:
            o.update(quantity=str(quantity), pending_quantity=str(quantity))
        self._tick(o)
        return _resp({"order_id": order_id, "message": "Successfully modified"})

    # ----------------------------------------------------------------- portfolio
    def get_historical_data_v2(self, interval="", from_date="", to_date="", stock_code="", exchange_code="", product_type="", **kw):
        """Pretend candles: a smooth wave around the base price (5minute, 30minute or 1day), up to now."""
        if stock_code not in BASE:
            return _err("No Data Found")
        base = BASE[stock_code]
        f, t = _d(from_date), min(_d(to_date), dt.date.today())
        now = dt.datetime.now()
        step = {"1minute": 1, "5minute": 5, "30minute": 30}.get(interval)
        px = lambda ts: base * (1 + 0.012 * math.sin(ts / 18000 + len(stock_code)) + 0.004 * math.sin(ts / 1300))
        out, day = [], f
        while day <= t:
            if day.weekday() < 5:
                if step is None:
                    ts = dt.datetime.combine(day, dt.time(15, 30)).timestamp()
                    c = px(ts); o = px(ts - 22500)
                    out.append({"datetime": f"{day} 00:00:00", "open": round(o, 2), "high": round(max(o, c) * 1.004, 2),
                                "low": round(min(o, c) * 0.996, 2), "close": round(c, 2), "volume": 100000})
                else:
                    k = dt.datetime.combine(day, dt.time(9, 15))
                    end = dt.datetime.combine(day, dt.time(15, 30))
                    while k < end and k <= now:
                        a, b = px(k.timestamp()), px((k + dt.timedelta(minutes=step)).timestamp())
                        out.append({"datetime": f"{k:%Y-%m-%d %H:%M:%S}", "open": round(a, 2), "high": round(max(a, b) * 1.0005, 2),
                                    "low": round(min(a, b) * 0.9995, 2), "close": round(b, 2), "volume": 1000})
                        k += dt.timedelta(minutes=step)
            day += dt.timedelta(days=1)
        return _resp(out)

    def margin_calculator(self, payload, exchange_code=""):
        """Rough stand-in for ICICI's basket margin: short options / futures ~12% of notional (less a hedge credit), bought options = premium."""
        span = exposure = premium = 0.0
        for p in payload:
            q, px = float(p["quantity"]), float(p["price"] or 0)
            spot = self.spot(p["stock_code"])
            if p["product"] == "futures":
                span += 0.09 * spot * q; exposure += 0.03 * spot * q
            elif p["action"] == "sell":
                span += 0.09 * spot * q; exposure += 0.03 * spot * q
            else:
                premium += px * q; span -= 0.05 * spot * q        # long options reduce the basket span
        span = max(span, 0.0)
        return _resp({"span_margin_required": round(span, 2), "non_span_margin_required": round(exposure, 2),
                      "order_value": round(premium, 2), "order_margin": round(span + exposure + premium, 2),
                      "trade_margin": round(span + exposure, 2), "block_trade_margin": round(span + exposure + premium, 2)})

    def get_portfolio_positions(self):
        book: dict[tuple, dict] = {}
        for o in self.orders.values():
            self._tick(o)
            if o["status"] != "Executed":
                continue
            key = (o["exchange_code"], o["stock_code"], o["expiry_date"], o["right"], o["strike_price"],
                   o["product_type"])
            q = int(o["quantity"]) * (1 if o["action"] == "Buy" else -1)
            b = book.setdefault(key, {"qty": 0, "cost": 0.0, "o": o})
            if b["qty"] == 0 or (b["qty"] > 0) == (q > 0):
                b["cost"] += abs(q) * float(o["average_price"])
            else:
                b["cost"] = abs(b["qty"] + q) * (b["cost"] / abs(b["qty"])) if abs(q) < abs(b["qty"]) else \
                    abs(b["qty"] + q) * float(o["average_price"])
            b["qty"] += q
        rows = []
        for (ex, code, exp, right, strike, prod), b in book.items():
            if b["qty"] == 0:
                continue
            o = b["o"]
            rows.append({"segment": "fno" if ex == "NFO" else "equity", "product_type": prod, "exchange_code": ex,
                         "stock_code": code, "expiry_date": exp, "strike_price": strike, "right": right,
                         "action": "Buy" if b["qty"] > 0 else "Sell", "quantity": str(abs(b["qty"])),
                         "average_price": str(round(b["cost"] / abs(b["qty"]), 2)), "ltp": str(self.price_of(o)),
                         "settlement_id": "2026207"})
        return _resp(rows)

    def get_portfolio_holdings(self, **kw):
        return _err("No Data Found")

    def _fake_history(self, today):
        out = []
        d = today - dt.timedelta(days=40)
        while d < today:
            if d.weekday() < 5:
                exp = d + dt.timedelta(days=(1 - d.weekday()) % 7 or 7)
                k = round(BASE["NIFTY"] * (1 + self.rng.uniform(-0.03, 0.03)) / 50) * 50
                for right in ("Call", "Put"):
                    p = round(self.rng.uniform(60, 160), 2)
                    for act, px in (("Sell", p), ("Buy", round(p * self.rng.uniform(0.5, 1.6), 2))):
                        out.append({"trade_date": _bfmt(d), "stock_code": "NIFTY", "action": act, "quantity": "65",
                                    "average_cost": str(px), "brokerage_amount": "20.00", "product_type": "Options",
                                    "exchange_code": "NFO", "order_id": f"2026{d:%m%d}{self.rng.randint(1, 9999):08d}",
                                    "expiry_date": _bfmt(exp), "right": right, "strike_price": str(k),
                                    "total_taxes": str(round(px * 65 * 0.0012, 2)),
                                    "ltp": str(round(max(0.05, px * self.rng.uniform(0, 1.2)), 2))})
            d += dt.timedelta(days=1)
        # a few cash trades (ICICI's cash trade book sends average_cost = total value, like here)
        for days_ago, code, act, qty, px in ((30, "STABAN", "Buy", 100, 842.5), (12, "STABAN", "Sell", 60, 869.1),
                                             (20, "RELIND", "Buy", 50, 1418.0)):
            dd = today - dt.timedelta(days=days_ago)
            out.append({"trade_date": _bfmt(dd), "stock_code": code, "action": act, "quantity": str(qty),
                        "average_cost": f"{qty * px:.2f}", "brokerage_amount": f"{qty * px * 0.0007:.2f}",
                        "product_type": "Margin", "exchange_code": "NSE", "order_id": f"{dd:%Y%m%d}Z4{self.rng.randint(1, 99999):08d}",
                        "expiry_date": None, "right": None, "strike_price": None, "settlement_code": "2026190",
                        "order_type": "Market", "total_taxes": f"{qty * px * 0.0012:.2f}", "ltp": str(self.spot(code))})
        return out

    def get_trade_list(self, from_date="", to_date="", exchange_code="", product_type="", action="", stock_code=""):
        lo, hi = _d(from_date), _d(to_date)
        self.trade_calls = getattr(self, "trade_calls", 0) + 1     # today's charges appear from the 2nd fetch on
        rows = [t for t in self.history if lo <= _d(t["trade_date"]) <= hi and t["exchange_code"] == exchange_code.upper()]
        for o in self.orders.values():
            if o["status"] == "Executed" and o["exchange_code"] == exchange_code.upper() and lo <= dt.date.today() <= hi:
                avg = float(o["average_price"]) * (int(o["quantity"]) if o["exchange_code"] == "NSE" else 1)
                rows.append({"trade_date": _bfmt(dt.date.today()), "stock_code": o["stock_code"], "action": o["action"],
                             "quantity": o["quantity"], "average_cost": f"{avg:.2f}",
                             "brokerage_amount": "20.00" if self.trade_calls > 1 else "0", "ltp": str(self.price_of(o)),
                             "product_type": o["product_type"], "exchange_code": o["exchange_code"],
                             "order_id": o["order_id"], "expiry_date": o["expiry_date"], "right": o["right"],
                             "strike_price": o["strike_price"],
                             "total_taxes": f"{float(o['average_price']) * int(o['quantity']) * 0.0005:.2f}" if self.trade_calls > 1 else "0"})
        return _resp(rows) if rows else _err("No Data Found")
