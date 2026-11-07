"""Price feeds (WebSocket push) and 1-minute history for the feed engine.

Live feeds call on_tick(feed_name, symbol, exchange_time, price, cum_volume) from their own thread.
  DhanFeed    - Dhan Live Market Feed v2 (paid Data API), Quote packets, binary little endian.
  ZerodhaFeed - Kite Ticker, full mode (paid Kite Connect).
  FakeFeed    - random prices on the engine clock, for testing.
History (1-minute candles for one day): dhan_history / zerodha_history / fake_history.
"""
import json
import logging
import random
import struct
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

LIBS = Path(__file__).resolve().parent.parent.parent / "libs"
if str(LIBS) not in sys.path:
    sys.path.insert(0, str(LIBS))

log = logging.getLogger("feed")
IST = timedelta(hours=5, minutes=30)

# --------------------------------------------------------------------------- Dhan binary packets
DHAN_URL = "wss://api-feed.dhan.co?version=2&token={token}&clientId={client}&authType=2"
SEGMENTS = {"IDX_I": 0, "NSE_EQ": 1, "NSE_FNO": 2, "NSE_CURRENCY": 3, "BSE_EQ": 4, "MCX_COMM": 5,
            "BSE_CURRENCY": 7, "BSE_FNO": 8}
SUB_QUOTE = 17
PACKET_SIZE = {1: 16, 2: 16, 4: 50, 5: 12, 6: 16, 7: 8, 8: 162, 50: 10}
FATAL = {806: "Data APIs not subscribed", 808: "authentication failed", 810: "client id invalid"}


def dhan_parse(msg):
    """Binary message -> list of ('tick', seg, sec_id, ltp, ltt, cum_vol) / ('disconnect', reason)."""
    out, i = [], 0
    while i + 8 <= len(msg):
        code, length, seg, sid = struct.unpack_from("<BHBI", msg, i)
        size = PACKET_SIZE.get(code) or length
        if not size or i + min(size, 16) > len(msg):
            break
        if code in (1, 2) and i + 16 <= len(msg):
            ltp, ltt = struct.unpack_from("<fI", msg, i + 8)
            out.append(("tick", seg, sid, ltp, ltt, None))
        elif code in (4, 8) and i + 26 <= len(msg):
            ltp, = struct.unpack_from("<f", msg, i + 8)
            ltt, = struct.unpack_from("<I", msg, i + 14)
            vol, = struct.unpack_from("<I", msg, i + 22)
            out.append(("tick", seg, sid, ltp, ltt, vol))
        elif code == 50 and i + 10 <= len(msg):
            out.append(("disconnect", struct.unpack_from("<H", msg, i + 8)[0]))
        i += size
    return out


def epoch_to_ist(ltt, now):
    """Dhan LTT is an epoch in seconds; take the reading (UTC epoch or IST-shifted epoch) closest to now."""
    if not ltt:
        return now
    as_ist = datetime.fromtimestamp(ltt, timezone.utc).replace(tzinfo=None)
    as_utc = as_ist + IST
    return as_utc if abs((as_utc - now).total_seconds()) <= abs((as_ist - now).total_seconds()) else as_ist


class Feed:
    name = "feed"

    def __init__(self, symbols, on_tick, clock):
        self.symbols = symbols
        self.on_tick = on_tick
        self.clock = clock
        self.connected = False
        self.error = None          # fatal problem - the feed will not come back today
        self.stopped = threading.Event()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run, name=self.name, daemon=True)
        self.thread.start()

    def stop(self):
        self.stopped.set()

    def state(self):
        return "error" if self.error else ("up" if self.connected else "down")


