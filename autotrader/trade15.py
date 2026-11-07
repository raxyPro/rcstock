"""trade15.py - 15-minute range-breakout alerts (ICICI Breeze data) with an HTML test report.

    python trade15.py ICICIBANK 6
    python trade15.py ICICIBANK,RELIANCE,TCS 3
    python trade15.py ICICIBANK 6 --band 4 --minbars 40 --pivot 10 --fail 10

Arguments
    symbols   NSE symbols, comma separated. ICICI code is looked up automatically;
              override with SYMBOL=ICICODE (e.g. ICICIBANK=ICIBAN) if the lookup fails.
    months    how many months back to test (alerts are reported only inside this window;
              one extra month is downloaded as warm-up so older highs are known).

Rules (15-minute bars built from Breeze 5-minute candles)
    1 Marked high : a bar whose high is the highest of --pivot bars on each side.
                    It is known only --pivot bars later (no look-ahead).
    2 In range    : after the marked high, no 15m close above it and no 15m close
                    more than --band % below it (a deeper close forgets the high).
    3 Alert       : first 15m close above the TOP marked high, once price has stayed
                    in range for at least --minbars bars. Lower highs inside the range
                    are dropped silently when crossed.
    Report extras : move after 1 / 3 / 5 trading days (from alert close), max gain /
                    max drop up to 5 days, FAILED if a close goes back below the high
                    within --fail bars.

Login first each day:  libs\\login.bat ic-rax
Output: autotrader\\output\\trade15_<time>.html (opened in the browser)
Cache : autotrader\\cache\\<SYMBOL>_5m.csv (only missing days are downloaded again)
"""
import argparse
import json
import sys
import time
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LIBS = HERE.parent / "libs"
CACHE = HERE / "cache"
OUTPUT = HERE / "output"
CHUNK_DAYS = 10          # Breeze returns max ~1000 candles per call; 10 days of 5m is ~600
BARS_PER_DAY = 25        # 09:15-15:30 in 15-minute bars


# --------------------------------------------------------------------------- data
class BreezeData:
    def __init__(self, profile):
        sys.path.insert(0, str(LIBS))
        from srvBreeze import SrvBreeze
        self.b = SrvBreeze(profile)

    def ic_code(self, nse_sym):
        try:
            res = self.b.call("names", raw=True, exchange_code="NSE", stock_code=nse_sym)
            if isinstance(res, dict):
                code = res.get("isec_stock_code") or (res.get("Success") or {}).get("isec_stock_code")
                if code:
                    return str(code).strip()
        except Exception as e:
            print(f"  ! name lookup failed for {nse_sym}: {e}")
        return nse_sym

    def fetch_5m(self, ic_sym, d1, d2):
        frames, s = [], d1
        while s <= d2:
            e = min(s + timedelta(days=CHUNK_DAYS - 1), d2)
            df = self.b.call("historical", interval="5minute", from_date=s.isoformat(),
                             to_date=e.isoformat(), stock_code=ic_sym,
                             exchange_code="NSE", product_type="cash")
            if isinstance(df, pd.DataFrame) and not df.empty:
                frames.append(df)
            print(f"    {ic_sym} {s} .. {e}: {0 if not frames or df is None else len(df)} candles")
            s = e + timedelta(days=1)
            time.sleep(0.4)
        if not frames:
            return pd.DataFrame(columns=["dt", "open", "high", "low", "close", "volume"])
        df = pd.concat(frames, ignore_index=True)
        df["dt"] = pd.to_datetime(df["dt"])
        return df[["dt", "open", "high", "low", "close", "volume"]]


