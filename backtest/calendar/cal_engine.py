"""
Daily engine for the calendar-spread backtest.

Each trading day (EOD, settlement prices):
  1. context      near / far monthly expiries, futures prices, ATM, strike step, RV, lot
  2. IV history   ATM near + far IV (avg of CE and PE), far-IV rank / percentile over the trailing window
  3. manage       mark open calendars; exits in order: time, stop, target, move
  4. candidates   ATM +/-2 strikes x CE/PE: IVs, the 6 entry rules, score
  5. replace      roll an open calendar into a better candidate of the same type when the score gain
                  beats the switching hurdle (after MIN_HOLD_DAYS)
  6. enter        best passing candidate per type if score >= MIN_SCORE and the slot is free

Fills are at the day's settlement price with SLIPPAGE rupees per unit against us;
charges per order come from trade\\backtest\\costs.py.
"""
from __future__ import annotations

import datetime as dt
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import black76 as b76
from cal_config import CalConfig
from cal_data import Market

TRADE = Path(__file__).resolve().parents[2] / "trade"   # rcstock\trade: backtest\costs.py
if str(TRADE) not in sys.path:
    sys.path.append(str(TRADE))
from backtest.costs import DEFAULT_CHARGES, fill_charges  # noqa: E402

NAN = float("nan")


def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


@dataclass
class Position:
    pid: int
    typ: str
    strike: float
    near_exp: dt.date
    far_exp: dt.date
    qty: int
    lots: int
    entry_date: dt.date
    near_in: float          # sell fill
    far_in: float           # buy fill
    entry_costs: float
    entry_score: float
    entry_info: dict
    debit: float = 0.0      # far_in - near_in, per unit
    near_px: float = NAN    # last mark
    far_px: float = NAN
    days_held: int = 0
    max_pnl_pct: float = -1e9
    min_pnl_pct: float = 1e9

    def __post_init__(self):
        self.debit = self.far_in - self.near_in
        self.near_px, self.far_px = self.near_in, self.far_in

    @property
    def value(self) -> float:
        return self.far_px - self.near_px

    @property
    def pnl_unit(self) -> float:
        return self.value - self.debit

    @property
    def pnl_pct(self) -> float:
        return 100 * self.pnl_unit / self.debit if self.debit else 0.0


@dataclass
class Result:
    trades: list = field(default_factory=list)
    daily: list = field(default_factory=list)
    ivhist: list = field(default_factory=list)
    candidates: list = field(default_factory=list)
    log: list = field(default_factory=list)


