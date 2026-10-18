"""
Self-contained HTML reports for backtests (no internet or libraries needed to open them).

    render_run_report(path, ...)   one backtest run: stat tiles, equity curve, monthly P&L,
                                   full sortable/filterable trade list (+ optional fills)
    render_sweep_index(path, ...)  comparison table linking to each run's report
"""
from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path

CSS = """
:root{--surface:#fcfcfb;--page:#f9f9f7;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;
--axis:#c3c2b7;--border:rgba(11,11,11,.10);--s1:#2a78d6;--s2:#898781;--pos:#2a78d6;--neg:#e34948;--wash:rgba(42,120,214,.08)}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--surface:#1a1a19;--page:#0d0d0d;--ink:#f0efec;
--ink2:#c3c2b7;--muted:#898781;--grid:#2c2c2a;--axis:#383835;--border:rgba(255,255,255,.10);--s1:#3987e5;--s2:#898781;
--pos:#3987e5;--neg:#e66767;--wash:rgba(57,135,229,.12)}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:0 0 12px}
.sub{color:var(--ink2);margin:0 0 4px}.params{color:var(--muted);font-size:12px;margin:0 0 20px;word-break:break-word}
.warn{background:var(--wash);border:1px solid var(--border);border-radius:8px;padding:10px 12px;margin:0 0 16px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:0 0 20px}
.tile{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 12px}
.tile .k{color:var(--ink2);font-size:12px}.tile .v{font-size:19px;font-weight:600;margin-top:2px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px;margin:0 0 16px}
.chart{position:relative;width:100%}.chart svg{display:block;width:100%;overflow:visible}
.legend{display:flex;gap:16px;color:var(--ink2);font-size:12px;margin:0 0 6px;flex-wrap:wrap}
.legend i{display:inline-block;width:14px;height:2px;vertical-align:middle;margin-right:6px;border-radius:2px}
.tip{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--border);border-radius:8px;
padding:6px 9px;font-size:12px;box-shadow:0 4px 14px rgba(0,0,0,.12);display:none;white-space:nowrap;z-index:2}
.tip b{font-weight:600}
.toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:0 0 10px}
.toolbar input,.toolbar select{font:inherit;color:var(--ink);background:var(--page);border:1px solid var(--border);
border-radius:8px;padding:6px 9px}.toolbar .count{color:var(--muted);font-size:12px;margin-left:auto}
.tablewrap{overflow-x:auto;max-height:640px;overflow-y:auto;border:1px solid var(--border);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th,td{padding:6px 9px;border-bottom:1px solid var(--grid);text-align:left;white-space:nowrap}
th{position:sticky;top:0;background:var(--surface);color:var(--ink2);font-weight:600;cursor:pointer;user-select:none}
th:hover{color:var(--ink)}th.sorted::after{content:attr(data-dir);margin-left:4px;color:var(--muted)}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
tr:hover td{background:var(--wash)}
.mk{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:middle}
a{color:var(--s1)}
"""

