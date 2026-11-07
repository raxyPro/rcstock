"""
Event bot - the engine: candles, conditions, picking the instrument, opening / watching / closing trades.

All ICICI calls go through the terminal's Service (terminal\\service.py): the same libs login, rate limiter, expiry
list, option chain and order placement as the terminal. Paper mode = the terminal's DRY RUN (real prices, no orders).
"""
from __future__ import annotations

import datetime as dt
import json
import time

MKT_OPEN, MKT_CLOSE = dt.time(9, 15), dt.time(15, 30)
TF_MIN = {"5m": 5, "15m": 15, "30m": 30, "1d": 0}


# ------------------------------------------------------------------ pure helpers (no broker - easy to test)
def bucket_candles(rows: list[dict], minutes: int, now: dt.datetime) -> list[dict]:
    """5-minute candles -> `minutes` candles aligned to 09:15, closed ones only (end <= now)."""
    out: dict[dt.datetime, dict] = {}
    for r in rows:
        t = r["t"]
        start = dt.datetime.combine(t.date(), MKT_OPEN)
        mins = (t - start).seconds // 60 if t >= start else 0
        k = start + dt.timedelta(minutes=mins // minutes * minutes)
        b = out.get(k)
        if b is None:
            out[k] = {"t": k, "o": r["o"], "h": r["h"], "l": r["l"], "c": r["c"]}
        else:
            b["h"], b["l"], b["c"] = max(b["h"], r["h"]), min(b["l"], r["l"]), r["c"]
    closed = []
    for k in sorted(out):
        end = min(k + dt.timedelta(minutes=minutes), dt.datetime.combine(k.date(), MKT_CLOSE))
        if end <= now:
            closed.append(out[k])
    return closed


def sma_signal(closes: list[float], period: int, op: str) -> tuple[bool | None, str]:
    """(fires?, text). None = not enough candles."""
    if len(closes) < period + 1:
        return None, f"need {period + 1} closed candles, have {len(closes)}"
    s1 = sum(closes[-period:]) / period
    s0 = sum(closes[-period - 1:-1]) / period
    c1, c0 = closes[-1], closes[-2]
    hit = {"cross_above": c0 <= s0 and c1 > s1, "cross_below": c0 >= s0 and c1 < s1,
           "above": c1 > s1, "below": c1 < s1}[op]
    return hit, f"close {c1:.2f} vs SMA {s1:.2f} (prev {c0:.2f} / {s0:.2f})"


def price_signal(prev: float | None, now: float, level: float, op: str) -> tuple[bool, str]:
    if prev is None:
        return False, f"LTP {now:.2f}, level {level:.2f} (first look)"
    hit = prev < level <= now if op == "cross_above" else prev > level >= now
    return hit, f"LTP {prev:.2f} -> {now:.2f}, level {level:.2f}"


def direction(rule: dict) -> str:
    """long = gains when the stock rises: buy cash / future / call, or sell a put."""
    up = rule["inst"] != "option" or str(rule.get("opt_right", "CE")).upper() == "CE"
    return "long" if (rule["side"] == "buy") == up else "short"


def sltp_prices(rule: dict, entry: float, under: float, side: str, dirn: str) -> tuple[float | None, float | None]:
    """SL / target as prices of the instrument (sltp_on=instrument) or of the underlying (sltp_on=underlying)."""
    on_under = rule.get("sltp_on") == "underlying"
    base = under if on_under else entry
    gains_up = (dirn == "long") if on_under else (side == "buy")       # which way is profit for the watched price

    def lvl(v, unit, toward_profit):
        if v in (None, "") or float(v) <= 0:
            return None
        d = base * float(v) / 100 if unit == "pct" else float(v)
        up = toward_profit == gains_up
        return round(max(0.0, base + d if up else base - d), 2)

    return lvl(rule.get("sl"), rule.get("sl_unit"), False), lvl(rule.get("tgt"), rule.get("tgt_unit"), True)


def market_open(now: dt.datetime) -> bool:
    return now.weekday() < 5 and MKT_OPEN <= now.time() < MKT_CLOSE


def rule_text(r: dict) -> tuple[str, str]:
    """(condition, trade) in words, for the log and the terminal."""
    ops = {"cross_above": "crosses above", "cross_below": "crosses below", "above": "is above", "below": "is below"}
    if r["cond_type"] == "sma":
        cond = f"{r['tf']} close {ops[r['cond_op']]} {r['period']} SMA"
    else:
        cond = f"LTP {ops[r['cond_op']]} {float(r['level'] or 0):g}"
    if r["inst"] == "option":
        k = int(r.get("strike_ofs") or 0)
        exp = {"week": "current week", "next_week": "next week", "month": "current month"}[r["opt_expiry"]]
        what = f"{exp} ATM{'' if not k else f'{k:+d}'} {r['opt_right']} x{r['lots']} lot"
    elif r["inst"] == "future":
        what = f"{'current' if r['fut_expiry'] == 'month' else 'next'} month FUT x{r['lots']} lot"
    else:
        what = f"cash x{r['qty']} ({'intraday' if r.get('product') != 'cash' else 'delivery'})"
    return cond, f"{r['side'].upper()} {what}"


# ------------------------------------------------------------------ engine
class Engine:
    def __init__(self, svc, store, mode: str):
        self.svc, self.store, self.mode = svc, store, mode
        self._candles: dict[tuple, tuple[float, list]] = {}

    # -------------------------------------------------------------- prices
    def spot(self, code: str) -> float:
        return float(self.svc._cash(code)["ltp"])

    def quote(self, leg: dict) -> float:
        seg = leg["segment"]
        if seg == "cash":
            return self.spot(leg["code"])
        from service import iso_expiry, lower_keys, num
        rows = self.svc._call(lambda: self.svc.sdk.get_quotes(
            stock_code=leg["code"], exchange_code="NFO", expiry_date=iso_expiry(leg["expiry"]),
            product_type="futures" if seg == "future" else "options",
            right="others" if seg == "future" else leg["right"],
            strike_price="0" if seg == "future" else str(int(float(leg["strike"])))), f"quote {leg['label']}") or []
        for r in rows:
            r = lower_keys(r)
            if str(r.get("exchange_code", "NFO")).upper() == "NFO" and num(r.get("ltp")):
                return num(r.get("ltp"))
        raise RuntimeError(f"no price for {leg['label']}")

    def candles(self, code: str, tf: str, period: int) -> list[float]:
        """Closes of closed candles, oldest first; 15m / 30m are built from ICICI's 5-minute candles."""
        key = (code, tf)
        hit = self._candles.get(key)
        if hit and time.time() - hit[0] < 50:
            return hit[1]
        now = dt.datetime.now()
        if tf == "1d":
            days = int(period * 1.6) + 10
            rows = self._history(code, "1day", now - dt.timedelta(days=days), now)
            closes = [r["c"] for r in rows if r["t"].date() < now.date() or now.time() >= MKT_CLOSE]
        else:
            m = TF_MIN[tf]
            need_days = (period + 2) * m / 375                               # 375 trading minutes a day
            days = min(25, int(need_days * 1.5) + 4)
            rows = self._history(code, "5minute", now - dt.timedelta(days=days), now)
            closes = [b["c"] for b in bucket_candles(rows, m, now)]
        self._candles[key] = (time.time(), closes)
        return closes

    def _history(self, code: str, interval: str, frm: dt.datetime, to: dt.datetime) -> list[dict]:
        from service import lower_keys, num
        f = frm.strftime("%Y-%m-%dT00:00:00.000Z")
        t = to.strftime("%Y-%m-%dT23:59:59.000Z")
        rows = self.svc._call(lambda: self.svc.sdk.get_historical_data_v2(
            interval=interval, from_date=f, to_date=t, stock_code=code, exchange_code="NSE", product_type="cash"),
            f"{interval} candles {code}") or []
        out = []
        for r in rows:
            r = lower_keys(r)
            try:
                ts = dt.datetime.fromisoformat(str(r.get("datetime"))[:19].replace("T", " "))
            except ValueError:
                continue
            out.append({"t": ts, "o": num(r.get("open")), "h": num(r.get("high")), "l": num(r.get("low")), "c": num(r.get("close"))})
        out.sort(key=lambda x: x["t"])
        return out

    # -------------------------------------------------------------- conditions
    def check(self, rule: dict) -> tuple[bool | None, str]:
        if rule["cond_type"] == "sma":
            closes = self.candles(rule["sym"], rule["tf"], int(rule["period"]))
            return sma_signal(closes, int(rule["period"]), rule["cond_op"])
        ltp = self.spot(rule["sym"])
        hit, txt = price_signal(rule.get("last_px"), ltp, float(rule["level"]), rule["cond_op"])
        self.store.update_rule(rule["id"], last_px=ltp)
        return hit, txt

    # -------------------------------------------------------------- the instrument a rule trades
    def resolve(self, rule: dict) -> tuple[dict, float]:
        """(leg for terminal place_leg, its LTP now)."""
        code = rule["sym"].upper()
        st = self.svc.stock(code, refresh="cash")
        spot = float((st.get("cash") or {}).get("ltp") or 0)
        lot = int(st.get("lot") or 0)
        leg = {"code": code, "action": rule["side"], "order_type": "market", "price": 0}
        if rule["inst"] == "cash":
            leg.update(segment="cash", qty=int(rule.get("qty") or 1), product=rule.get("product") or "margin",
                       expiry="", strike=0, right="", lot=1)
            px = spot
        else:
            if not lot:
                raise RuntimeError(f"lot size of {code} unknown - set it on the terminal's Stock tab")
            qty = lot * int(rule.get("lots") or 1)
            if rule["inst"] == "future":
                futs = st.get("futures") or []
                i = 0 if rule.get("fut_expiry") != "next_month" else 1
                if len(futs) <= i:
                    raise RuntimeError(f"{code}: no {'next' if i else 'current'} month future")
                f = futs[i]
                leg.update(segment="future", qty=qty, expiry=f["expiry"], strike=0, right="others", product="", lot=lot)
                px = float(f.get("ltp") or 0)
            else:
                today = dt.date.today().isoformat()
                exps = [e for e in (st.get("expiries") or []) if e >= today]
                months = [f["expiry"] for f in st.get("futures") or [] if f["expiry"] >= today]
                pick = {"week": exps[:1], "next_week": exps[1:2], "month": months[:1]}[rule.get("opt_expiry") or "week"]
                if not pick:
                    raise RuntimeError(f"{code}: no {rule.get('opt_expiry')} expiry found")
                ch = self.svc.chain(code, pick[0], refresh=True)
                rows = [r for r in ch["rows"] if r.get("ce" if rule["opt_right"] == "CE" else "pe")]
                if not rows:
                    raise RuntimeError(f"{code} {pick[0]}: empty option chain")
                spot = float(ch.get("spot") or spot)
                i = min(range(len(rows)), key=lambda j: abs(rows[j]["strike"] - spot))
                i = max(0, min(len(rows) - 1, i + int(rule.get("strike_ofs") or 0)))
                row = rows[i]
                right = "call" if rule["opt_right"] == "CE" else "put"
                leg.update(segment="option", qty=qty, expiry=pick[0], strike=row["strike"], right=right, product="", lot=lot)
                px = float(row["ce" if right == "call" else "pe"].get("ltp") or 0)
        from service import leg_label
        leg["label"] = leg_label(leg)
        leg["spot"] = spot
        return leg, px

    # -------------------------------------------------------------- orders
    def _fill(self, leg: dict, oid: str, ltp: float) -> float:
        """Average fill price of a live market order (ICICI order detail), else the LTP."""
        if self.mode != "live" or str(oid).startswith("DRY"):
            return ltp
        exch = "NSE" if leg["segment"] == "cash" else "NFO"
        for _ in range(5):
            time.sleep(1)
            try:
                d = self.svc.order_detail(exch, oid)
            except Exception:  # noqa: BLE001
                continue
            st = str(d.get("status", "")).lower()
            if "reject" in st or "cancel" in st:
                raise RuntimeError(f"order {oid} {d.get('status')}: {d.get('cancellation_reason') or d.get('remarks') or ''}".strip())
            avg = float(d.get("average_price") or 0)
            if avg > 0:
                return avg
        return ltp

    def open_trade(self, rule: dict) -> int:
        leg, ltp = self.resolve(rule)
        if not ltp:
            raise RuntimeError(f"{leg['label']}: no price - not traded")
        oid = self.svc.place_leg(leg)
        fill = self._fill(leg, oid, ltp)
        dirn = direction(rule)
        sl, tgt = sltp_prices(rule, fill, leg["spot"], rule["side"], dirn)
        intraday = rule.get("carry") != "carry" and not (leg["segment"] == "cash" and leg.get("product") == "cash")
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tid = self.store.add_trade(rule_id=rule["id"], mode=self.mode, sym=leg["code"], label=leg["label"], leg=leg,
                                   direction=dirn, side=rule["side"], qty=leg["qty"], opened_at=now, entry_px=fill,
                                   entry_under=leg["spot"], order_in=str(oid), sltp_on=rule.get("sltp_on") or "instrument",
                                   sl_px=sl, tgt_px=tgt, carry="intraday" if intraday else "carry",
                                   last_px=fill, last_under=leg["spot"], last_at=now, status="open", pl=0)
        on = "underlying" if rule.get("sltp_on") == "underlying" else "premium" if leg["segment"] == "option" else "price"
        self.store.event(f"{'PAPER ' if self.mode != 'live' else ''}{rule['side'].upper()} {leg['label']} x{leg['qty']} @ {fill:g}"
                         f" (order {oid}) · SL {sl if sl is not None else '-'} / target {tgt if tgt is not None else '-'} on {on}",
                         "trade", rule["id"], tid)
        return tid

    def close_trade(self, t: dict, reason: str, px: float | None = None) -> None:
        leg = json.loads(t["leg"])
        if px is None:
            px = self.quote(leg)
        out = dict(leg, action="sell" if t["side"] == "buy" else "buy", order_type="market", price=0)
        oid = self.svc.place_leg(out)
        fill = self._fill(out, oid, px)
        sign = 1 if t["side"] == "buy" else -1
        pl = round(sign * (fill - float(t["entry_px"])) * int(t["qty"]), 2)
        self.store.update_trade(t["id"], status="closed", exit_px=fill, exit_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                exit_reason=reason, order_out=str(oid), last_px=fill, pl=pl)
        self.store.event(f"closed {t['label']} @ {fill:g} ({reason}) P&L {pl:+,.2f}", "trade", t["rule_id"], t["id"])

    # -------------------------------------------------------------- watch open trades: price, P&L, SL / target
    def watch(self) -> None:
        spots: dict[str, float] = {}
        for t in self.store.trades(open_only=True):
            leg = json.loads(t["leg"])
            try:
                px = self.quote(leg)
                if t["sltp_on"] == "underlying" or leg["segment"] != "cash":
                    spots.setdefault(t["sym"], self.spot(t["sym"]) if leg["segment"] != "cash" else px)
                under = spots.get(t["sym"], px)
            except Exception as e:  # noqa: BLE001
                self.store.event(f"{t['label']}: no price ({e})", "warn", t["rule_id"], t["id"])
                continue
            sign = 1 if t["side"] == "buy" else -1
            pl = round(sign * (px - float(t["entry_px"])) * int(t["qty"]), 2)
            self.store.update_trade(t["id"], last_px=px, last_under=under, pl=pl,
                                    last_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            watched = under if t["sltp_on"] == "underlying" else px
            up = (t["direction"] == "long") if t["sltp_on"] == "underlying" else (t["side"] == "buy")
            sl, tgt = t["sl_px"], t["tgt_px"]
            hit = None
            if sl is not None and (watched <= sl if up else watched >= sl):
                hit = f"stop loss {sl:g} hit ({watched:g})"
            elif tgt is not None and (watched >= tgt if up else watched <= tgt):
                hit = f"target {tgt:g} hit ({watched:g})"
            if hit:
                try:
                    self.close_trade(dict(t, pl=pl), hit, px)
                except Exception as e:  # noqa: BLE001
                    self.store.event(f"{t['label']}: exit failed - {e}", "error", t["rule_id"], t["id"])
