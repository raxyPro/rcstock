"""feed.py - background engine: live broker ticks -> 1 / 5 / 15 / 30 / 60-minute candles in MySQL rcstock.

    feed run                    run today's session (09:14 connect, 15:30 close, then reconcile) - scheduled
    feed run --symbols NIFTY,RELIANCE --no-zerodha
    feed backfill [--date D]    load a day's 1-minute bars from the history API and build all timeframes
    feed reconcile [--date D]   compare a day's bars with the broker's 1-minute history and fix differences
    feed renew                  renew the Dhan token (24 h) - scheduled twice a day so it never expires
    feed status [--date D]      engine status + bar counts per timeframe
    feed init-db                create the tables (candle_intraday, feed_status)
    feed tasks                  create the Windows scheduled tasks (engine weekdays 09:00, renew 08:30 + 20:30)
    feed run --fake --speed 60 --start 09:10 --fake-down 10:00-10:03   simulated day for testing

Symbols: NIFTY, BANKNIFTY + current NIFTY 50 members (market index_membership, else market NIFTY50.csv).
Feeds: Dhan (primary) and Zerodha (backup) both connect; bars are taken from the active feed. A feed with no
tick for 30 s is dropped and the other takes over without a gap; the primary is used again after it has
been healthy for 2 minutes. Missing minutes after an outage, and the first partial minute after a late
start, are refilled from the history API; after 15:30 the whole day is checked against history.
"""
import argparse
import logging
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

import candles as C
import sources as S
from store import Store

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LOGS = HERE / "logs"
ENGINE = "feed"
INDICES = ["NIFTY", "BANKNIFTY"]
GRACE = timedelta(seconds=3)        # wait after a minute ends before closing its bar
STALE = timedelta(seconds=30)       # no tick for this long -> feed is not healthy
BACK_TO_PRIMARY = timedelta(minutes=2)
STATUS_EVERY = timedelta(seconds=15)
RENEW_CHECK = timedelta(minutes=30)
RENEW_BELOW = timedelta(hours=12)

log = logging.getLogger("feed")


# --------------------------------------------------------------------------- clocks
class RealClock:
    loop = 1.0

    def now(self):
        return datetime.now()

    def sleep(self, seconds):
        time.sleep(seconds)


class SimClock:
    """Simulated time: starts at `start` and runs `speed` times faster."""

    def __init__(self, start, speed):
        self.start, self.speed, self.t0 = start, speed, time.monotonic()
        self.loop = 0.25 * speed

    def now(self):
        return self.start + timedelta(seconds=(time.monotonic() - self.t0) * self.speed)

    def sleep(self, seconds):
        time.sleep(seconds / self.speed)


# --------------------------------------------------------------------------- helpers
def setup_logging(day):
    LOGS.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S")
    log.setLevel(logging.INFO)
    log.handlers.clear()
    for h in (logging.FileHandler(LOGS / f"feed_{day:%Y%m%d}.log", encoding="utf-8"), logging.StreamHandler()):
        h.setFormatter(fmt)
        log.addHandler(h)


def load_symbols(store, given=None):
    if given:
        return [s.strip().upper() for s in given.split(",") if s.strip()]
    syms = []
    try:
        rows = store.query("""SELECT s.symbol FROM index_membership m
                              JOIN index_master i ON i.index_id = m.index_id
                              JOIN security s ON s.security_id = m.security_id
                              WHERE i.code = 'NIFTY50' AND m.valid_to IS NULL AND s.sec_type = 'EQ'
                              ORDER BY s.symbol""")
        syms = [r[0] for r in rows]
    except Exception as e:
        log.info("NIFTY 50 list not in DB (%s) - using the CSV", e)
    if not syms:
        f = ROOT / "market" / "data" / "index_csv" / "NIFTY50.csv"
        if f.exists():
            syms = pd.read_csv(f)["symbol"].astype(str).str.strip().str.upper().tolist()
    if not syms:
        raise SystemExit("No NIFTY 50 symbol list found - pass --symbols")
    return INDICES + [s for s in syms if s not in INDICES]


def make_histories(args):
    if args.fake:
        return [S.FakeHistory()]
    out = []
    for name, cls, prof in (("dhan", S.DhanHistory, args.dhan_profile), ("zerodha", S.ZerodhaHistory, args.zerodha_profile)):
        if getattr(args, f"no_{name}", False):
            continue
        try:
            out.append(cls(prof))
        except Exception as e:
            log.warning("%s history not available: %s", name, e)
    return out