JS = r"""
const D = JSON.parse(document.getElementById('data').textContent);
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const fmt = v => (v<0?'-':'') + 'Rs ' + Math.abs(Math.round(v)).toLocaleString('en-IN');
const NS = 'http://www.w3.org/2000/svg';
const el = (t, a={}) => { const e=document.createElementNS(NS,t); for (const k in a) e.setAttribute(k,a[k]); return e; };
function niceTicks(lo, hi, n=5){ if(lo===hi){lo-=1;hi+=1;} const span=hi-lo, step0=span/n, mag=Math.pow(10,Math.floor(Math.log10(step0)));
  const step=[1,2,2.5,5,10].map(m=>m*mag).find(s=>s>=step0); const t=[]; for(let v=Math.floor(lo/step)*step; v<=hi+1e-9; v+=step) t.push(v); return t; }
const short = v => { const a=Math.abs(v); return (v<0?'-':'') + (a>=1e7? (a/1e7).toFixed(1)+'Cr' : a>=1e5? (a/1e5).toFixed(1)+'L' : a>=1e3? (a/1e3).toFixed(0)+'k' : a.toFixed(0)); };

function lineChart(host, series, opts={}){
  const W = host.clientWidth || 900, H = opts.h || 280, m = {l:58, r:14, t:10, b:28};
  const xs = series[0].pts.map(p=>p[0]);
  const all = series.flatMap(s=>s.pts.map(p=>p[1])).concat([0]);
  let lo = Math.min(...all), hi = Math.max(...all); const pad=(hi-lo)*0.06||1; lo-=pad; hi+=pad;
  const ticks = niceTicks(lo, hi); lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length-1]);
  const n = xs.length, X = i => m.l + (n<=1?0:i*(W-m.l-m.r)/(n-1)), Y = v => m.t + (hi-v)*(H-m.t-m.b)/(hi-lo);
  const svg = el('svg', {viewBox:`0 0 ${W} ${H}`, height:H, role:'img', 'aria-label':opts.label||'chart'});
  for (const t of ticks){ svg.append(el('line',{x1:m.l,x2:W-m.r,y1:Y(t),y2:Y(t),stroke:css(t===0?'--axis':'--grid'),'stroke-width':1}));
    const tx=el('text',{x:m.l-8,y:Y(t)+4,'text-anchor':'end','font-size':11,fill:css('--muted')}); tx.textContent=short(t); svg.append(tx); }
  const nl = Math.max(2, Math.min(6, n, Math.floor((W-m.l-m.r)/95))); for (let k=0;k<nl;k++){ const i=Math.round(k*(n-1)/Math.max(nl-1,1));
    const tx=el('text',{x:X(i),y:H-8,'text-anchor':k===0?'start':k===nl-1?'end':'middle','font-size':11,fill:css('--muted')}); tx.textContent=xs[i].slice(0,10); svg.append(tx); }
  for (const s of series){ const d = s.pts.map((p,i)=>(i?'L':'M')+X(i).toFixed(1)+' '+Y(p[1]).toFixed(1)).join('');
    svg.append(el('path',{d, fill:'none', stroke:css(s.color), 'stroke-width':2, 'stroke-linejoin':'round', 'stroke-dasharray':s.dash||''})); }
  const cross = el('line',{y1:m.t,y2:H-m.b,stroke:css('--axis'),'stroke-width':1,visibility:'hidden'}); svg.append(cross);
  const dots = series.map(s=>{ const c=el('circle',{r:4,fill:css(s.color),stroke:css('--surface'),'stroke-width':2,visibility:'hidden'}); svg.append(c); return c; });
  const tip = document.createElement('div'); tip.className='tip';
  const hit = el('rect',{x:m.l,y:m.t,width:W-m.l-m.r,height:H-m.t-m.b,fill:'transparent'}); svg.append(hit);
  const move = ev => { const r=svg.getBoundingClientRect(), sx=(ev.clientX-r.left)*W/r.width;
    const i=Math.max(0,Math.min(n-1,Math.round((sx-m.l)*(n-1)/(W-m.l-m.r)))); cross.setAttribute('x1',X(i)); cross.setAttribute('x2',X(i)); cross.setAttribute('visibility','visible');
    series.forEach((s,k)=>{ dots[k].setAttribute('cx',X(i)); dots[k].setAttribute('cy',Y(s.pts[i][1])); dots[k].setAttribute('visibility','visible'); });
    tip.innerHTML = `<div>${xs[i]}</div>` + series.map(s=>`<div><span class="mk" style="background:${css(s.color)}"></span>${s.name}: <b>${fmt(s.pts[i][1])}</b></div>`).join('');
    tip.style.display='block'; const px=X(i)*r.width/W; tip.style.left=Math.min(px+12, r.width-tip.offsetWidth-4)+'px'; tip.style.top='8px'; };
  hit.addEventListener('mousemove', move); hit.addEventListener('mouseleave', ()=>{ tip.style.display='none'; cross.setAttribute('visibility','hidden'); dots.forEach(d=>d.setAttribute('visibility','hidden')); });
  host.innerHTML=''; host.append(svg, tip);
}

function barChart(host, rows){
  const W = host.clientWidth || 900, H = 240, m = {l:58, r:14, t:10, b:28};
  const vals = rows.map(r=>r[1]).concat([0]); let lo=Math.min(...vals), hi=Math.max(...vals);
  const ticks = niceTicks(lo, hi); lo=Math.min(lo,ticks[0]); hi=Math.max(hi,ticks[ticks.length-1]);
  const n=rows.length, bw=(W-m.l-m.r)/n, Y=v=>m.t+(hi-v)*(H-m.t-m.b)/(hi-lo);
  const svg = el('svg',{viewBox:`0 0 ${W} ${H}`,height:H,role:'img','aria-label':'monthly P&L'});
  for (const t of ticks){ svg.append(el('line',{x1:m.l,x2:W-m.r,y1:Y(t),y2:Y(t),stroke:css(t===0?'--axis':'--grid'),'stroke-width':1}));
    const tx=el('text',{x:m.l-8,y:Y(t)+4,'text-anchor':'end','font-size':11,fill:css('--muted')}); tx.textContent=short(t); svg.append(tx); }
  const tip=document.createElement('div'); tip.className='tip';
  const every = Math.ceil(n/Math.max(1, Math.min(12, Math.floor((W-m.l-m.r)/58))));
  rows.forEach((r,i)=>{ const x=m.l+i*bw+1, w=Math.max(2,Math.min(48,bw-2)), cx=m.l+i*bw+bw/2, y0=Y(0), y1=Y(r[1]);
    const h=Math.max(1,Math.abs(y1-y0)), top=Math.min(y0,y1), rad=Math.min(4,w/2,h);
    const up=r[1]>=0, xL=cx-w/2;
    const d = up ? `M${xL} ${y0}V${top+rad}Q${xL} ${top} ${xL+rad} ${top}H${xL+w-rad}Q${xL+w} ${top} ${xL+w} ${top+rad}V${y0}Z`
                 : `M${xL} ${y0}V${top+h-rad}Q${xL} ${top+h} ${xL+rad} ${top+h}H${xL+w-rad}Q${xL+w} ${top+h} ${xL+w} ${top+h-rad}V${y0}Z`;
    const p=el('path',{d,fill:css(up?'--pos':'--neg')}); svg.append(p);
    const hit=el('rect',{x:m.l+i*bw,y:m.t,width:bw,height:H-m.t-m.b,fill:'transparent'});
    hit.addEventListener('mousemove',ev=>{ const rr=svg.getBoundingClientRect(); tip.innerHTML=`${r[0]}<br><b>${fmt(r[1])}</b>`+(r[2]!=null?`<br>${r[2]} trade(s)`:'');
      tip.style.display='block'; tip.style.left=Math.min(cx*rr.width/W+10, rr.width-tip.offsetWidth-4)+'px'; tip.style.top='8px'; p.setAttribute('opacity','.75'); });
    hit.addEventListener('mouseleave',()=>{ tip.style.display='none'; p.setAttribute('opacity','1'); });
    svg.append(hit);
    if (i%every===0){ const tx=el('text',{x:cx,y:H-8,'text-anchor':'middle','font-size':11,fill:css('--muted')}); tx.textContent=r[0]; svg.append(tx); } });
  host.innerHTML=''; host.append(svg, tip);
}

function table(hostId, cols, rows, opts={}){
  const host=document.getElementById(hostId); if(!host) return;
  const q=host.querySelector('input'), sel=host.querySelector('select'), cnt=host.querySelector('.count');
  const tb=host.querySelector('tbody'), th=host.querySelectorAll('th'); let sortK=null, dir=1;
  const pnlIdx = cols.findIndex(c=>c.pnl);
  function draw(){ const s=(q?.value||'').toLowerCase(), f=sel?.value||'all';
    let r=rows.filter(x=> (!s || x.join(' ').toLowerCase().includes(s)) &&
      (f==='all' || pnlIdx<0 || (f==='win'? x[pnlIdx]>0 : x[pnlIdx]<=0)));
    if (sortK!==null) r=[...r].sort((a,b)=> (a[sortK]>b[sortK]?1:a[sortK]<b[sortK]?-1:0)*dir);
    tb.innerHTML = r.map(x=>'<tr>'+x.map((v,i)=>{ const c=cols[i];
      if (c.link) return `<td><a href="${v}">open</a></td>`;
      if (c.num){ const t = v===null||v===''? '' : c.money? fmt(v) : (typeof v==='number'? v.toLocaleString('en-IN',{maximumFractionDigits:2}) : v);
        const mk = c.pnl && v!==null && v!=='' ? `<span class="mk" style="background:${css(v>0?'--pos':'--neg')}"></span>` : '';
        return `<td class="n">${mk}${t}</td>`; }
      return `<td>${v===null?'':String(v).replace(/[&<>]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[ch]))}</td>`; }).join('')+'</tr>').join('');
    if (cnt) cnt.textContent = `${r.length} of ${rows.length}`; }
  th.forEach((h,i)=>h.addEventListener('click',()=>{ dir = sortK===i ? -dir : (cols[i].num? -1 : 1); sortK=i;
    th.forEach(x=>{x.classList.remove('sorted'); x.removeAttribute('data-dir');}); h.classList.add('sorted'); h.setAttribute('data-dir', dir>0?'▲':'▼'); draw(); }));
  q?.addEventListener('input',draw); sel?.addEventListener('change',draw); draw();
}

function renderCharts(){
  if (D.equity){ const s=[{name:D.equity_name||'Strategy', color:'--s1', pts:D.equity}];
    if (D.benchmark) s.push({name:D.benchmark_name, color:'--s2', pts:D.benchmark, dash:'5 4'});
    lineChart(document.getElementById('eq'), s, {label:'equity curve'}); }
  if (D.monthly && D.monthly.length) barChart(document.getElementById('mo'), D.monthly);
}
renderCharts();
let rz; window.addEventListener('resize',()=>{clearTimeout(rz); rz=setTimeout(renderCharts,150);});
window.matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', renderCharts);
for (const t of D.tables||[]) table(t.id, t.cols, t.rows);
"""