class DhanFeed(Feed):
    name = "dhan"

    def __init__(self, symbols, on_tick, clock, profile="dhan-rax"):
        super().__init__(symbols, on_tick, clock)
        import broker_cfg
        from srvDhan import SrvDhan
        self.profile = profile
        self.client_id = str(broker_cfg.get_profile(profile, "dhan").get("client_id", ""))
        d = SrvDhan(profile)
        self.inst, self.by_id = [], {}
        for s in symbols:
            seg, sid, _ = d.security_id(s)
            self.inst.append({"ExchangeSegment": seg, "SecurityId": str(sid)})
            self.by_id[(SEGMENTS[seg], int(sid))] = s
        self.ws = None

    def _token(self):
        import srvDhan
        tok, _ = srvDhan.current_token(self.profile)
        return tok

    def _run(self):
        import websocket
        wait = 2
        while not self.stopped.is_set():
            tok = self._token()
            if not tok:
                self.error = "no valid Dhan token (login.bat dhan-rax)"
                log.error("dhan: %s", self.error)
                return
            self.ws = websocket.WebSocketApp(DHAN_URL.format(token=tok, client=self.client_id),
                                             on_open=self._on_open, on_message=self._on_message,
                                             on_error=lambda ws, e: log.warning("dhan: socket error %s", e),
                                             on_close=self._on_close)
            self.ws.run_forever(ping_interval=0, skip_utf8_validation=True)
            self.connected = False
            if self.error or self.stopped.is_set():
                return
            log.info("dhan: reconnecting in %ss", wait)
            self.stopped.wait(wait)
            wait = min(wait * 2, 60)

    def _on_open(self, ws):
        for i in range(0, len(self.inst), 100):
            part = self.inst[i:i + 100]
            ws.send(json.dumps({"RequestCode": SUB_QUOTE, "InstrumentCount": len(part), "InstrumentList": part}))
        self.connected = True
        log.info("dhan: connected, %d instruments subscribed (quote)", len(self.inst))

    def _on_message(self, ws, msg):
        if not isinstance(msg, (bytes, bytearray)):
            return
        now = self.clock.now()
        for p in dhan_parse(msg):
            if p[0] == "disconnect":
                reason = p[1]
                log.warning("dhan: server disconnect code %s", reason)
                if reason in FATAL:
                    self.error = f"{reason} {FATAL[reason]}"
                ws.close()
                return
            _, seg, sid, ltp, ltt, vol = p
            sym = self.by_id.get((seg, sid))
            if sym:
                self.on_tick(self.name, sym, epoch_to_ist(ltt, now), round(ltp, 2), vol)

    def _on_close(self, ws, code, msg):
        self.connected = False
        log.info("dhan: closed (%s %s)", code, msg)

    def stop(self):
        super().stop()
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass


class ZerodhaFeed(Feed):
    name = "zerodha"

    def __init__(self, symbols, on_tick, clock, profile="zerodha-rax"):
        super().__init__(symbols, on_tick, clock)
        import broker_cfg
        import srvZerodha
        from srvZerodha import SrvZerodha
        tok, _ = srvZerodha.current_token(profile)
        if not tok:
            raise RuntimeError("no Kite session today (login.bat zerodha-rax)")
        self.api_key = broker_cfg.get_profile(profile, "zerodha")["api_key"]
        self.token = tok
        z = SrvZerodha(profile)
        self.by_tok = {z.instrument(s)["instrument_token"]: s for s in symbols}
        self.kws = None

    def _run(self):
        from kiteconnect import KiteTicker
        kws = KiteTicker(self.api_key, self.token, reconnect=True, reconnect_max_tries=300)
        self.kws = kws
        toks = list(self.by_tok)

        def on_connect(ws, resp):
            ws.subscribe(toks)
            ws.set_mode(ws.MODE_FULL, toks)
            self.connected = True
            log.info("zerodha: connected, %d instruments subscribed (full)", len(toks))

        def on_ticks(ws, ticks):
            now = self.clock.now()
            for t in ticks:
                sym = self.by_tok.get(t.get("instrument_token"))
                if not sym:
                    continue
                ts = t.get("exchange_timestamp") or t.get("last_trade_time") or now
                if getattr(ts, "tzinfo", None) is not None:
                    ts = ts.replace(tzinfo=None)
                self.on_tick(self.name, sym, ts, t.get("last_price"), t.get("volume_traded"))

        def on_close(ws, code, reason):
            self.connected = False
            log.info("zerodha: closed (%s %s)", code, reason)

        def on_error(ws, code, reason):
            self.connected = False
            log.warning("zerodha: error %s %s", code, reason)
            if code == 403:
                self.error = "Kite session expired (login.bat zerodha-rax)"

        kws.on_connect, kws.on_ticks, kws.on_close, kws.on_error = on_connect, on_ticks, on_close, on_error
        kws.on_reconnect = lambda ws, n: log.info("zerodha: reconnect attempt %s", n)
        kws.connect(threaded=True)

    def stop(self):
        super().stop()
        try:
            if self.kws:
                self.kws.close()
        except Exception:
            pass


