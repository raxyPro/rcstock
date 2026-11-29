"""
Event bot - watches your rules (symbol -> condition -> trade) and trades them: an auto-trader next to the terminal.

    python eventbot\\bot.py                     paper (real prices from ICICI, no orders)
    python eventbot\\bot.py --mode live --yes   REAL orders on ICICI
    python eventbot\\bot.py --demo              pretend market (no ICICI at all)
    start_eventbot.bat [--mode live --yes]     the same, from Explorer
    The terminal's Events tab starts / stops it and edits the rules; both share eventbot.db (see store.py).

Each loop (every 5 s): requests from the terminal (stop / kill all / close one trade), then
    every `check_min` minutes  armed rules are checked; a rule that fires opens its trade and switches itself off
                               (re-enable it in the terminal), unless max long / max short open trades is reached
    every `sltp_sec` seconds   open trades are priced; SL / target hits are closed at market
    always                     kill switch: day P&L of the bot's trades >= kill_profit or <= -kill_loss -> close
                               all its trades, no new entries until tomorrow; intraday trades closed at eod_time
Only Mon-Fri 09:15-15:30. ICICI login: today's libs login of the profile (libs\\login.bat ic-rax).
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import socket
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRADE = HERE.parent
for p in (TRADE / "terminal", TRADE, HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from store import Store  # noqa: E402
from engine import Engine, direction, market_open, rule_text  # noqa: E402

TICK = 5


def num(v, d=0.0) -> float:
    try:
        return float(v) if v not in (None, "") else d
    except ValueError:
        return d


class Bot:
    def __init__(self, mode: str, demo: bool, profile: str):
        self.mode, self.demo = mode, demo
        from service import Service
        self.svc = Service(demo=demo)
        st = self.svc.connect(profile)                       # today's libs login (NotLoggedIn if none); opens that account's data
        self.svc.acc_cfg["dry_run"] = mode != "live"         # in memory only - the terminal's own switch is not touched
        self.store = Store(path=self.svc.acc_dir / "eventbot.db", account=self.svc.account)   # this account's rules / trades
        self.engine = Engine(self.svc, self.store, mode)
        self.profile = st.get("profile") or self.svc.profile
        self.next_check = 0.0
        self.next_watch = 0.0
        self.day = dt.date.today().isoformat()
        self.killed = self.store.status().get("killed_day") == self.day
        self.eod_done = self.store.status().get("eod_day") == self.day

    # -------------------------------------------------------------- one loop
    def loop_once(self) -> None:
        now = dt.datetime.now()
        if now.date().isoformat() != self.day:                # a new day: kill switch and eod reset
            self.day, self.killed, self.eod_done = now.date().isoformat(), False, False
            self.store.set_status(killed_day="", eod_day="")
        s = self.store.settings()
        self._requests()
        if not market_open(now):
            self._beat("market closed - waiting" if now.weekday() < 5 else "weekend - waiting")
            return
        t = time.time()
        if t >= self.next_watch:
            self.next_watch = t + max(5, num(s["sltp_sec"], 30))
            self.engine.watch()
        self._kill_switch(s)
        self._eod(s, now)
        if t >= self.next_check or self.store.take("wake"):
            m = max(1, int(num(s["check_min"], 5)))
            nxt = (now.replace(second=0, microsecond=0) + dt.timedelta(minutes=m - now.minute % m)).timestamp() + 10
            self.next_check = nxt                               # on the minute grid (+10 s so the candle has closed)
            self._check_rules(s)
        self._beat(f"next check {dt.datetime.fromtimestamp(self.next_check):%H:%M:%S}"
                   + (" · KILLED for today" if self.killed else ""))

    def _beat(self, msg: str) -> None:
        real, opn = self.store.day_pl(self.day)
        self.store.set_status(pid=os.getpid(), host=socket.gethostname(), mode=self.mode, profile=self.profile,
                              demo=int(self.demo), beat=time.time(), beat_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                              message=msg, day_real=round(real, 2), day_open=round(opn, 2), running=1)

    # -------------------------------------------------------------- terminal requests
    def _requests(self) -> None:
        if self.store.take("kill"):
            self._close_all("kill all (from the terminal)")
            self.killed = True
            self.store.set_status(killed_day=self.day)
        for k, v in self.store.control().items():
            if k.startswith("close:"):
                self.store.take(k)
                t = self.store.trade(int(k.split(":")[1]))
                if t and t["status"] == "open":
                    try:
                        self.engine.close_trade(t, "closed from the terminal")
                    except Exception as e:  # noqa: BLE001
                        self.store.event(f"{t['label']}: close failed - {e}", "error", t["rule_id"], t["id"])
        if self.store.take("unkill"):
            self.killed = False
            self.store.set_status(killed_day="")
            self.store.event("kill switch reset - new entries allowed again")

    def _close_all(self, why: str) -> None:
        for t in self.store.trades(open_only=True):
            try:
                self.engine.close_trade(t, why)
            except Exception as e:  # noqa: BLE001
                self.store.event(f"{t['label']}: close failed - {e}", "error", t["rule_id"], t["id"])

    # -------------------------------------------------------------- kill switch / end of day
    def _kill_switch(self, s: dict) -> None:
        if self.killed:
            return
        real, opn = self.store.day_pl(self.day)
        total = real + opn
        prof, loss = num(s["kill_profit"]), num(s["kill_loss"])
        why = None
        if prof > 0 and total >= prof:
            why = f"day P&L {total:+,.0f} reached the profit limit {prof:,.0f}"
        elif loss > 0 and total <= -loss:
            why = f"day P&L {total:+,.0f} reached the loss limit -{loss:,.0f}"
        if why:
            self.store.event(f"KILL SWITCH: {why} - closing all bot trades, no new entries today", "warn")
            self._close_all("kill switch")
            self.killed = True
            self.store.set_status(killed_day=self.day)

    def _eod(self, s: dict, now: dt.datetime) -> None:
        if self.eod_done:
            return
        try:
            h, m = (int(x) for x in (s.get("eod_time") or "15:15").split(":"))
        except ValueError:
            h, m = 15, 15
        if now.time() >= dt.time(h, m):
            for t in self.store.trades(open_only=True):
                if t["carry"] == "intraday":
                    try:
                        self.engine.close_trade(t, f"intraday exit {h:02d}:{m:02d}")
                    except Exception as e:  # noqa: BLE001
                        self.store.event(f"{t['label']}: intraday exit failed - {e}", "error", t["rule_id"], t["id"])
            self.eod_done = True
            self.store.set_status(eod_day=self.day)

    # -------------------------------------------------------------- rules
    def _check_rules(self, s: dict) -> None:
        if self.killed:
            return
        eod = s.get("eod_time") or "15:15"
        late = dt.datetime.now().strftime("%H:%M") >= eod
        open_by_dir = {"long": 0, "short": 0}
        for t in self.store.trades(open_only=True):
            open_by_dir[t["direction"]] = open_by_dir.get(t["direction"], 0) + 1
        limits = {"long": int(num(s["max_long"], 1)), "short": int(num(s["max_short"], 1))}
        for r in self.store.rules():
            if not r["enabled"] or r["state"] != "armed":
                continue
            cond, what = rule_text(r)
            now_s = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                hit, info = self.engine.check(r)
            except Exception as e:  # noqa: BLE001
                self.store.update_rule(r["id"], last_check=now_s, last_info=f"error: {e}"[:300])
                self.store.event(f"rule {r['id']} {r['sym']}: check failed - {e}", "error", r["id"])
                continue
            self.store.update_rule(r["id"], last_check=now_s, last_info=info[:300])
            if not hit:
                continue
            d = direction(r)
            if r.get("carry") != "carry" and late:
                self.store.event(f"rule {r['id']} {r['sym']} {cond}: fired after {eod} - intraday trade not taken", "warn", r["id"])
                continue
            if open_by_dir[d] >= limits[d]:
                self.store.event(f"rule {r['id']} {r['sym']} {cond}: fired, but {open_by_dir[d]} {d} trade(s) already open "
                                 f"(max {limits[d]}) - not taken, rule stays armed", "warn", r["id"])
                continue
            self.store.event(f"rule {r['id']} {r['sym']}: {cond} - {info} -> {what}", "fire", r["id"])
            try:
                self.engine.open_trade(r)
                open_by_dir[d] += 1
                self.store.update_rule(r["id"], state="fired", fired_at=now_s)
            except Exception as e:  # noqa: BLE001
                self.store.event(f"rule {r['id']} {r['sym']}: trade failed - {e}", "error", r["id"])


def resolve_account(profile: str, demo: bool) -> str:
    """The account whose rules the bot runs: --profile, else IC_PROFILE / ic-rax (demo: 'demo')."""
    if demo:
        return "demo"
    try:
        from tdef import ic as icx
        return icx.profile(profile or None)
    except Exception:  # noqa: BLE001
        return profile or "ic-rax"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["paper", "live"], default="paper")
    ap.add_argument("--yes", action="store_true", help="confirm live mode without asking")
    ap.add_argument("--demo", action="store_true", help="pretend market, no ICICI")
    ap.add_argument("--profile", default="", help="libs profile (default IC_PROFILE / the terminal's last one)")
    ap.add_argument("--force", action="store_true", help="start even if another bot looks alive")
    ap.add_argument("--once", action="store_true", help="one check of every rule, then exit")
    a = ap.parse_args()
    if a.mode == "live" and not a.yes:
        if input("LIVE mode places REAL orders on ICICI. Type LIVE to go on: ").strip() != "LIVE":
            return 1
    account = resolve_account(a.profile, a.demo)
    store = Store(demo=a.demo, account=account)
    st = store.status()
    if not a.force and st.get("running") == "1" and time.time() - num(st.get("beat")) < 30 and str(st.get("pid")) != str(os.getpid()):
        print(f"another event bot is running (pid {st.get('pid')}) - stop it first, or use --force")
        return 1
    store.take("stop")
    try:
        bot = Bot(a.mode, a.demo, a.profile)
    except Exception as e:  # noqa: BLE001
        store.event(f"could not start: {e}", "error")
        store.set_status(running=0, message=f"could not start: {e}"[:300])
        print(f"could not start: {e}")
        return 1
    store = bot.store
    store.event(f"event bot started ({a.mode}{', demo' if a.demo else ''}, account {bot.profile}, pid {os.getpid()})")
    print(f"event bot running - {a.mode}{' (REAL ORDERS)' if a.mode == 'live' else ''} - Ctrl+C or Stop in the terminal to end")
    try:
        if a.once:
            bot._check_rules(store.settings())
            bot._beat("one check done")
        else:
            while not store.take("stop"):
                try:
                    bot.loop_once()
                except Exception as e:  # noqa: BLE001
                    store.event(f"loop error: {e}", "error")
                    traceback.print_exc()
                time.sleep(TICK)
    except KeyboardInterrupt:
        pass
    finally:
        store.set_status(running=0, message="stopped", stopped_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        store.event("event bot stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