def history_day(histories, symbol, day):
    """1-minute DataFrame from the first history source that works -> (df, source name)."""
    for h in histories:
        try:
            df = h.day(symbol, day)
            if df is not None and len(df):
                return df, h.name
        except Exception as e:
            log.warning("%s: %s history failed: %s", symbol, h.name, e)
    return None, None


def rollup_rows(symbol, day_bars, buckets_by_tf=None, now=None):
    rows = []
    for tf in C.TIMEFRAMES[1:]:
        bks = None if buckets_by_tf is None else buckets_by_tf.get(tf)
        if bks is not None and not bks:
            continue
        for b, o, h, l, c, v, done in C.rollup(day_bars, tf, bks, now):
            rows.append((symbol, tf, b, o, h, l, c, v, done, "build"))
    return rows


def dhan_token_left(profile):
    import srvDhan
    tok, _ = srvDhan.current_token(profile)
    exp = srvDhan.token_expiry(tok) if tok else None
    return (exp - datetime.now()) if exp else None


def renew_dhan(profile):
    import login as libs_login
    return libs_login.login_dhan(profile, "renew")


# --------------------------------------------------------------------------- engine
class Engine:
    def __init__(self, args, store, clock, symbols):
        self.args, self.store, self.clock, self.symbols = args, store, clock, symbols
        self.day = clock.now().date()
        self.lock = threading.Lock()
        self.day1m = {}            # sym -> {minute: bar} written today
        self.pending = set()       # (sym, tf, bucket) written with complete=0
        self.histories = make_histories(args)
        self.feeds, self.builders, self.priority = {}, {}, []
        self.active = None
        self.healthy_since = {}
        self.outage_start = None
        self.repairs = []          # (from_minute, to_minute, due_time)
        self.written = 0
        self.by_source = {}
        self.started = clock.now()

    # ---- ticks from feed threads ----
    def on_tick(self, feed, sym, ts, price, vol):
        b = self.builders.get(feed)
        if b:
            b.tick(sym, ts, price, vol, received=self.clock.now())

    def base_fn(self, sym, minute):
        with self.lock:
            bars = self.day1m.get(sym)
            return sum(v[4] for m, v in bars.items() if m < minute) if bars else None

    # ---- feeds ----
    def start_feeds(self):
        a = self.args
        specs = []
        if a.fake:
            down = []
            if a.fake_down:
                t1, t2 = a.fake_down.split("-")
                down = [(datetime.combine(self.day, datetime.strptime(t1, "%H:%M").time()),
                         datetime.combine(self.day, datetime.strptime(t2, "%H:%M").time()))]
            specs = [("dhan", lambda: S.FakeFeed("dhan", self.symbols, self.on_tick, self.clock, 1, down)),
                     ("zerodha", lambda: S.FakeFeed("zerodha", self.symbols, self.on_tick, self.clock, 2))]
        else:
            if not a.no_dhan:
                specs.append(("dhan", lambda: S.DhanFeed(self.symbols, self.on_tick, self.clock, a.dhan_profile)))
            if not a.no_zerodha:
                specs.append(("zerodha", lambda: S.ZerodhaFeed(self.symbols, self.on_tick, self.clock,
                                                               a.zerodha_profile)))
        for name, make in specs:
            self.builders[name] = C.MinuteBuilder(name, self.base_fn)
            try:
                f = make()
                f.start()
                self.feeds[name] = f
                self.priority.append(name)
            except Exception as e:
                log.error("%s feed not started: %s", name, e)
        if not self.feeds:
            raise RuntimeError("no feed could start (check logins: login.bat dhan-rax / zerodha-rax)")
        log.info("feeds started: %s (priority order)", ", ".join(self.priority))

    def healthy(self, name, now):
        f, b = self.feeds[name], self.builders[name]
        if f.error or not f.connected:
            return False
        if b.last_tick_at is None:
            return now < C.session_open(self.day) + timedelta(minutes=1)   # just opened, give it a minute
        return now - b.last_tick_at <= STALE

    def pick_active(self, now):
        for n in self.priority:
            if self.healthy(n, now):
                self.healthy_since.setdefault(n, now)
            else:
                self.healthy_since.pop(n, None)
        new = self.active
        if new is None or new not in self.healthy_since:
            new = next((n for n in self.priority if n in self.healthy_since), None)
        else:
            for n in self.priority[:self.priority.index(new)]:          # higher-priority feed back?
                if n in self.healthy_since and now - self.healthy_since[n] >= BACK_TO_PRIMARY:
                    new = n
                    break
        if new != self.active:
            log.warning("active feed: %s -> %s", self.active, new)
            if new is None and now >= C.session_open(self.day):
                self.outage_start = now
            elif self.active is None and self.outage_start:
                self.repairs.append((C.minute_of(self.outage_start) - timedelta(minutes=1), C.minute_of(now),
                                     now + timedelta(seconds=90)))
                log.warning("outage %s-%s: history repair scheduled", f"{self.outage_start:%H:%M:%S}", f"{now:%H:%M:%S}")
                self.outage_start = None
            self.active = new

    # ---- writing bars ----
    def collect(self, upto, now):
        order = ([self.active] if self.active else []) + [n for n in self.priority if n != self.active]
        rows, touched = [], {}
        last_minute = upto - timedelta(minutes=1)
        for sym in self.symbols:
            with self.lock:
                have = self.day1m.setdefault(sym, {})
            for i, name in enumerate(order):
                for m, bar in sorted(self.builders[name].bars(sym).items()):
                    if m >= upto or m in have:
                        continue
                    if i > 0 and m >= last_minute:          # give the active feed its minute first
                        continue
                    with self.lock:
                        have[m] = bar
                    rows.append((sym, 1, m) + bar + (1, name))
                    self.by_source[name] = self.by_source.get(name, 0) + 1
                    for tf in C.TIMEFRAMES[1:]:
                        touched.setdefault(sym, {}).setdefault(tf, set()).add(C.bucket_of(m, tf))
        for key in list(self.pending):                      # buckets that have ended since last written
            sym, tf, b = key
            if now >= C.bucket_end(b, tf):
                touched.setdefault(sym, {}).setdefault(tf, set()).add(b)
        for sym, by_tf in touched.items():
            rr = rollup_rows(sym, self.day1m[sym], by_tf, now)
            for r in rr:
                (self.pending.discard if r[8] else self.pending.add)((sym, r[1], r[2]))
            rows += rr
        if rows:
            self.store.upsert(rows)
            self.written += sum(1 for r in rows if r[1] == 1)
        return rows

    def load_history(self, upto, start=None, overwrite=False, label="backfill"):
        """1-minute history for today [start, upto) -> DB (+ rollups). overwrite=False keeps existing bars."""
        n_fixed = 0
        for sym in self.symbols:
            df, src = history_day(self.histories, sym, self.day)
            if df is None:
                continue
            rows = []
            with self.lock:
                have = self.day1m.setdefault(sym, {})
                for r in df.itertuples(index=False):
                    m = r.dt.to_pydatetime()
                    if m >= upto or (start and m < start) or not C.in_session(m):
                        continue
                    bar = (float(r.open), float(r.high), float(r.low), float(r.close), int(r.volume))
                    if m in have and (not overwrite or have[m] == bar):
                        continue
                    have[m] = bar
                    rows.append((sym, 1, m) + bar + (1, src))
            if rows:
                n_fixed += len(rows)
                rows += rollup_rows(sym, self.day1m[sym], None, self.clock.now())
                self.store.upsert(rows)
        log.info("%s: %d one-minute bars written from history", label, n_fixed)
        return n_fixed

    def run_repairs(self, now):
        for rep in [r for r in self.repairs if now >= r[2]]:
            self.repairs.remove(rep)
            self.load_history(rep[1] + timedelta(minutes=1), start=rep[0], overwrite=True,
                              label=f"repair {rep[0]:%H:%M}-{rep[1]:%H:%M}")

    def status(self, state, msg=None):
        feeds = " ".join(f"{n}={self.feeds[n].state() if n in self.feeds else 'off'}"
                         f"({self.builders[n].ticks} ticks, {self.by_source.get(n, 0)} bars)"
                         for n in self.builders)
        last_tick = max((b.last_tick_at for b in self.builders.values() if b.last_tick_at), default=None)
        last_bar = max((max(v) for v in self.day1m.values() if v), default=None)
        self.store.status(ENGINE, status=state, source=self.active, feeds=feeds[:255], last_tick=last_tick,
                          last_bar=last_bar, bars_today=sum(len(v) for v in self.day1m.values()),
                          message=(msg or "")[:500], started_at=self.started)

    # ---- main loop ----
    def run(self):
        a, clk = self.args, self.clock
        open_, close = C.session_open(self.day), C.session_close(self.day)
        now = clk.now()
        log.info("feed engine %s: %d symbols, day %s", "SIMULATION" if a.fake else "LIVE", len(self.symbols), self.day)
        self.status("starting")
        with self.lock:
            self.day1m = self.store.day_1m(self.day, self.symbols)
        if now >= close + GRACE:
            log.info("market closed for today - running the end-of-day check only")
            self.reconcile()
            self.status("stopped", "started after close: reconcile only")
            return 0
        if now > open_ + timedelta(minutes=1):
            self.load_history(C.minute_of(now), label="late-start backfill")
            self.repairs.append((C.minute_of(now) - timedelta(minutes=1), C.minute_of(now) + timedelta(minutes=1),
                                 now + timedelta(minutes=3)))
        while clk.now() < open_ - timedelta(minutes=1):
            self.status("waiting", f"connects at {open_ - timedelta(minutes=1):%H:%M}")
            clk.sleep(min(30.0, max(1.0, (open_ - timedelta(minutes=1) - clk.now()).total_seconds())))
        self.start_feeds()
        next_status, next_renew = clk.now(), clk.now()
        while True:
            now = clk.now()
            if now >= close + GRACE:
                break
            upto = C.minute_of(now - GRACE)
            for b in self.builders.values():
                b.flush(upto)
            self.pick_active(now)
            self.collect(upto, now)
            self.run_repairs(now)
            if not a.fake and now >= open_ + timedelta(minutes=30) and not any(b.ticks for b in self.builders.values()):
                log.warning("no ticks by %s - market holiday? stopping", f"{now:%H:%M}")
                self.status("holiday", "no ticks in the first 30 minutes")
                self.stop_feeds()
                return 0
            if now >= next_status:
                self.status("running")
                next_status = now + STATUS_EVERY
            if not a.fake and "dhan" in self.feeds and now >= next_renew:
                next_renew = now + RENEW_CHECK
                left = dhan_token_left(a.dhan_profile)
                if left is not None and left < RENEW_BELOW:
                    log.info("Dhan token expires in %s - renewing", left)
                    renew_dhan(a.dhan_profile)
            clk.sleep(clk.loop)
        for b in self.builders.values():
            b.flush(close)
        self.collect(close, close + GRACE)
        self.stop_feeds()
        log.info("session closed: %d one-minute bars written live (%s)", self.written,
                 ", ".join(f"{k}={v}" for k, v in self.by_source.items()))
        if not a.no_reconcile:
            self.reconcile()
        self.status("stopped", f"{self.written} live 1m bars; {sum(len(v) for v in self.day1m.values())} total")
        return 0

    def stop_feeds(self):
        for f in self.feeds.values():
            f.stop()

    def reconcile(self):
        """Compare today's 1-minute bars with the broker history, replace differences, rebuild all timeframes."""
        fixed, missing, total = 0, 0, 0
        for sym in self.symbols:
            df, src = history_day(self.histories, sym, self.day)
            if df is None:
                log.warning("reconcile %s: no history", sym)
                continue
            with self.lock:
                have = self.day1m.setdefault(sym, {})
                rows = []
                for r in df.itertuples(index=False):
                    m = r.dt.to_pydatetime()
                    if not C.in_session(m):
                        continue
                    total += 1
                    bar = (float(r.open), float(r.high), float(r.low), float(r.close), int(r.volume))
                    old = have.get(m)
                    if old is None:
                        missing += 1
                    elif all(abs(x - y) < 0.051 for x, y in zip(old[:4], bar[:4])) and \
                            abs(old[4] - bar[4]) <= max(5, 0.02 * bar[4]):
                        continue
                    else:
                        fixed += 1
                    have[m] = bar
                    rows.append((sym, 1, m) + bar + (1, src))
                rows += rollup_rows(sym, have, None, None)
            self.store.upsert(rows)
        log.info("reconcile %s: %d history bars, %d fixed, %d added (missing live)", self.day, total, fixed, missing)
        return fixed, missing