class FakeData:
    """Synthetic data for testing without a Breeze session (--fake)."""
    def ic_code(self, nse_sym):
        return nse_sym

    def fetch_5m(self, ic_sym, d1, d2):
        rng = np.random.default_rng(abs(hash(ic_sym)) % 2**32)
        days = [d for d in pd.bdate_range(d1, d2)]
        rows, p = [], 1000.0
        for i, d in enumerate(days):
            drift = 0.004 if (i // 15) % 3 == 2 else 0.0   # flat, flat, trend
            for k in range(75):
                t = datetime.combine(d.date(), datetime.min.time()) + timedelta(hours=9, minutes=15 + 5 * k)
                o = p
                p = p * (1 + drift / 75 + rng.normal(0, 0.0015))
                if drift == 0:
                    p += (1000 * (1.04 ** (i // 45)) - p) * 0.01        # mean-revert in range
                hi, lo = max(o, p) * (1 + abs(rng.normal(0, 0.0006))), min(o, p) * (1 - abs(rng.normal(0, 0.0006)))
                rows.append((t, o, hi, lo, p, int(rng.integers(1000, 9000))))
        return pd.DataFrame(rows, columns=["dt", "open", "high", "low", "close", "volume"])


def load_5m(src, nse_sym, ic_sym, d1, d2, use_cache=True):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{nse_sym}_5m.csv"
    old = pd.DataFrame()
    if use_cache and f.exists():
        old = pd.read_csv(f, parse_dates=["dt"])
    parts = [old]
    if old.empty:
        parts.append(src.fetch_5m(ic_sym, d1, d2))
    else:
        cmin, cmax = old["dt"].min().date(), old["dt"].max().date()
        if d1 < cmin:
            parts.append(src.fetch_5m(ic_sym, d1, cmin - timedelta(days=1)))
        if cmax <= d2:
            parts.append(src.fetch_5m(ic_sym, cmax, d2))      # re-fetch last cached day (may be partial)
    df = pd.concat([p for p in parts if not p.empty], ignore_index=True) if any(not p.empty for p in parts) \
        else pd.DataFrame(columns=["dt", "open", "high", "low", "close", "volume"])
    if df.empty:
        return df
    df = df.drop_duplicates("dt", keep="last").sort_values("dt").reset_index(drop=True)
    if use_cache:
        df.to_csv(f, index=False)
    return df[(df["dt"].dt.date >= d1) & (df["dt"].dt.date <= d2)].reset_index(drop=True)


def to_15m(df5):
    if df5.empty:
        return df5
    df = df5.set_index("dt")
    t = df.index
    df = df[(t.time >= datetime.strptime("09:15", "%H:%M").time()) &
            (t.time < datetime.strptime("15:30", "%H:%M").time())]
    out = df.resample("15min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return out.dropna(subset=["open"]).reset_index()


# --------------------------------------------------------------------------- rules
def find_alerts(bars, band_pct, min_bars, k, fail_bars):
    """Walks 15m bars in time order. Returns (alerts, watching_levels, all_levels)."""
    h, c, lo = bars["high"].to_numpy(), bars["close"].to_numpy(), bars["low"].to_numpy()
    n = len(bars)
    band = band_pct / 100.0
    active = []          # dicts: level, start (bar idx of marked high)
    alerts, levels = [], []
    for i in range(n):
        j = i - k                                    # candidate marked high confirmed at bar i
        if j >= k and h[j] > h[j - k:j].max() and h[j] >= h[j + 1:i + 1].max():
            active.append({"level": float(h[j]), "start": j})
        if not active:
            continue
        top = max(active, key=lambda a: a["level"])
        keep = []
        for a in active:
            if c[i] < a["level"] * (1 - band):
                levels.append({**a, "end": i, "how": "forgot (fell > band)"})
            elif c[i] > a["level"]:
                is_alert = a is top and (i - a["start"]) >= min_bars
                levels.append({**a, "end": i, "how": "ALERT" if is_alert else "crossed (no alert)"})
                if is_alert:
                    alerts.append(make_alert(bars, a, i, fail_bars))
            else:
                keep.append(a)
        active = keep
    watching = []
    if active:
        top = max(active, key=lambda a: a["level"])
        watching.append({"level": top["level"], "start": top["start"], "bars": n - 1 - top["start"],
                         "last": float(c[-1]), "dist_pct": (top["level"] / c[-1] - 1) * 100,
                         "qualifies": (n - 1 - top["start"]) >= min_bars})
        levels.append({**top, "end": n - 1, "how": "watching"})
    return alerts, watching, levels


def make_alert(bars, a, i, fail_bars):
    dt = bars["dt"]
    L, j = a["level"], a["start"]
    entry = float(bars["close"].iat[i])
    seg = bars.iloc[j:i + 1]
    day = dt.dt.normalize()
    days = day.unique()
    di = int(np.searchsorted(days, day.iat[i]))
    moves = {}
    for nd in (1, 3, 5):
        if di + nd < len(days):
            last = bars[day == days[di + nd]]["close"].iat[-1]
            moves[nd] = (last / entry - 1) * 100
        else:
            moves[nd] = None
    end_day = days[min(di + 5, len(days) - 1)]
    after = bars.iloc[i + 1:][day.iloc[i + 1:] <= end_day]
    max_gain = (after["high"].max() / entry - 1) * 100 if not after.empty else None
    max_drop = (after["low"].min() / entry - 1) * 100 if not after.empty else None
    nxt = bars["close"].iloc[i + 1:i + 1 + fail_bars]
    fail_idx = nxt[nxt < L].index
    return {
        "i": i, "time": dt.iat[i], "level": L, "high_time": dt.iat[j], "range_bars": i - j,
        "range_low": float(seg["low"].min()), "range_pct": (L / seg["low"].min() - 1) * 100,
        "entry": entry, "above_pct": (entry / L - 1) * 100,
        "m1": moves[1], "m3": moves[3], "m5": moves[5], "max_gain": max_gain, "max_drop": max_drop,
        "failed": bool(len(fail_idx)), "fail_time": dt.iat[fail_idx[0]] if len(fail_idx) else None,
        "checked_bars": len(nxt),
    }


# --------------------------------------------------------------------------- report
def ts(t):
    return int(pd.Timestamp(t).tz_localize(None).timestamp()) if pd.Timestamp(t).tzinfo is None \
        else int(pd.Timestamp(t).tz_convert(None).timestamp())


def fmt(v, d=2, pct=False):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "<span class='na'>-</span>"
    s = f"{v:+.{d}f}%" if pct else f"{v:,.{d}f}"
    if pct:
        cls = "pos" if v > 0 else "neg" if v < 0 else ""
        return f"<span class='{cls}'>{s}</span>"
    return s


def build_html(results, args, d_from, d_to):
    run = datetime.now().strftime("%d-%b-%Y %H:%M")
    all_alerts = [(r["sym"], a) for r in results for a in r["alerts"]]
    n_fail = sum(a["failed"] for _, a in all_alerts)
    rows = []
    for sym, a in sorted(all_alerts, key=lambda x: x[1]["time"], reverse=True):
        st = ("<span class='bad'>FAILED</span> " + a["fail_time"].strftime("%d-%b %H:%M")) if a["failed"] \
            else ("<span class='good'>held</span>" if a["checked_bars"] >= args.fail else "<span class='na'>open</span>")
        rows.append(
            f"<tr><td><a href='#{sym}'>{sym}</a></td><td>{a['time']:%d-%b-%Y %H:%M}</td>"
            f"<td>{fmt(a['level'])}</td><td>{a['high_time']:%d-%b %H:%M}</td><td>{a['range_bars']}</td>"
            f"<td>{fmt(a['range_low'])} ({a['range_pct']:.1f}%)</td><td>{fmt(a['entry'])}</td>"
            f"<td>{fmt(a['above_pct'], pct=True)}</td><td>{fmt(a['m1'], pct=True)}</td><td>{fmt(a['m3'], pct=True)}</td>"
            f"<td>{fmt(a['m5'], pct=True)}</td><td>{fmt(a['max_gain'], pct=True)}</td><td>{fmt(a['max_drop'], pct=True)}</td>"
            f"<td>{st}</td></tr>")
    watch = []
    for r in results:
        for w in r["watching"]:
            watch.append(
                f"<tr><td><a href='#{r['sym']}'>{r['sym']}</a></td><td>{fmt(w['level'])}</td>"
                f"<td>{r['bars']['dt'].iat[w['start']]:%d-%b-%Y %H:%M}</td><td>{w['bars']}</td>"
                f"<td>{fmt(w['last'])}</td><td>{w['dist_pct']:.2f}%</td>"
                f"<td>{'yes' if w['qualifies'] else 'not yet'}</td></tr>")
    errs = "".join(f"<li><b>{r['sym']}</b>: {r['error']}</li>" for r in results if r.get("error"))

    charts, data = [], {}
    for r in results:
        if r.get("error") or r["bars"].empty:
            continue
        b = r["bars"]
        data[r["sym"]] = {
            "c": [[ts(t), round(o, 2), round(h, 2), round(l, 2), round(c, 2)] for t, o, h, l, c in
                  zip(b["dt"], b["open"], b["high"], b["low"], b["close"])],
            "lv": [{"p": lv["level"], "t1": ts(b["dt"].iat[lv["start"]]), "t2": ts(b["dt"].iat[lv["end"]]),
                    "how": lv["how"]} for lv in r["levels"] if lv["how"] in ("ALERT", "watching")],
            "m": [{"t": ts(a["time"]), "f": a["failed"], "p": a["level"]} for a in r["alerts"]],
        }
        charts.append(f"<h2 id='{r['sym']}'>{r['sym']} <small>({r['ic']}) - {len(r['alerts'])} alert(s), "
                      f"{len(b)} bars</small></h2><div class='chart' data-sym='{r['sym']}'></div>")

    p = args
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>trade15 - range breakout alerts</title>
<script src="https://unpkg.com/lightweight-charts@5/dist/lightweight-charts.standalone.production.js"></script>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:20px;color:#222;background:#fafafa}}
h1{{margin:0 0 4px}} h2{{margin-top:28px}} small{{color:#777;font-weight:normal}}
table{{border-collapse:collapse;background:#fff;font-size:13px;margin:8px 0 16px}}
th,td{{border:1px solid #ddd;padding:5px 8px;text-align:right}} th{{background:#eef2f7}}
td:first-child,th:first-child{{text-align:left}}
.pos{{color:#0a7d33}} .neg{{color:#c0262d}} .na{{color:#999}} .bad{{color:#c0262d;font-weight:600}} .good{{color:#0a7d33;font-weight:600}}
.rules{{background:#fff;border:1px solid #ddd;padding:8px 14px;font-size:13px}}
.chart{{height:480px;background:#fff;border:1px solid #ddd}}
.kpi span{{display:inline-block;background:#fff;border:1px solid #ddd;padding:6px 12px;margin-right:8px}}
</style></head><body>
<h1>trade15 - 15m range breakout alerts</h1>
<div>Symbols: <b>{", ".join(r["sym"] for r in results)}</b> &nbsp; Period: {d_from:%d-%b-%Y} to {d_to:%d-%b-%Y}
({p.months} month(s)) &nbsp; Run: {run} &nbsp; Data: {"FAKE (test)" if p.fake else "ICICI Breeze 5m -> 15m"}</div>
<p class="kpi"><span>Alerts: <b>{len(all_alerts)}</b></span><span>Failed: <b>{n_fail}</b></span>
<span>Held: <b>{len(all_alerts) - n_fail}</b></span></p>
<div class="rules"><b>Rules</b>: marked high = highest high of {p.pivot} bars each side (known {p.pivot} bars later) &middot;
in range = no 15m close above it and no close more than {p.band}% below it &middot;
alert = first 15m close above the top marked high after at least {p.minbars} bars in range &middot;
FAILED = a close back below the high within {p.fail} bars &middot; moves measured from the alert close to the
close of the 1st / 3rd / 5th trading day after; max gain / drop up to day 5.</div>
{f"<h3>Errors</h3><ul>{errs}</ul>" if errs else ""}
<h2>Alerts <small>(newest first)</small></h2>
<table><tr><th>Symbol</th><th>Alert (15m close)</th><th>Prev high</th><th>High marked</th><th>Bars in range</th>
<th>Range low</th><th>Alert close</th><th>Above high</th><th>+1 day</th><th>+3 days</th><th>+5 days</th>
<th>Max gain</th><th>Max drop</th><th>Status</th></tr>{"".join(rows) or "<tr><td colspan=14>No alerts</td></tr>"}</table>
<h2>Still in range (watching)</h2>
<table><tr><th>Symbol</th><th>Marked high</th><th>Since</th><th>Bars</th><th>Last close</th><th>To break</th>
<th>&ge; {p.minbars} bars</th></tr>{"".join(watch) or "<tr><td colspan=7>None</td></tr>"}</table>
{"".join(charts)}
<script>
const DATA = {json.dumps(data)};
const LC = window.LightweightCharts;
document.querySelectorAll('.chart').forEach(el => {{
  const d = DATA[el.dataset.sym]; if (!LC || !d) {{ el.textContent = 'Chart library not loaded'; return; }}
  const ch = LC.createChart(el, {{ autoSize: true, layout: {{ background: {{color: '#fff'}}, textColor: '#333' }},
     grid: {{ vertLines: {{color: '#f2f2f2'}}, horzLines: {{color: '#f2f2f2'}} }},
     timeScale: {{ timeVisible: true, secondsVisible: false }} }});
  const s = ch.addSeries(LC.CandlestickSeries, {{ upColor: '#26a69a', downColor: '#ef5350', borderVisible: false,
     wickUpColor: '#26a69a', wickDownColor: '#ef5350' }});
  s.setData(d.c.map(r => ({{ time: r[0], open: r[1], high: r[2], low: r[3], close: r[4] }})));
  d.lv.forEach(l => {{
    const ls = ch.addSeries(LC.LineSeries, {{ color: l.how === 'watching' ? '#ff9800' : '#5b3fd6', lineWidth: 2,
       lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false }});
    ls.setData(l.t1 === l.t2 ? [{{time: l.t1, value: l.p}}] : [{{ time: l.t1, value: l.p }}, {{ time: l.t2, value: l.p }}]);
  }});
  LC.createSeriesMarkers(s, d.m.map(m => ({{ time: m.t, position: 'belowBar', shape: 'arrowUp',
     color: m.f ? '#c0262d' : '#0a7d33', text: (m.f ? 'FAIL ' : 'BRK ') + m.p.toFixed(1) }})));
  ch.timeScale().fitContent();
}});
</script></body></html>"""


# --------------------------------------------------------------------------- main
def parse_symbols(text):
    out = []
    for part in text.replace(";", ",").split(","):
        part = part.strip().upper()
        if part:
            nse, _, ic = part.partition("=")
            out.append((nse.strip(), ic.strip() or None))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="15m range-breakout alerts with HTML report (ICICI Breeze data)")
    ap.add_argument("symbols", help="NSE symbols comma separated, e.g. ICICIBANK,RELIANCE")
    ap.add_argument("months", type=int, help="months back to test")
    ap.add_argument("--band", type=float, default=4.0, help="max %% below the marked high that keeps the range (default 4)")
    ap.add_argument("--minbars", type=int, default=40, help="min 15m bars in range before an alert (default 40)")
    ap.add_argument("--pivot", type=int, default=10, help="bars each side for a marked high (default 10)")
    ap.add_argument("--fail", type=int, default=10, help="bars after alert to check for a close back below (default 10)")
    ap.add_argument("--profile", default="ic-rax", help="Breeze profile in libs\\broker.config (default ic-rax)")
    ap.add_argument("--no-cache", action="store_true", help="download everything again")
    ap.add_argument("--no-browser", action="store_true", help="do not open the report")
    ap.add_argument("--fake", action="store_true", help="synthetic data, for testing without Breeze")
    args = ap.parse_args(argv)

    d_to = date.today()
    d_from = (pd.Timestamp(d_to) - pd.DateOffset(months=args.months)).date()
    d_warm = (pd.Timestamp(d_from) - pd.DateOffset(months=1)).date()

    try:
        src = FakeData() if args.fake else BreezeData(args.profile)
    except Exception as e:
        print(f"Cannot start Breeze: {e}\nLog in first:  libs\\login.bat {args.profile}")
        return 2

    results = []
    for nse, ic in parse_symbols(args.symbols):
        print(f"{nse}: loading {d_warm} .. {d_to}")
        r = {"sym": nse, "ic": ic or nse, "alerts": [], "watching": [], "levels": [], "bars": pd.DataFrame()}
        try:
            r["ic"] = ic or src.ic_code(nse)
            df5 = load_5m(src, nse, r["ic"], d_warm, d_to, use_cache=not (args.no_cache or args.fake))
            bars = to_15m(df5)
            if bars.empty:
                raise RuntimeError(f"no data from Breeze for '{r['ic']}' (try {nse}=ICICICODE)")
            alerts, watching, levels = find_alerts(bars, args.band, args.minbars, args.pivot, args.fail)
            start = pd.Timestamp(d_from)
            keep = bars["dt"] >= start
            first = int(np.argmax(keep.to_numpy())) if keep.any() else len(bars)
            r["alerts"] = [a for a in alerts if a["time"] >= start]
            # chart window: report period (plus the start of any level that began in the warm-up)
            lv = [l for l in levels if l["end"] >= first and l["how"] in ("ALERT", "watching")]
            cut = min([first] + [l["start"] for l in lv])
            r["bars"] = bars.iloc[cut:].reset_index(drop=True)
            r["levels"] = [{**l, "start": l["start"] - cut, "end": l["end"] - cut} for l in lv]
            r["watching"] = [{**w, "start": w["start"] - cut} for w in watching]
            print(f"  {len(bars)} bars of 15m, {len(r['alerts'])} alert(s)")
            for a in r["alerts"]:
                print(f"  ALERT {a['time']:%d-%b-%Y %H:%M}  close {a['entry']:.2f} > high {a['level']:.2f}"
                      f"  (marked {a['high_time']:%d-%b %H:%M}, {a['range_bars']} bars)"
                      f"{'  FAILED' if a['failed'] else ''}")
        except Exception as e:
            r["error"] = str(e)
            print(f"  ! {nse}: {e}")
        results.append(r)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    out = OUTPUT / f"trade15_{datetime.now():%Y%m%d_%H%M%S}.html"
    out.write_text(build_html(results, args, d_from, d_to), encoding="utf-8")
    print(f"Report: {out}")
    if not args.no_browser:
        webbrowser.open(out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
