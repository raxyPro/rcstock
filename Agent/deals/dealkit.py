"""Shared helpers for the deals/ scanners: DB date lookups, console tables, HTML report."""
import agent_env  # noqa: F401  (scripts import this after their bootstrap)
import html
import webbrowser
from datetime import datetime

import pandas as pd

OUT_DIR = agent_env.OUTPUT_DIR / "deals"


# ---------------------------------------------------------------- DB helpers
def q(engine, sql, **params):
    return pd.read_sql_query(sql, engine, params=params)


def latest_date(engine, on_or_before=None):
    """Latest trading day in tblfo (optionally on or before a date)."""
    if on_or_before:
        v = q(engine, "SELECT MAX(dt) AS dt FROM tblfo WHERE dt <= %(d)s", d=on_or_before).iloc[0]["dt"]
    else:
        v = q(engine, "SELECT MAX(dt) AS dt FROM tblfo").iloc[0]["dt"]
    if v is None or str(v) in ("None", "NaT"):
        raise SystemExit(f"No data in tblfo{' on or before ' + on_or_before if on_or_before else ''}")
    return str(v)[:10]


def futures_expiries(engine, tdt, sym=None, n=None):
    """Futures expiries trading on tdt that are after tdt (monthly expiries), nearest first."""
    sql = "SELECT DISTINCT expdt FROM tblfo WHERE dt = %(d)s AND opt = 'XX' AND expdt > %(d)s"
    params = {"d": tdt}
    if sym:
        sql += " AND sym = %(s)s"
        params["s"] = sym
    sql += " ORDER BY expdt"
    exps = [str(x)[:10] for x in q(engine, sql, **params)["expdt"]]
    return exps[:n] if n else exps


def resolve_expiry(value, expiries):
    """Accept YYYY-MM-DD or a month name (NOV, November) and return an expiry date."""
    if not value:
        return value
    key = str(value).strip().upper()[:3]
    if key.isalpha():
        for e in expiries:
            if pd.Timestamp(e).strftime("%b").upper() == key:
                return e
        raise SystemExit(f"No futures expiry in {value} among {', '.join(expiries)}")
    return str(value).strip()


def parse_syms(value):
    return [s.strip().upper() for s in value.split(",") if s.strip()] if value else None


# ---------------------------------------------------------------- console
def console_table(df, cols, n):
    """cols: list of (column, header). Prints the first n rows compactly."""
    if df is None or df.empty:
        print("  none")
        return
    t = df.head(n)[[c for c, _ in cols]].copy()
    t.columns = [h for _, h in cols]
    print(t.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))


def finish(path, no_open):
    print(f"\nReport: {path}")
    if not no_open:
        webbrowser.open(path.resolve().as_uri())


# ---------------------------------------------------------------- HTML
def fmt(v, dec):
    if dec is None:
        return html.escape("" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v))
    if v is None or pd.isna(v):
        return "-"
    return f"{v:,.{dec}f}"


def table(df, cols, neg=(), empty="No rows passed the filters."):
    """cols: list of (column, header, decimals or None for text). Columns in `neg` show red when < 0."""
    if df is None or df.empty:
        return f'<p class="empty">{empty}</p>'
    head = "".join(f"<th>{h}</th>" for _, h, _ in cols)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for col, _, dec in cols:
            v = r.get(col)
            if dec is None:
                cells.append(f"<td>{fmt(v, None)}</td>")
            else:
                num = None if v is None or pd.isna(v) else float(v)
                cls = "n neg" if (col in neg and num is not None and num < 0) else "n"
                cells.append(f'<td class="{cls}" data-v="{"" if num is None else num}">{fmt(v, dec)}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<div class="wrap"><table class="tbl"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def kpi(label, value):
    return f'<div class="kpi"><span>{html.escape(str(label))}</span><b>{html.escape(str(value))}</b></div>'


def section(title, inner):
    return f"<section><h2>{html.escape(title)}</h2>{inner}</section>"


CSS = """
:root{--bg:#0f1524;--panel:#161e33;--line:#26304d;--text:#e6e9f2;--muted:#8b93ad;--accent:#67b7ff;--neg:#ff8a8a}
@media (prefers-color-scheme:light){:root{--bg:#f6f7fb;--panel:#fff;--line:#e2e5ee;--text:#1c2233;--muted:#6b7389;--accent:#1f6fd1;--neg:#c23b3b}}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,Segoe UI,sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:20px;margin:0 0 4px} h2{font-size:15px;margin:28px 0 8px}
.sub{color:var(--muted);font-size:12px}
.kpis{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0 4px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px 12px;min-width:120px}
.kpi span{display:block;color:var(--muted);font-size:11px} .kpi b{font-size:15px;font-variant-numeric:tabular-nums}
input{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:7px 10px;width:220px;margin-top:14px}
.wrap{overflow:auto;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
.tbl{border-collapse:collapse;width:100%;white-space:nowrap}
.tbl th,.tbl td{padding:6px 10px;border-bottom:1px solid var(--line)}
.tbl th{position:sticky;top:0;background:var(--panel);text-align:right;font-size:12px;color:var(--muted);cursor:pointer;user-select:none}
.tbl th:first-child,.tbl td:first-child{text-align:left;font-weight:600}
.tbl td.n{text-align:right;font-variant-numeric:tabular-nums} .tbl td.neg{color:var(--neg)}
.tbl tbody tr:hover td{background:rgba(103,183,255,.08)}
.empty{color:var(--muted)} footer{margin-top:28px;color:var(--muted);font-size:12px;line-height:1.6}
"""

JS = """
const f=document.getElementById('f');
if(f)f.addEventListener('input',e=>{const v=e.target.value.trim().toUpperCase();
 document.querySelectorAll('.tbl tbody tr').forEach(r=>r.style.display=r.cells[0].textContent.toUpperCase().includes(v)?'':'none');});
document.querySelectorAll('.tbl th').forEach((th,i)=>th.addEventListener('click',()=>{
 const tb=th.closest('table').tBodies[0], asc=th.dataset.d!=='a'; th.dataset.d=asc?'a':'d';
 const val=r=>{const c=r.cells[i];return c.dataset.v!==undefined&&c.dataset.v!==''?parseFloat(c.dataset.v):c.textContent};
 [...tb.rows].sort((a,b)=>{const x=val(a),y=val(b);return (x>y?1:x<y?-1:0)*(asc?1:-1)}).forEach(r=>tb.appendChild(r));}));
"""


def write_report(path, *, title, subtitle, kpis, sections, footer="", search=True):
    """kpis: list of (label, value); sections: list of HTML strings from section()."""
    path.parent.mkdir(parents=True, exist_ok=True)
    k = "".join(kpi(a, b) for a, b in kpis)
    s = '<input id="f" placeholder="Filter symbol..." autocomplete="off">' if search else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>
<h1>{html.escape(title)}</h1>
<div class="sub">{subtitle} Generated {datetime.now():%d-%b-%Y %H:%M}.</div>
<div class="kpis">{k}</div>{s}
{''.join(sections)}
<footer>{footer}</footer>
</main><script>{JS}</script></body></html>"""
    path.write_text(page, encoding="utf-8")
    return path