# --------------------------------------------------------------------------- commands
def cmd_status(store, day):
    for r in store.status_rows():
        print(f"{r[0]}: {r[1]}  active={r[2]}  last tick {r[4]}  last bar {r[5]}  1m bars {r[6]}  "
              f"(updated {r[9]})\n  feeds: {r[3]}\n  {r[7] or ''}")
    print(f"\nBars on {day}:  tf  symbols  bars  first  last  building")
    for tf, ns, n, first, last, building in store.summary(day):
        print(f"  {tf:>3}m  {ns:>4}  {n:>6}  {first:%H:%M}  {last:%H:%M}  {int(building or 0)}")


def cmd_tasks():
    bat = HERE / "feed.bat"
    tasks = [
        ["schtasks", "/Create", "/F", "/TN", r"rcstock\FeedEngine", "/SC", "WEEKLY", "/D", "MON,TUE,WED,THU,FRI",
         "/ST", "09:00", "/TR", f'"{bat}" run'],
        ["schtasks", "/Create", "/F", "/TN", r"rcstock\FeedRenewAM", "/SC", "DAILY", "/ST", "08:30",
         "/TR", f'"{bat}" renew'],
        ["schtasks", "/Create", "/F", "/TN", r"rcstock\FeedRenewPM", "/SC", "DAILY", "/ST", "20:30",
         "/TR", f'"{bat}" renew'],
    ]
    for t in tasks:
        print(" ".join(t))
        subprocess.run(t, check=False)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Live candle engine (Dhan + Zerodha ticks -> MySQL rcstock)")
    ap.add_argument("command", choices=["run", "backfill", "reconcile", "renew", "status", "init-db", "tasks"])
    ap.add_argument("--symbols", help="comma separated (default NIFTY, BANKNIFTY + NIFTY 50)")
    ap.add_argument("--date", help="YYYY-MM-DD for backfill / reconcile / status (default today)")
    ap.add_argument("--no-dhan", action="store_true")
    ap.add_argument("--no-zerodha", action="store_true")
    ap.add_argument("--no-reconcile", action="store_true", help="skip the end-of-day history check")
    ap.add_argument("--force", action="store_true", help="run on a weekend too")
    ap.add_argument("--dhan-profile", default="dhan-rax")
    ap.add_argument("--zerodha-profile", default="zerodha-rax")
    ap.add_argument("--fake", action="store_true", help="simulated feeds and history (testing)")
    ap.add_argument("--speed", type=float, default=60, help="--fake: simulated seconds per real second")
    ap.add_argument("--start", default="09:10", help="--fake: simulated start time HH:MM")
    ap.add_argument("--fake-down", help="--fake: Dhan outage window HH:MM-HH:MM")
    a = ap.parse_args(argv)

    if a.fake:
        clock = SimClock(datetime.combine(date.today(), datetime.strptime(a.start, "%H:%M").time()), a.speed)
    else:
        clock = RealClock()
    day = date.fromisoformat(a.date) if a.date else clock.now().date()
    setup_logging(day)
    if a.command == "renew":
        return 0 if renew_dhan(a.dhan_profile) else 2
    store = Store()
    store.init()
    if a.command == "init-db":
        print("tables ready: candle_intraday, feed_status")
        return 0
    if a.command == "status":
        cmd_status(store, day)
        return 0
    if a.command == "tasks":
        cmd_tasks()
        return 0
    if a.command == "run" and day.weekday() >= 5 and not a.force:
        log.info("weekend - nothing to do (use --force to run anyway)")
        return 0

    symbols = load_symbols(store, a.symbols)
    eng = Engine(a, store, clock, symbols)
    eng.day = day
    if a.command == "backfill":
        with eng.lock:
            eng.day1m = store.day_1m(day, symbols)
        eng.load_history(C.session_close(day), overwrite=True, label=f"backfill {day}")
        return 0
    if a.command == "reconcile":
        with eng.lock:
            eng.day1m = store.day_1m(day, symbols)
        eng.reconcile()
        return 0
    try:
        return eng.run()
    except KeyboardInterrupt:
        log.info("stopped by user")
        eng.stop_feeds()
        eng.status("stopped", "stopped by user")
        return 0
    except Exception as e:
        log.exception("engine failed: %s", e)
        try:
            eng.stop_feeds()
            eng.status("error", str(e))
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