def _thin(points, max_points=2000):
    """Downsample a long equity curve, keeping each bucket's min and max so drawdowns survive."""
    if len(points) <= max_points:
        return points
    step = max(1, len(points) // (max_points // 2))
    out = []
    for i in range(0, len(points), step):
        b = points[i:i + step]
        lo = min(b, key=lambda p: p[1])
        hi = max(b, key=lambda p: p[1])
        out += sorted({lo, hi}, key=lambda p: p[0])
    if out[-1] != points[-1]:
        out.append(points[-1])
    return out


def _ts(t) -> str:
    if isinstance(t, dt.datetime):
        return t.strftime("%Y-%m-%d %H:%M") if (t.hour or t.minute) else t.strftime("%Y-%m-%d")
    return str(t)


def _table_html(tid, title, cols, filterable=True):
    head = "".join(f'<th class="{"n" if c.get("num") else ""}">{html.escape(c["name"])}</th>' for c in cols)
    tools = ('<div class="toolbar"><input type="search" placeholder="Search..." aria-label="search">'
             + ('<select aria-label="filter"><option value="all">All trades</option><option value="win">Winners</option>'
                '<option value="loss">Losers</option></select>' if filterable else '')
             + '<span class="count"></span></div>')
    return (f'<section class="card" id="{tid}"><h2>{html.escape(title)}</h2>{tools}'
            f'<div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody></tbody></table></div></section>')


def _page(title, body, data):
    payload = json.dumps(data, default=str).replace("</", "<\\/")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f'<style>{CSS}</style></head><body><main>{body}</main>'
            f'<script type="application/json" id="data">{payload}</script><script>{JS}</script></body></html>')