class FakeFeed(Feed):
    """Random-walk ticks on the engine clock. down=[(start, end)] sim-time windows with no ticks (outage test)."""

    def __init__(self, name, symbols, on_tick, clock, seed=1, down=None):
        super().__init__(symbols, on_tick, clock)
        self.name = name
        self.rng = random.Random(seed)
        self.down = down or []
        self.price = {s: 1000.0 + 100 * i for i, s in enumerate(symbols)}
        self.cum = {s: 0 for s in symbols}

    def _run(self):
        self.connected = True
        while not self.stopped.is_set():
            now = self.clock.now()
            if any(a <= now < b for a, b in self.down):
                self.connected = False
            else:
                self.connected = True
                for s in self.rng.sample(self.symbols, max(1, len(self.symbols) // 3)):
                    p = self.price[s] = round(self.price[s] * (1 + self.rng.gauss(0, 0.0004)), 2)
                    is_index = s in ("NIFTY", "BANKNIFTY")
                    if not is_index:
                        self.cum[s] += self.rng.randint(1, 500)
                    self.on_tick(self.name, s, now, p, None if is_index else self.cum[s])
            time.sleep(0.02)


# --------------------------------------------------------------------------- 1-minute history
def _frame(df, dtcol):
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=["dt", "open", "high", "low", "close", "volume"])
    df = df.rename(columns={dtcol: "dt"})
    dt = pd.to_datetime(df["dt"])
    if getattr(dt.dt, "tz", None) is not None:
        dt = dt.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    df["dt"] = dt
    if "volume" not in df.columns:
        df["volume"] = 0
    return df[["dt", "open", "high", "low", "close", "volume"]].fillna({"volume": 0})


class DhanHistory:
    name = "dhan-hist"

    def __init__(self, profile="dhan-rax"):
        from srvDhan import SrvDhan
        self.d = SrvDhan(profile)

    def day(self, symbol, day):
        df = self.d.history(symbol, day.isoformat(), (day + timedelta(days=1)).isoformat(), interval=1)
        time.sleep(0.3)
        df = _frame(df, "dt")
        return df[df["dt"].dt.date == day]


class ZerodhaHistory:
    name = "zerodha-hist"

    def __init__(self, profile="zerodha-rax"):
        from srvZerodha import SrvZerodha
        self.z = SrvZerodha(profile)

    def day(self, symbol, day):
        df = self.z.history(symbol, f"{day} 09:15:00", f"{day} 15:30:00", interval="minute")
        time.sleep(0.35)
        return _frame(df, "date")


class FakeHistory:
    name = "fake-hist"

    def day(self, symbol, day, upto=None):
        rng = random.Random(hash((symbol, day.isoformat())) & 0xFFFFFFFF)
        t = datetime.combine(day, datetime.min.time()) + timedelta(hours=9, minutes=15)
        end = datetime.combine(day, datetime.min.time()) + timedelta(hours=15, minutes=30)
        rows, p = [], 1000.0
        while t < end:
            o = p
            p = round(p * (1 + rng.gauss(0, 0.001)), 2)
            rows.append((t, o, max(o, p) + 0.5, min(o, p) - 0.5, p,
                         0 if symbol in ("NIFTY", "BANKNIFTY") else rng.randint(1000, 9000)))
            t += timedelta(minutes=1)
        return pd.DataFrame(rows, columns=["dt", "open", "high", "low", "close", "volume"])
