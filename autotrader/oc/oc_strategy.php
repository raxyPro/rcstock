<?php
/**
 * Strategy test: sell at the open, buy back at the close (intraday), every trading day in a range.
 * For offset k it sells the call k strikes above ATM and the put k strikes below ATM (k = 0: the ATM straddle),
 * so ATM, ATM+1, ATM+2 ... can be compared side by side. Data: NSE F&O bhavcopy (tblfo).
 */
declare(strict_types=1);
require __DIR__ . '/oc_lib.php';

$setupError = '';
try {
    oc_table('tblfo');
} catch (Throwable $e) {
    $setupError = $e->getMessage();
}
?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Intraday Short Test</title>
<style>
:root {
  --bg: #f3f5f8; --card: #fff; --ink: #172033; --muted: #667085; --line: #e2e6ec; --soft: #f6f8fb; --soft2: #eef2f7;
  --accent: #1f5fbf; --buy: #0d8457; --buy-bg: #e3f4ec; --sell: #c2372a; --sell-bg: #fbe8e5; --sel: #fff3c4;
  --s1: #1f5fbf; --s2: #0d8457; --s3: #c2372a;
  --sans: "Segoe UI", system-ui, Roboto, Arial, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f1216; --card: #171b21; --ink: #e5e8ec; --muted: #98a1ad; --line: #2a3038; --soft: #1d2229; --soft2: #232932;
    --accent: #5b9bf0; --buy: #3ccf91; --buy-bg: #11301f; --sell: #ff6e61; --sell-bg: #3a1a17; --sel: #3d3511;
    --s1: #5b9bf0; --s2: #3ccf91; --s3: #ff6e61;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 13px/1.4 var(--sans); }
button, input, select { font: inherit; color: var(--ink); }
input, select { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 5px 7px; }
button { cursor: pointer; border: 1px solid var(--line); background: var(--soft); border-radius: 6px; padding: 5px 12px; }
button.primary { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
button.ghost { background: transparent; } button.tiny { padding: 1px 8px; font-size: 12px; }
a { color: var(--accent); text-decoration: none; } a:hover { text-decoration: underline; }
.muted { color: var(--muted); } .small { font-size: 12px; } .pos { color: var(--buy); } .neg { color: var(--sell); }
header { background: var(--card); border-bottom: 1px solid var(--line); padding: 10px 16px; display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
header h1 { font-size: 16px; margin: 0; }
main { max-width: 1500px; margin: 0 auto; padding: 12px 16px 40px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; margin-bottom: 12px; }
.card-h { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 8px 12px; border-bottom: 1px solid var(--line); }
.card-h h2 { font-size: 14px; margin: 0; } .grow { flex: 1; }
.card-b { padding: 10px 12px; }
.form { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px 12px; align-items: end; }
.form label { display: block; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-bottom: 3px; }
.form input, .form select { width: 100%; }
.form .run { display: flex; gap: 8px; }
.desc { margin-top: 8px; font-size: 12px; color: var(--muted); }
.scroll { overflow-x: auto; }
table.t { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
table.t th, table.t td { padding: 4px 8px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
table.t th { font-size: 11px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .3px; background: var(--soft); position: sticky; top: 0; }
table.t th.g { text-align: center; border-left: 2px solid var(--line); } table.t td.gl, table.t th.gl { border-left: 2px solid var(--line); }
table.t td.l, table.t th.l { text-align: left; }
table.t tbody tr { cursor: default; }
table.sum tbody tr { cursor: pointer; } table.sum tbody tr:hover td { background: var(--soft); }
table.sum tr.sel td { background: var(--sel) !important; }
.best { font-weight: 700; text-decoration: underline; text-decoration-thickness: 2px; text-underline-offset: 3px; }
.two { display: grid; grid-template-columns: 2fr 1fr; gap: 12px; }
@media (max-width: 1000px) { .two { grid-template-columns: 1fr; } }
.chart svg { width: 100%; height: 240px; display: block; }
.legend { display: flex; gap: 14px; font-size: 12px; margin: 4px 0 0; }
.legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 5px; }
.kpis { display: flex; gap: 10px; flex-wrap: wrap; }
.kpi { background: var(--soft); border-radius: 8px; padding: 6px 12px; min-width: 110px; }
.kpi .k { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .3px; } .kpi .v { font-weight: 700; font-size: 15px; font-variant-numeric: tabular-nums; }
.seg { display: inline-flex; } .seg button { border-radius: 0; margin-left: -1px; } .seg button:first-child { border-radius: 6px 0 0 6px; margin-left: 0; }
.seg button:last-child { border-radius: 0 6px 6px 0; } .seg button.on { background: var(--accent); border-color: var(--accent); color: #fff; }
.error { padding: 10px 12px; border-radius: 8px; background: var(--sell-bg); color: var(--sell); font-weight: 600; margin-bottom: 12px; }
.loading { opacity: .5; pointer-events: none; }
.days { max-height: 560px; overflow: auto; }
.exbox { margin-top: 12px; border: 1px solid var(--line); border-radius: 8px; }
.exh { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 6px 10px; background: var(--soft); border-radius: 8px 8px 0 0; }
.exlist { display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 10px; max-height: 190px; overflow-y: auto; }
.ex { display: inline-flex; align-items: center; gap: 5px; border: 1px solid var(--line); border-radius: 999px; padding: 2px 10px 2px 6px; cursor: pointer;
  font-size: 12px; user-select: none; background: var(--card); font-variant-numeric: tabular-nums; }
.ex input { margin: 0; } .ex.on { background: var(--accent); border-color: var(--accent); color: #fff; }
.ex .m { font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 4px; background: var(--soft2); color: var(--muted); }
.ex.on .m { background: rgba(255,255,255,.25); color: #fff; } .ex.live { border-style: dashed; }
.exyr { width: 100%; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-top: 2px; }
</style>
</head>
<body>
<header>
  <h1>Strategy test · sell at the open, buy back at the close</h1>
  <a href="oc.php">← option chain</a>
</header>
<main>
<?php if ($setupError !== ''): ?><div class="error"><?= h($setupError) ?></div><?php endif; ?>
  <section class="card">
    <div class="card-b">
      <div class="form">
        <div><label for="sym">Symbol</label><input id="sym" list="symList" autocomplete="off" spellcheck="false" style="text-transform:uppercase"><datalist id="symList"></datalist></div>
        <div><label for="offsets">Strikes from ATM</label><select id="offsets"><?php foreach ([0, 1, 2, 3, 4, 5, 6, 8, 10] as $n): ?><option value="<?= $n ?>" <?= $n === 5 ? 'selected' : '' ?>>ATM to +<?= $n ?></option><?php endforeach; ?></select></div>
        <div><label for="atm">ATM at the open</label><select id="atm">
          <option value="parity">call ≈ put at the open</option><option value="prev">nearest previous close</option><option value="close">nearest day's close (hindsight)</option></select></div>
        <div><label for="lots">Lots per leg</label><input id="lots" type="number" min="1" value="1"></div>
        <div><label for="cost">Charges ₹ per leg</label><input id="cost" type="number" min="0" step="5" value="0" title="brokerage + taxes per leg, round trip"></div>
        <div><label for="mindte">Skip if days to expiry &lt;</label><input id="mindte" type="number" min="0" value="0" title="0 = trade every day, including expiry day"></div>
        <div><label for="exit">Buy back at</label><select id="exit"><option value="cls">Close</option><option value="lst">LTP</option></select></div>
        <div class="run"><button class="primary" id="run">Run</button></div>
      </div>
      <div class="exbox">
        <div class="exh"><b>Expiries</b> <span class="muted small" id="exCount"></span><span class="grow"></span>
          <button class="ghost tiny" data-q="monthly">monthly</button><button class="ghost tiny" data-q="weekly">weekly</button>
          <button class="ghost tiny" data-q="done">all expired</button><button class="ghost tiny" data-q="last3">last 3 monthly</button>
          <button class="ghost tiny" data-q="none">none</button><button class="ghost tiny" id="exFresh" title="read the list again from the database">↻</button></div>
        <div id="exList" class="exlist"><span class="muted small">loading…</span></div>
      </div>
      <div class="desc">For every chosen expiry, on <b>every day it traded</b>: find the ATM strike at the open, <b>sell</b> the call <i>k</i> strikes above it and the put <i>k</i> strikes below it
        at the <b>open</b>, buy both back at the <b>close</b>. Offset 0 is the ATM straddle, +1, +2… are strangles one, two… strikes out.
        P&amp;L = (open − close) × lot × lots − charges. A leg with no trade at the open that day is left out.</div>
    </div>
  </section>

  <div id="msg"></div>

  <section class="card" id="sumCard" hidden>
    <div class="card-h"><h2>Results by strike</h2><span class="muted small" id="sumInfo"></span><span class="grow"></span>
      <span class="muted small">click a row to see its days</span></div>
    <div class="scroll"><table class="t sum" id="sumTable"></table></div>
  </section>

  <div class="two" id="detail" hidden>
    <section class="card">
      <div class="card-h"><h2 id="eqTitle">Equity curve</h2><span class="grow"></span><div class="kpis" id="kpis"></div></div>
      <div class="card-b chart"><svg id="eq" viewBox="0 0 900 240" preserveAspectRatio="none" role="img" aria-label="cumulative P&L"></svg>
        <div class="legend"><span><i style="background:var(--s1)"></i>CE + PE</span><span><i style="background:var(--s2)"></i>CE only</span><span><i style="background:var(--s3)"></i>PE only</span></div></div>
    </section>
    <section class="card">
      <div class="card-h"><h2>By days to expiry</h2><span class="muted small">CE + PE</span></div>
      <div class="scroll"><table class="t" id="dteTable"></table></div>
      <div class="card-h" style="border-top:1px solid var(--line)"><h2>By expiry</h2></div>
      <div class="scroll"><table class="t" id="expTable"></table></div>
      <div class="card-h" style="border-top:1px solid var(--line)"><h2>By weekday</h2></div>
      <div class="scroll"><table class="t" id="wdTable"></table></div>
    </section>
  </div>

  <section class="card" id="daysCard" hidden>
    <div class="card-h"><h2 id="daysTitle">Every day</h2><span class="grow"></span><button class="ghost tiny" id="csv">download CSV</button></div>
    <div class="scroll days"><table class="t" id="daysTable"></table></div>
  </section>
</main>
<script>
"use strict";
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dmy = d => d ? `${d.slice(8, 10)}-${MON[+d.slice(5, 7) - 1]}-${d.slice(2, 4)}` : "";
const wdN = d => ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][new Date(d + "T00:00:00").getDay()];
const f0 = v => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const f2 = v => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const rs = v => v === null || v === undefined ? "-" : (v < 0 ? "-₹" : "₹") + f0(Math.abs(v));
const pn = v => v > 0 ? "pos" : v < 0 ? "neg" : "";
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = { get(k, d) { try { const v = localStorage.getItem("ocs." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
                set(k, v) { try { localStorage.setItem("ocs." + k, JSON.stringify(v)); } catch { /* private window */ } } };
async function api(a, params) {
  const r = await fetch("oc_api.php?" + new URLSearchParams({ a, ...params }));
  const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
const R = { data: null, sel: 0 };
const offName = k => k === 0 ? "ATM" : `ATM ±${k}`;

// ------------------------------------------------------------------ form
const FIELDS = ["sym", "offsets", "atm", "lots", "cost", "mindte", "exit"];
const EX = { list: [], on: new Set(), sym: "" };
async function boot() {
  let meta;
  try { meta = await api("meta", {}); } catch (e) { $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; return; }
  const saved = store.get("form", {}), u = new URLSearchParams(location.search);
  $("#sym").value = (u.get("sym") || saved.sym || "NIFTY").toUpperCase();
  ["offsets", "atm", "lots", "cost", "mindte", "exit"].forEach(k => { if (saved[k] !== undefined) $("#" + k).value = saved[k]; });
  try { $("#symList").innerHTML = (await api("symbols", { dt: meta.latest })).map(s => `<option value="${esc(s)}">`).join(""); } catch { /* list is optional */ }
  const want = (u.get("exps") || "").split(",").filter(Boolean);
  await loadExpiries(want.length ? want : store.get("exps." + $("#sym").value, null));
  if (u.get("sym") && EX.on.size) run();
}
async function loadExpiries(want, fresh = false) {
  const sym = $("#sym").value.trim().toUpperCase();
  $("#exList").innerHTML = `<span class="muted small">reading the expiries of ${esc(sym)}… (the first time for a symbol can take a few seconds)</span>`;
  try { EX.list = await api("expiries", fresh ? { sym, fresh: 1 } : { sym }); }
  catch (e) { EX.list = []; $("#exList").innerHTML = `<span class="neg small">${esc(e.message)}</span>`; $("#exCount").textContent = ""; return; }
  EX.sym = sym;
  const have = new Set(EX.list.map(e => e.expdt));
  // default: the expired monthly expiries (a full life each); else whatever was chosen last time
  EX.on = new Set((want || EX.list.filter(e => e.monthly && !e.live).map(e => e.expdt)).filter(e => have.has(e)));
  if (!EX.on.size && EX.list.length) EX.on = new Set(EX.list.filter(e => !e.live).slice(-3).map(e => e.expdt));
  renderExpiries();
}
function renderExpiries() {
  if (!EX.list.length) { $("#exList").innerHTML = `<span class="muted small">no expiries for ${esc(EX.sym)}</span>`; $("#exCount").textContent = ""; return; }
  let yr = "";
  $("#exList").innerHTML = EX.list.map(e => {
    const y = e.expdt.slice(0, 4), head = y !== yr ? `<div class="exyr">${y}</div>` : ""; yr = y;
    return head + `<label class="ex ${EX.on.has(e.expdt) ? "on" : ""} ${e.live ? "live" : ""}" title="${e.days} trading days in the data, ${dmy(e.first)} → ${dmy(e.last)}${e.live ? " - still trading" : ""}">
      <input type="checkbox" value="${e.expdt}" ${EX.on.has(e.expdt) ? "checked" : ""}>${dmy(e.expdt)}${e.monthly ? ` <span class="m">M</span>` : ""} <span class="small">${e.days}d</span></label>`;
  }).join("");
  const days = EX.list.filter(e => EX.on.has(e.expdt)).reduce((a, e) => a + e.days, 0);
  $("#exCount").textContent = `${EX.on.size} of ${EX.list.length} chosen · ${days} expiry-days · M = monthly · dashed = still trading`;
  $$("#exList input").forEach(cb => cb.onchange = () => { cb.checked ? EX.on.add(cb.value) : EX.on.delete(cb.value); renderExpiries(); });
}
$$(".exh [data-q]").forEach(b => b.onclick = () => {
  const q = b.dataset.q, L = EX.list;
  const pick = q === "monthly" ? L.filter(e => e.monthly) : q === "weekly" ? L.filter(e => !e.monthly) : q === "done" ? L.filter(e => !e.live)
    : q === "last3" ? L.filter(e => e.monthly && !e.live).slice(-3) : [];
  EX.on = new Set(pick.map(e => e.expdt)); renderExpiries();
});
$("#exFresh").onclick = () => loadExpiries([...EX.on], true);
$("#sym").addEventListener("change", () => { $("#sym").value = $("#sym").value.trim().toUpperCase(); if ($("#sym").value !== EX.sym) loadExpiries(store.get("exps." + $("#sym").value, null)); });
$("#run").onclick = run;
document.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.closest(".form")) run(); });

async function run() {
  $("#sym").value = $("#sym").value.trim().toUpperCase();
  if ($("#sym").value !== EX.sym) { await loadExpiries(store.get("exps." + $("#sym").value, null)); }
  if (!EX.on.size) { $("#msg").innerHTML = `<div class="error">Tick at least one expiry.</div>`; return; }
  const p = Object.fromEntries(FIELDS.map(k => [k, $("#" + k).value.trim()]));
  const exps = [...EX.on].sort();
  store.set("form", p); store.set("exps." + p.sym, exps);
  history.replaceState(null, "", "?" + new URLSearchParams({ sym: p.sym, exps: exps.join(",") }));
  $("#msg").innerHTML = ""; document.body.classList.add("loading"); $("#run").textContent = "Running…";
  try {
    R.data = await api("strat", { sym: p.sym, exps: exps.join(","), offsets: p.offsets, atm: p.atm, lots: p.lots,
      cost: p.cost, mindte: p.mindte, basis: p.exit });
    R.sel = Math.min(R.sel, R.data.max_offset);
    render();
  } catch (e) {
    $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`;
    ["#sumCard", "#detail", "#daysCard"].forEach(s => $(s).hidden = true);
  } finally { document.body.classList.remove("loading"); $("#run").textContent = "Run"; }
}

// ------------------------------------------------------------------ stats
function series(k, leg) {                     // leg: ce | pe | both  -> [{dt, pnl}] for the days that leg traded
  return R.data.days.map(d => {
    const o = d.offsets[k]; if (!o) return null;
    const c = o.ce && o.ce.pnl !== null ? o.ce.pnl : null, p = o.pe && o.pe.pnl !== null ? o.pe.pnl : null;
    const v = leg === "ce" ? c : leg === "pe" ? p : (c === null && p === null ? null : (c || 0) + (p || 0));
    return v === null ? null : { d, pnl: v };
  }).filter(Boolean);
}
function stats(rows) {
  const n = rows.length; if (!n) return { n: 0 };
  let tot = 0, win = 0, peak = 0, dd = 0, best = -Infinity, worst = Infinity;
  for (const r of rows) {
    tot += r.pnl; if (r.pnl > 0) win++;
    best = Math.max(best, r.pnl); worst = Math.min(worst, r.pnl);
    peak = Math.max(peak, tot); dd = Math.min(dd, tot - peak);
  }
  const wins = rows.filter(r => r.pnl > 0), losses = rows.filter(r => r.pnl < 0);
  const avgW = wins.length ? wins.reduce((a, r) => a + r.pnl, 0) / wins.length : 0, avgL = losses.length ? losses.reduce((a, r) => a + r.pnl, 0) / losses.length : 0;
  return { n, tot, win: 100 * win / n, avg: tot / n, best, worst, dd, avgW, avgL };
}

// ------------------------------------------------------------------ render
function render() {
  const D = R.data, K = D.max_offset;
  const expTxt = D.exps.length === 1 ? "expiry " + dmy(D.exps[0]) : `${D.exps.length} expiries (${dmy(D.exps[0])} … ${dmy(D.exps[D.exps.length - 1])})`;
  $("#sumInfo").textContent = `${D.sym} · ${expTxt} · ${D.days.length} expiry-days ${dmy(D.from)} → ${dmy(D.to)}` +
    (D.skipped.length ? ` · ${D.skipped.length} skipped` : "") + ` · ${D.lots} lot(s)/leg` + (D.cost ? ` · ₹${D.cost} charges/leg` : "") +
    ` · buy back at ${D.exit === "lst" ? "LTP" : "close"}`;
  if (D.skipped.length) $("#msg").innerHTML = `<div class="muted small" style="margin:-4px 0 10px">Skipped: ${D.skipped.slice(0, 8).map(([d, e, w]) => `${dmy(d)} ${dmy(e)} (${esc(w)})`).join(", ")}${D.skipped.length > 8 ? " …" : ""}</div>`;
  const S = [];
  for (let k = 0; k <= K; k++) S.push({ ce: stats(series(k, "ce")), pe: stats(series(k, "pe")), both: stats(series(k, "both")) });
  const bestTot = Math.max(...S.map(s => s.both.n ? s.both.tot : -Infinity));
  const cols = s => s.n ? `<td class="gl ${pn(s.tot)}">${rs(s.tot)}</td><td>${s.win.toFixed(0)}%</td><td class="${pn(s.avg)}">${rs(s.avg)}</td><td class="neg">${rs(s.worst)}</td><td class="neg">${rs(s.dd)}</td>`
    : `<td class="gl muted" colspan="5">no trades</td>`;
  const strikeTxt = k => {
    const d = R.data.days.find(x => x.offsets[k] && x.offsets[k].ce && x.offsets[k].pe);
    return d ? `<span class="muted small">e.g. ${dmy(d.dt)}: ${f0(d.offsets[k].ce.stk)} CE / ${f0(d.offsets[k].pe.stk)} PE</span>` : "";
  };
  $("#sumTable").innerHTML = `<thead><tr><th class="l" rowspan="2">Sell</th><th rowspan="2">Expiry-days</th><th class="g" colspan="5">CE + PE</th>
      <th class="g" colspan="5">CE only</th><th class="g" colspan="5">PE only</th></tr>
      <tr>${"<th class='gl'>Total</th><th>Win</th><th>Avg/day</th><th>Worst day</th><th>Max DD</th>".repeat(3)}</tr></thead><tbody>` +
    S.map((s, k) => `<tr data-k="${k}" class="${k === R.sel ? "sel" : ""}"><td class="l"><b>${offName(k)}</b> ${k === 0 ? "straddle" : "strangle"} ${strikeTxt(k)}</td>
      <td>${s.both.n}</td>${cols(s.both).replace(`class="gl ${pn(s.both.tot)}"`, `class="gl ${pn(s.both.tot)} ${s.both.n && s.both.tot === bestTot ? "best" : ""}"`)}${cols(s.ce)}${cols(s.pe)}</tr>`).join("") + `</tbody>`;
  $$("#sumTable tbody tr").forEach(tr => tr.onclick = () => { R.sel = +tr.dataset.k; render(); });
  ["#sumCard", "#detail", "#daysCard"].forEach(s => $(s).hidden = false);
  renderDetail(S[R.sel]);
}
function renderDetail(S) {
  const k = R.sel, D = R.data;
  $("#eqTitle").textContent = `Equity curve · sell ${offName(k)}`;
  const b = S.both;
  $("#kpis").innerHTML = b.n ? [["Total", rs(b.tot), pn(b.tot)], ["Win rate", b.win.toFixed(0) + "%", ""], ["Avg win", rs(b.avgW), "pos"], ["Avg loss", rs(b.avgL), "neg"],
    ["Best", rs(b.best), "pos"], ["Max drawdown", rs(b.dd), "neg"]].map(([kk, v, c]) => `<div class="kpi"><div class="k">${kk}</div><div class="v ${c}">${v}</div></div>`).join("") : "";
  // equity curve: cumulative CE+PE, CE, PE over the traded days
  const days = D.days, W = 900, H = 240, pad = 10;
  const cum = leg => { let t = 0; return days.map(d => { const o = d.offsets[k]; const c = o?.ce?.pnl ?? null, p = o?.pe?.pnl ?? null;
    t += leg === "ce" ? (c || 0) : leg === "pe" ? (p || 0) : (c || 0) + (p || 0); return t; }); };
  const L = { both: cum("both"), ce: cum("ce"), pe: cum("pe") };
  const all = [0, ...L.both, ...L.ce, ...L.pe], lo = Math.min(...all), hi = Math.max(...all);
  const x = i => pad + (W - 2 * pad) * (days.length < 2 ? .5 : i / (days.length - 1)), y = v => H - pad - (H - 2 * pad) * (v - lo) / ((hi - lo) || 1);
  const line = (arr, c, w) => `<polyline fill="none" stroke="${c}" stroke-width="${w}" vector-effect="non-scaling-stroke" points="${arr.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}"/>`;
  $("#eq").innerHTML = `<line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="currentColor" stroke-opacity=".3" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>` +
    line(L.ce, "var(--s2)", 1.2) + line(L.pe, "var(--s3)", 1.2) + line(L.both, "var(--s1)", 2.4) +
    `<text x="${pad}" y="14" font-size="11" fill="currentColor" opacity=".6">${rs(hi)}</text><text x="${pad}" y="${H - 2}" font-size="11" fill="currentColor" opacity=".6">${rs(lo)}</text>`;
  // by DTE and weekday (CE + PE)
  const rows = series(k, "both");
  const group = (key, order) => {
    const m = new Map(); rows.forEach(r => { const g = key(r.d); if (!m.has(g)) m.set(g, []); m.get(g).push(r); });
    return [...m.entries()].sort((a, b) => order(a[0]) - order(b[0])).map(([g, rr]) => [g, stats(rr)]);
  };
  const gTable = list => `<thead><tr><th class="l"></th><th>Days</th><th>Total</th><th>Win</th><th>Avg/day</th><th>Worst</th></tr></thead><tbody>` +
    list.map(([g, s]) => `<tr><td class="l">${g}</td><td>${s.n}</td><td class="${pn(s.tot)}">${rs(s.tot)}</td><td>${s.win.toFixed(0)}%</td><td class="${pn(s.avg)}">${rs(s.avg)}</td><td class="neg">${rs(s.worst)}</td></tr>`).join("") + `</tbody>`;
  const bucket = d => d.dte >= 7 ? "7+ days" : d.dte === 0 ? "0 (expiry day)" : `${d.dte} day${d.dte > 1 ? "s" : ""}`;
  $("#dteTable").innerHTML = gTable(group(bucket, g => g.startsWith("0") ? 0 : g.startsWith("7") ? 99 : parseInt(g)));
  $("#expTable").innerHTML = gTable(group(d => dmy(d.expdt), g => {
    const m = MON.indexOf(g.slice(3, 6)); return +("20" + g.slice(7, 9)) * 10000 + m * 100 + +g.slice(0, 2); }));
  const WD = ["Mon", "Tue", "Wed", "Thu", "Fri"];
  $("#wdTable").innerHTML = gTable(group(d => wdN(d.dt), g => WD.indexOf(g)));
  // every day
  $("#daysTitle").textContent = `Every day · sell ${offName(k)}`;
  let run = 0;
  const legTd = (o, side) => !o ? `<td class="gl muted" colspan="4">-</td>` :
    `<td class="gl">${f0(o.stk)} ${side}</td><td>${f2(o.opn)}</td><td>${f2(o.ex)}</td><td class="${pn(o.pnl)}">${o.pnl === null ? `<span class="muted small">no open</span>` : rs(o.pnl)}</td>`;
  $("#daysTable").innerHTML = `<thead><tr><th class="l">Date</th><th class="l">Expiry</th><th>DTE</th><th>Prev close</th><th>Close</th><th>ATM</th>
      <th class="g" colspan="4">Call sold</th><th class="g" colspan="4">Put sold</th><th class="g">Day</th><th>Cumulative</th></tr>
      <tr><th></th><th></th><th></th><th></th><th></th><th></th><th class="gl">strike</th><th>open</th><th>${D.exit === "lst" ? "ltp" : "close"}</th><th>P&amp;L</th>
      <th class="gl">strike</th><th>open</th><th>${D.exit === "lst" ? "ltp" : "close"}</th><th>P&amp;L</th><th class="gl"></th><th></th></tr></thead><tbody>` +
    days.map(d => {
      const o = d.offsets[k] || {}, c = o.ce, p = o.pe;
      const v = (c?.pnl ?? null) === null && (p?.pnl ?? null) === null ? null : (c?.pnl || 0) + (p?.pnl || 0);
      if (v !== null) run += v;
      return `<tr><td class="l"><a href="oc.php?sym=${encodeURIComponent(D.sym)}&dt=${d.dt}" title="open this day's chain">${dmy(d.dt)}</a> <span class="muted small">${wdN(d.dt)}</span></td>
        <td class="l">${dmy(d.expdt)}</td><td>${d.dte}</td><td>${f2(d.prev_spot)}</td><td>${f2(d.spot)}</td>
        <td title="ATM found by ${d.atm_by === "parity" ? "call ≈ put at the open" : d.atm_by === "prev" ? "the previous close" : "the day's close"}">${f0(d.atm)}${d.atm_by !== D.atm ? "*" : ""}</td>
        ${legTd(c, "CE")}${legTd(p, "PE")}<td class="gl ${pn(v)}"><b>${rs(v)}</b></td><td class="${pn(run)}">${rs(run)}</td></tr>`;
    }).join("") + `</tbody>`;
}
$("#csv").onclick = () => {
  const D = R.data, k = R.sel; if (!D) return;
  const head = ["date", "expiry", "dte", "prev_close", "close", "atm", "ce_strike", "ce_open", "ce_exit", "ce_pnl", "pe_strike", "pe_open", "pe_exit", "pe_pnl", "day_pnl"];
  const lines = [head.join(",")].concat(D.days.map(d => {
    const o = d.offsets[k] || {}, c = o.ce || {}, p = o.pe || {};
    const v = (c.pnl ?? null) === null && (p.pnl ?? null) === null ? "" : (c.pnl || 0) + (p.pnl || 0);
    return [d.dt, d.expdt, d.dte, d.prev_spot ?? "", d.spot ?? "", d.atm, c.stk ?? "", c.opn ?? "", c.ex ?? "", c.pnl ?? "", p.stk ?? "", p.opn ?? "", p.ex ?? "", p.pnl ?? "", v].join(",");
  }));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
  a.download = `short_${D.sym}_${offName(k).replace(/\W+/g, "")}_${D.from}_${D.to}.csv`; a.click();
};
boot();
</script>
</body>
</html>