def render_run_report(path: Path, *, title: str, subtitle: str, params: dict, tiles: list[tuple[str, str]],
                      equity: list[tuple], monthly: list[tuple], tables: list[dict], benchmark: list[tuple] | None = None,
                      benchmark_name: str = "Buy & hold", warning: str | None = None, back_link: str | None = None):
    """tables: [{"title", "cols": [{"name", "num", "money", "pnl"}], "rows": [[...]]}]"""
    eq = _thin([(_ts(t), round(v, 2)) for t, v in equity])
    bm = None
    if benchmark:
        idx = {t: v for t, v in [(_ts(t), round(v, 2)) for t, v in benchmark]}
        bm = [(t, idx.get(t, 0.0)) for t, _ in eq]
    body = []
    if back_link:
        body.append(f'<p class="sub"><a href="{html.escape(back_link)}">&larr; all runs</a></p>')
    body.append(f"<h1>{html.escape(title)}</h1><p class='sub'>{html.escape(subtitle)}</p>")
    body.append("<p class='params'>" + html.escape(", ".join(f"{k}={v}" for k, v in params.items())) + "</p>")
    if warning:
        body.append(f'<div class="warn">{html.escape(warning)}</div>')
    body.append('<div class="tiles">' + "".join(
        f'<div class="tile"><div class="k">{html.escape(k)}</div><div class="v">{html.escape(str(v))}</div></div>'
        for k, v in tiles) + "</div>")
    if eq:
        legend = '<div class="legend"><span><i style="background:var(--s1)"></i>Strategy, net of charges</span>' + (
            f'<span><i style="background:var(--s2)"></i>{html.escape(benchmark_name)}</span>' if bm else "") + "</div>"
        body.append(f'<section class="card"><h2>Equity curve</h2>{legend}<div class="chart" id="eq"></div></section>')
    if monthly:
        body.append('<section class="card"><h2>Monthly net P&amp;L</h2><div class="chart" id="mo"></div></section>')
    data_tables = []
    for i, t in enumerate(tables):
        tid = f"t{i}"
        body.append(_table_html(tid, t["title"], t["cols"], any(c.get("pnl") for c in t["cols"])))
        data_tables.append({"id": tid, "cols": t["cols"], "rows": t["rows"]})
    data = {"equity": eq, "equity_name": "Strategy", "benchmark": bm, "benchmark_name": benchmark_name,
            "monthly": monthly, "tables": data_tables}
    path.write_text(_page(title, "".join(body), data), encoding="utf-8")


def render_sweep_index(path: Path, *, title: str, subtitle: str, cols: list[dict], rows: list[list]):
    body = (f"<h1>{html.escape(title)}</h1><p class='sub'>{html.escape(subtitle)}</p><p class='params'>"
            "Click a column to sort. 'open' shows that run's full report with every trade.</p>"
            + _table_html("t0", "All runs", cols, filterable=False))
    path.write_text(_page(title, body, {"tables": [{"id": "t0", "cols": cols, "rows": rows}]}), encoding="utf-8")