class CalendarBacktest:
    def __init__(self, mkt: Market, cfg: CalConfig, log=print):
        self.m, self.c, self.say = mkt, cfg, log
        self.rates = {**DEFAULT_CHARGES, **(cfg.CHARGES or {})}
        self.events = cfg.event_dates()
        self.open: list[Position] = []
        self.res = Result()
        self.realised = 0.0
        self._pid = 0
        self._und_hist: list[float] = []
        self._far_iv_hist: list[float] = []
        self._near_iv_hist: list[float] = []

    # ================================================================ helpers
    def costs(self, side: str, price: float, qty: int) -> float:
        return fill_charges(side, max(price, 0.0), qty, self.rates)

    def note(self, d, msg):
        self.res.log.append(f"{d} {msg}")

    def _iv(self, d, e, k, t, F):
        o = self.m.option(d, e, k, t)
        if not o:
            return NAN, None
        T = max((e - d).days, 0.5) / 365
        return b76.implied_vol(o[0], F, k, T, self.c.RATE, t), o

    def _event_near(self, d) -> str | None:
        for ed, name in self.events:
            if -self.c.EVENT_DAYS_AFTER <= (ed - d).days <= self.c.EVENT_DAYS_BEFORE:
                return f"{name} {ed}"
        return None

    @staticmethod
    def _rank(hist: list[float], x: float, n: int):
        h = [v for v in hist[-n:] if _ok(v)]
        if not h or not _ok(x):
            return NAN, NAN, len(h)
        lo, hi = min(h), max(h)
        rank = 50.0 if hi - lo < 1e-9 else 100 * (x - lo) / (hi - lo)
        pctl = 100 * sum(v < x for v in h) / len(h)
        return rank, pctl, len(h)

    # ================================================================ day context
    def context(self, d):
        und = self.m.underlying.get(d)
        if und and getattr(self, "_und_day", None) != d:
            self._und_hist.append(und)
            self._und_day = d
        exps = self.m.fut_exps.get(d, [])
        if len(exps) <= self.c.MONTH_OFFSET:
            return None
        ne, fe = exps[0], exps[self.c.MONTH_OFFSET]
        Fn, Ff = self.m.fut.get((d, ne)), self.m.fut.get((d, fe))
        if not (Fn and Ff):
            return None
        step = self.c.STRIKE_STEP or self.m.strike_step(d, ne, Fn)
        atm = round(Fn / step) * step
        rv = b76.realised_vol(self._und_hist, self.c.RV_DAYS)
        return dict(d=d, ne=ne, fe=fe, Fn=Fn, Ff=Ff, Ff_iv=Ff if self.c.IV_FORWARD == "own" else Fn,
                    step=step, atm=atm, rv=rv, und=und, lot=self.m.lot_size(d),
                    dte_n=(ne - d).days, dte_f=(fe - d).days)

    def iv_history(self, x):
        d = x["d"]
        n_ivs, f_ivs = [], []
        for t in ("CE", "PE"):
            n_ivs.append(self._iv(d, x["ne"], x["atm"], t, x["Fn"])[0])
            f_ivs.append(self._iv(d, x["fe"], x["atm"], t, x["Ff_iv"])[0])
        ivn = float(np.nanmean(n_ivs)) if any(_ok(v) for v in n_ivs) else NAN
        ivf = float(np.nanmean(f_ivs)) if any(_ok(v) for v in f_ivs) else NAN
        self._near_iv_hist.append(ivn)
        self._far_iv_hist.append(ivf)
        n = self.c.IV_RANK_DAYS
        f_rank, f_pctl, f_obs = self._rank(self._far_iv_hist, ivf, n)
        n_rank, n_pctl, _ = self._rank(self._near_iv_hist, ivn, n)
        x.update(atm_iv_near=ivn, atm_iv_far=ivf, far_rank=f_rank, far_pctl=f_pctl, iv_obs=f_obs,
                 near_rank=n_rank, near_pctl=n_pctl)
        self.res.ivhist.append({
            "date": d, "symbol": self.c.SYMBOL, "underlying": x["und"], "fut_near": x["Fn"], "fut_far": x["Ff"],
            "near_expiry": x["ne"], "far_expiry": x["fe"], "atm": x["atm"], "strike_step": x["step"],
            "iv_near_atm": ivn, "iv_far_atm": ivf, "term_spread": ivn - ivf if _ok(ivn) and _ok(ivf) else NAN,
            "rv": x["rv"], "iv_near_rank": n_rank, "iv_near_pctl": n_pctl,
            "iv_far_rank": f_rank, "iv_far_pctl": f_pctl, "iv_obs": f_obs})

    # ================================================================ scoring
    def flat_capture(self, d, x, k, t, ivn, ivf, near_px, far_px, value_now, qty, exit_d, entering: bool):
        """Expected P&L per unit if F and IVs stay unchanged until the planned exit, after costs + slippage."""
        ne, fe = (x["ne"], x["fe"]) if entering else exit_d[1:]
        exit_day = exit_d[0]
        H = max((exit_day - d).days, 0)
        Tn = max((ne - d).days - H, 0.5) / 365
        Tf = max((fe - d).days - H, 0.5) / 365
        Fn = x["Fn"]
        Ff = x["Ff_iv"]
        v_exit = b76.price(Ff, k, Tf, self.c.RATE, ivf, t) - b76.price(Fn, k, Tn, self.c.RATE, ivn, t)
        s = self.c.SLIPPAGE
        exit_cost = (self.costs("buy", near_px + s, qty) + self.costs("sell", far_px - s, qty)) / qty
        cap = v_exit - 2 * s - exit_cost - value_now
        if entering:
            cap -= (self.costs("sell", near_px - s, qty) + self.costs("buy", far_px + s, qty)) / qty
        return cap, v_exit, H

    def edge(self, ivn, ivf, rv):
        term = (ivn - ivf) / ivf if _ok(ivf) and ivf > 0 else 0.0
        rvx = (ivn - rv) / rv if _ok(rv) and rv > 0 else 0.0
        return self.c.W_TERM * term + self.c.W_RV * rvx, term, rvx

    # ================================================================ candidates
    def candidates(self, x) -> list[dict]:
        c, d = self.c, x["d"]
        qty = x["lot"] * c.LOTS
        exit_day = self.m.exit_date(x["ne"], c.TIME_EXIT_DAYS)
        event = self._event_near(d)
        out = []
        for i in range(-c.STRIKES_EACH_SIDE, c.STRIKES_EACH_SIDE + 1):
            k = x["atm"] + i * x["step"]
            for t in c.TYPES:
                ivn, on = self._iv(d, x["ne"], k, t, x["Fn"])
                ivf, of = self._iv(d, x["fe"], k, t, x["Ff_iv"])
                row = {"date": d, "type": t, "strike": k, "offset": i, "near_expiry": x["ne"],
                       "far_expiry": x["fe"], "near_dte": x["dte_n"], "fut_near": x["Fn"],
                       "near_px": on[0] if on else NAN, "far_px": of[0] if of else NAN,
                       "near_oi": on[1] if on else 0, "far_oi": of[1] if of else 0,
                       "near_vol": on[2] if on else 0, "far_vol": of[2] if of else 0,
                       "iv_near": ivn, "iv_far": ivf, "rv": x["rv"], "far_iv_rank": x["far_rank"],
                       "far_iv_pctl": x["far_pctl"], "iv_obs": x["iv_obs"], "event": event or ""}
                if not (on and of):
                    row.update(ok=False, fail="missing leg", score=NAN)
                    out.append(row)
                    continue
                debit = of[0] - on[0]
                fails = []
                if not (debit >= c.MIN_DEBIT):
                    fails.append("debit")
                # 1 term structure
                r1 = _ok(ivn) and _ok(ivf) and ivn >= ivf
                # 2 far IV in bottom half of trailing range
                meas = x["far_rank"] if c.FAR_IV_MEASURE == "rank" else x["far_pctl"]
                r2 = x["iv_obs"] >= c.IV_RANK_MIN_OBS and _ok(meas) and meas <= c.FAR_IV_RANK_MAX
                # 3 near IV above realised
                r3 = _ok(ivn) and _ok(x["rv"]) and ivn > x["rv"]
                # 4 DTE window
                r4 = c.MIN_NEAR_DTE <= x["dte_n"] <= c.MAX_NEAR_DTE
                # 5 liquidity
                r5 = (on[1] >= c.MIN_OI_NEAR and of[1] >= c.MIN_OI_FAR
                      and on[2] >= c.MIN_VOL_NEAR and of[2] >= c.MIN_VOL_FAR)
                # 6 events
                r6 = event is None
                for flag, name in ((r1, "1 term"), (r2, "2 far IV rank"), (r3, "3 IV<=RV"),
                                   (r4, "4 DTE"), (r5, "5 liquidity"), (r6, "6 event")):
                    if not flag:
                        fails.append(name)
                score = NAN
                if _ok(ivn) and _ok(ivf) and debit > 0:
                    s = c.SLIPPAGE
                    debit_fill = (of[0] + s) - (on[0] - s)
                    cap, v_exit, H = self.flat_capture(d, x, k, t, ivn, ivf, on[0], of[0], debit_fill, qty,
                                                       (exit_day,), entering=True)
                    e, term, rvx = self.edge(ivn, ivf, x["rv"])
                    base = cap / debit_fill if debit_fill > 0 else NAN
                    score = base + e
                    row.update(debit=debit, debit_fill=debit_fill, exp_capture=cap, base_score=base,
                               term_edge=term, rv_edge=rvx, hold_days=H)
                if _ok(score) and score < c.MIN_SCORE:
                    fails.append("score")
                if not _ok(score):
                    fails.append("no score")
                row.update(r1=r1, r2=r2, r3=r3, r4=r4, r5=r5, r6=r6, score=score,
                           ok=not fails, fail=", ".join(fails))
                out.append(row)
        self.res.candidates.extend(out)
        return out

    # ================================================================ open / close
    def enter(self, x, cand, reason="entry"):
        c, d = self.c, x["d"]
        lot = x["lot"]
        qty = lot * c.LOTS
        s = c.SLIPPAGE
        near_in, far_in = cand["near_px"] - s, cand["far_px"] + s
        costs = self.costs("sell", near_in, qty) + self.costs("buy", far_in, qty)
        self._pid += 1
        p = Position(self._pid, cand["type"], cand["strike"], cand["near_expiry"], cand["far_expiry"], qty,
                     c.LOTS, d, near_in, far_in, costs, cand["score"],
                     {k: cand.get(k) for k in ("iv_near", "iv_far", "rv", "far_iv_rank", "near_dte",
                                                "fut_near", "base_score", "term_edge", "rv_edge")})
        p.near_px, p.far_px = cand["near_px"], cand["far_px"]
        self.open.append(p)
        self.note(d, f"OPEN #{p.pid} {reason} {p.typ} {p.strike:.0f} sell {p.near_exp} @{near_in:.2f} "
                     f"buy {p.far_exp} @{far_in:.2f} debit {p.debit:.2f} score {p.entry_score:.2f}")
        return p

    def close(self, x, p: Position, reason: str):
        d, s = x["d"], self.c.SLIPPAGE
        near_out, far_out = p.near_px + s, p.far_px - s
        exit_costs = self.costs("buy", near_out, p.qty) + self.costs("sell", far_out, p.qty)
        gross = ((far_out - near_out) - p.debit) * p.qty
        net = gross - p.entry_costs - exit_costs
        self.realised += net
        self.open.remove(p)
        tr = {"id": p.pid, "symbol": self.c.SYMBOL, "type": p.typ, "strike": p.strike,
              "near_expiry": p.near_exp, "far_expiry": p.far_exp, "lots": p.lots, "qty": p.qty,
              "entry_date": p.entry_date, "exit_date": d, "days": p.days_held,
              "entry_near": round(p.near_in, 2), "entry_far": round(p.far_in, 2), "debit": round(p.debit, 2),
              "exit_near": round(near_out, 2), "exit_far": round(far_out, 2),
              "exit_value": round(far_out - near_out, 2),
              "fut_entry": p.entry_info.get("fut_near"), "fut_exit": x["Fn"],
              "pnl_pct_debit": round(100 * ((far_out - near_out) - p.debit) / p.debit, 2) if p.debit else NAN,
              "gross_pnl": round(gross, 2), "costs": round(p.entry_costs + exit_costs, 2), "net_pnl": round(net, 2),
              "max_pnl_pct": round(p.max_pnl_pct, 1), "min_pnl_pct": round(p.min_pnl_pct, 1),
              "exit_reason": reason, "entry_score": round(p.entry_score, 3)}
        tr.update({f"entry_{k}": (round(v, 4) if isinstance(v, float) else v) for k, v in p.entry_info.items()
                   if k != "fut_near"})
        self.res.trades.append(tr)
        self.note(d, f"CLOSE #{p.pid} {reason} {p.typ} {p.strike:.0f} value {far_out - near_out:.2f} "
                     f"vs debit {p.debit:.2f} net Rs {net:,.0f}")

    # ================================================================ manage
    def mark(self, x, p: Position) -> bool:
        d = x["d"]
        on, of = self.m.option(d, p.near_exp, p.strike, p.typ), self.m.option(d, p.far_exp, p.strike, p.typ)
        fresh = bool(on and of)
        if on:
            p.near_px = on[0]
        if of:
            p.far_px = of[0]
        if not fresh:
            self.note(d, f"#{p.pid} missing price ({'near' if not on else 'far'}) - last mark kept")
        return fresh

    def manage(self, x) -> set:
        c, d = self.c, x["d"]
        moved_types = set()
        for p in list(self.open):
            if d <= p.entry_date:
                continue
            p.days_held += 1
            fresh = self.mark(x, p)
            pct = p.pnl_pct
            p.max_pnl_pct, p.min_pnl_pct = max(p.max_pnl_pct, pct), min(p.min_pnl_pct, pct)
            left = self.m.trading_days_between(d, p.near_exp)
            if left <= c.TIME_EXIT_DAYS or d >= p.near_exp:
                self.close(x, p, "time")
            elif not fresh:
                continue
            elif pct <= -c.STOP_PCT:
                self.close(x, p, "stop")
            elif pct >= c.TARGET_PCT:
                self.close(x, p, "target")
            elif abs(x["Fn"] - (p.entry_info["fut_near"] if c.MOVE_BASIS == "entry" else p.strike)) \
                    > c.MOVE_STRIKES * x["step"]:
                self.close(x, p, "move")
                moved_types.add(p.typ)
        return moved_types

    def holding_score(self, x, p: Position) -> float:
        """Score of keeping p from today: remaining flat-market capture / current value + IV edge."""
        d = x["d"]
        Fn = self.m.fut.get((d, p.near_exp)) or x["Fn"]
        Ff = self.m.fut.get((d, p.far_exp)) or x["Ff"]
        if self.c.IV_FORWARD != "own":
            Ff = Fn
        Tn = max((p.near_exp - d).days, 0.5) / 365
        Tf = max((p.far_exp - d).days, 0.5) / 365
        ivn = b76.implied_vol(p.near_px, Fn, p.strike, Tn, self.c.RATE, p.typ)
        ivf = b76.implied_vol(p.far_px, Ff, p.strike, Tf, self.c.RATE, p.typ)
        if not (_ok(ivn) and _ok(ivf)) or p.value <= 0:
            return NAN
        exit_day = self.m.exit_date(p.near_exp, self.c.TIME_EXIT_DAYS)
        xx = dict(x, Fn=Fn, Ff_iv=Ff)
        cap, _, _ = self.flat_capture(d, xx, p.strike, p.typ, ivn, ivf, p.near_px, p.far_px, p.value, p.qty,
                                      (exit_day, p.near_exp, p.far_exp), entering=False)
        e, _, _ = self.edge(ivn, ivf, x["rv"])
        return cap / p.value + e

    def maybe_replace(self, x, best: dict) -> set:
        c, d = self.c, x["d"]
        done = set()
        for p in list(self.open):
            cand = best.get(p.typ)
            if not cand or p.days_held < c.MIN_HOLD_DAYS:
                continue
            if (cand["strike"], cand["near_expiry"], cand["far_expiry"]) == (p.strike, p.near_exp, p.far_exp):
                continue
            hold = self.holding_score(x, p)
            if not _ok(hold):
                continue
            s = c.SLIPPAGE
            switch_cost = (2 * s * p.qty + self.costs("buy", p.near_px + s, p.qty)
                           + self.costs("sell", p.far_px - s, p.qty)) / p.qty
            hurdle = switch_cost / cand["debit_fill"] + c.SWITCH_EXTRA
            if cand["score"] >= hold + hurdle:
                self.note(d, f"REPLACE #{p.pid} hold-score {hold:.2f} new {cand['score']:.2f} hurdle {hurdle:.2f}")
                self.close(x, p, "replace")
                self.enter(x, cand, reason="replace")
                done.add(p.typ)
        return done

    # ================================================================ run
    def run(self, start: str = "", end: str = "") -> Result:
        c = self.c
        start_d = dt.date.fromisoformat(start or c.START)
        end_d = dt.date.fromisoformat(end) if end else (dt.date.fromisoformat(c.END) if c.END else None)
        last_exit_day: dict[str, tuple] = {}
        for d in self.m.days:
            if end_d and d > end_d:
                break
            x = self.context(d)
            if x is not None:
                self._last_x = x
            if x is None:
                self._near_iv_hist.append(NAN)
                self._far_iv_hist.append(NAN)
                continue
            self.iv_history(x)
            n_before = len(self.res.trades)
            moved = self.manage(x)
            closed_today = {t["type"]: t["exit_reason"] for t in self.res.trades[n_before:]}
            if d >= start_d:
                cands = self.candidates(x)
                best = {}
                for t in c.TYPES:
                    ok = [r for r in cands if r["type"] == t and r["ok"]]
                    if ok:
                        best[t] = max(ok, key=lambda r: r["score"])
                replaced = self.maybe_replace(x, best)
                for t in c.TYPES:
                    if t in replaced or t not in best:
                        continue
                    if t in closed_today and not (closed_today[t] == "move" and c.REENTER_AFTER_MOVE):
                        continue
                    if sum(p.typ == t for p in self.open) >= c.max_open(t):
                        continue
                    if any(p.typ == t and p.strike == best[t]["strike"] and p.near_exp == best[t]["near_expiry"]
                           for p in self.open):
                        continue
                    self.enter(x, best[t], reason="re-centre" if closed_today.get(t) == "move" else "entry")
            unreal = sum(p.pnl_unit * p.qty - p.entry_costs for p in self.open)
            self.res.daily.append({"date": d, "fut_near": x["Fn"], "atm": x["atm"], "open": len(self.open),
                                   "open_ids": " ".join(f"{p.typ}{p.strike:.0f}#{p.pid}" for p in self.open),
                                   "realised": round(self.realised, 2), "unrealised": round(unreal, 2),
                                   "equity": round(self.realised + unreal, 2)})
        if self.open and self.res.daily:
            last = self.m.days[-1] if not end_d else max(x for x in self.m.days if x <= end_d)
            x = getattr(self, "_last_x", None) or {"d": last, "Fn": NAN}
            for p in list(self.open):
                self.close(x, p, "end of data")
            self.res.daily[-1]["realised"] = round(self.realised, 2)
            self.res.daily[-1]["unrealised"] = 0.0
            self.res.daily[-1]["equity"] = round(self.realised, 2)
        return self.res
