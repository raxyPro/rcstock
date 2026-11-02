<?php
/**
 * Trade log - create trades with cash / future / option legs (buy or sell), follow them day by day with an automatic
 * remark plus your own, close legs by hand (the trade closes with its last leg), record lessons and see which
 * strategies work.  Start: trade.bat (or oc.bat) -> http://localhost:8090/trade.php
 * Data: tbltradelog, tbltradelog_leg, tbltradelog_day in rcstock; prices from tblfo and the market module's price_daily.
 */
declare(strict_types=1);
require __DIR__ . DIRECTORY_SEPARATOR . 'trade_lib.php';
$err = '';
try { tl_setup(); oc_table('tblfo'); } catch (Throwable $e) { $err = $e->getMessage(); }
?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trade Log</title>
<style>
:root {
  --bg:#f4f6f9; --card:#fff; --ink:#18202b; --muted:#6b7684; --line:#e3e7ed; --soft:#f0f3f7; --soft2:#e8edf3;
  --accent:#2f6fde; --accent-bg:#e8f0fd; --pos:#0f9d63; --pos-bg:#e5f6ee; --neg:#d7443a; --neg-bg:#fdecea;
  --warn:#b7791f; --warn-bg:#fdf3e1; --shadow:0 1px 2px rgba(16,24,40,.05),0 1px 3px rgba(16,24,40,.06);
  --sans:"Inter","Segoe UI",system-ui,Roboto,Arial,sans-serif; --r:10px;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg:#0e1116; --card:#161b22; --ink:#e6e9ee; --muted:#8b95a3; --line:#262d37; --soft:#1b2129; --soft2:#232a34;
  --accent:#5b9bf0; --accent-bg:#1a2a42; --pos:#3ccf91; --pos-bg:#12301f; --neg:#ff6e61; --neg-bg:#3a1a17; --warn:#f0b04a; --warn-bg:#3a2a10;
  --shadow:none; } }
:root[data-theme="dark"] {
  --bg:#0e1116; --card:#161b22; --ink:#e6e9ee; --muted:#8b95a3; --line:#262d37; --soft:#1b2129; --soft2:#232a34;
  --accent:#5b9bf0; --accent-bg:#1a2a42; --pos:#3ccf91; --pos-bg:#12301f; --neg:#ff6e61; --neg-bg:#3a1a17; --warn:#f0b04a; --warn-bg:#3a2a10; --shadow:none; }
* { box-sizing:border-box; } [hidden] { display:none !important; }
html,body { margin:0; background:var(--bg); color:var(--ink); font:13.5px/1.45 var(--sans); }
a { color:var(--accent); text-decoration:none; } a:hover { text-decoration:underline; }
button,input,select,textarea { font:inherit; color:var(--ink); }
input,select,textarea { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:6px 9px; min-width:0; }
input:focus,select:focus,textarea:focus { outline:2px solid var(--accent-bg); border-color:var(--accent); }
textarea { width:100%; resize:vertical; min-height:58px; }
button { cursor:pointer; border:1px solid var(--line); background:var(--card); border-radius:8px; padding:6px 12px; white-space:nowrap; }
button:hover:not(:disabled) { border-color:var(--muted); } button:disabled { opacity:.45; cursor:default; }
button.primary { background:var(--accent); border-color:var(--accent); color:#fff; font-weight:600; }
button.ghost { background:transparent; border-color:transparent; } button.ghost:hover { background:var(--soft); }
button.sm { padding:3px 9px; font-size:12.5px; } button.danger { color:var(--neg); }
.num { font-variant-numeric:tabular-nums; } .muted { color:var(--muted); } .small { font-size:12px; } .right { text-align:right; }
.pos { color:var(--pos); } .neg { color:var(--neg); } .b { font-weight:600; }
header.top { position:sticky; top:0; z-index:20; background:var(--card); border-bottom:1px solid var(--line); }
.topbar { max-width:1400px; margin:0 auto; display:flex; align-items:center; gap:14px; padding:10px 16px; flex-wrap:wrap; }
.brand { font-weight:750; font-size:16px; letter-spacing:-.2px; display:flex; align-items:center; gap:8px; }
.brand i { width:22px; height:22px; border-radius:6px; background:linear-gradient(135deg,var(--accent),#7c5cff); display:inline-block; }
nav.tabs { display:flex; gap:2px; } nav.tabs a { padding:6px 12px; border-radius:8px; color:var(--muted); font-weight:550; }
nav.tabs a.on { background:var(--accent-bg); color:var(--accent); } nav.tabs a:hover { text-decoration:none; color:var(--ink); }
.spacer { flex:1; } .asof { color:var(--muted); font-size:12px; }
main { max-width:1400px; margin:0 auto; padding:16px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:var(--r); box-shadow:var(--shadow); }
.card > h3, .card .hd { margin:0; padding:12px 14px; font-size:13.5px; font-weight:650; border-bottom:1px solid var(--line); display:flex; align-items:center; gap:8px; }
.card .bd { padding:12px 14px; }
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:14px; }
.kpi { padding:11px 14px; } .kpi .l { color:var(--muted); font-size:11.5px; text-transform:uppercase; letter-spacing:.4px; }
.kpi .v { font-size:20px; font-weight:700; margin-top:2px; font-variant-numeric:tabular-nums; } .kpi .s { font-size:12px; color:var(--muted); }
.filters { display:flex; flex-wrap:wrap; gap:8px; align-items:center; padding:10px 12px; margin-bottom:12px; }
.filters label { font-size:12px; color:var(--muted); display:flex; align-items:center; gap:5px; }
.seg { display:inline-flex; border:1px solid var(--line); border-radius:8px; overflow:hidden; background:var(--card); }
.seg button { border:0; border-radius:0; padding:5px 11px; background:transparent; }
.seg button + button { border-left:1px solid var(--line); } .seg button.on { background:var(--accent); color:#fff; }
.seg.b button.on[data-v="B"] { background:var(--pos); } .seg.b button.on[data-v="S"] { background:var(--neg); }
table.t { width:100%; border-collapse:collapse; } .tw { overflow-x:auto; }
table.t th { text-align:left; font-size:11.5px; text-transform:uppercase; letter-spacing:.35px; color:var(--muted); font-weight:600; padding:8px 10px; border-bottom:1px solid var(--line); white-space:nowrap; background:var(--card); position:sticky; top:0; }
table.t td { padding:8px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
table.t tr:last-child td { border-bottom:0; } table.t tr.click { cursor:pointer; } table.t tr.click:hover td { background:var(--soft); }
table.t th.r, table.t td.r { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
.pill { display:inline-block; padding:1px 8px; border-radius:20px; font-size:11.5px; font-weight:600; background:var(--soft2); color:var(--muted); }
.pill.OPEN { background:var(--accent-bg); color:var(--accent); } .pill.CLOSED { background:var(--soft2); }
.pill.B { background:var(--pos-bg); color:var(--pos); } .pill.S { background:var(--neg-bg); color:var(--neg); }
.pill.warn { background:var(--warn-bg); color:var(--warn); }
.tag { display:inline-block; padding:0 7px; border-radius:5px; background:var(--soft2); font-size:11.5px; margin:1px 3px 1px 0; }
.sub { color:var(--muted); font-size:12px; }
.empty { padding:40px 20px; text-align:center; color:var(--muted); }
.empty b { display:block; color:var(--ink); font-size:15px; margin-bottom:4px; }
.grid2 { display:grid; grid-template-columns:minmax(0,1fr) 340px; gap:14px; align-items:start; }
.grid2b { display:grid; grid-template-columns:1fr 1fr; gap:14px; align-items:start; }
@media (max-width:980px) { .grid2,.grid2b { grid-template-columns:1fr; } }
.thead { display:flex; align-items:flex-start; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
.thead h1 { margin:0; font-size:21px; letter-spacing:-.3px; } .thead .meta { color:var(--muted); margin-top:3px; }
.back { color:var(--muted); font-size:12.5px; display:inline-block; margin-bottom:6px; }
.day { padding:12px 14px; border-bottom:1px solid var(--line); display:grid; grid-template-columns:110px minmax(0,1fr); gap:12px; }
.day:last-child { border-bottom:0; }
.day .dd { font-weight:650; } .day .pl { font-size:16px; font-weight:700; font-variant-numeric:tabular-nums; }
.day .auto { color:var(--ink); opacity:.88; margin-bottom:6px; }
.day .rng { display:flex; gap:10px; font-size:12px; color:var(--muted); margin-bottom:4px; flex-wrap:wrap; }
.day textarea { min-height:38px; font-size:13px; background:var(--soft); border-color:transparent; }
.day textarea:focus { background:var(--card); border-color:var(--accent); }
.saved { font-size:11.5px; color:var(--pos); margin-left:6px; }
.stars button { border:0; background:none; padding:0 2px; font-size:19px; color:var(--line); } .stars button.on { color:#f5b301; }
.field { display:flex; flex-direction:column; gap:4px; margin-bottom:10px; } .field > span { font-size:12px; color:var(--muted); font-weight:550; }
.row { display:flex; gap:10px; } .row > * { flex:1; }
.chips { display:flex; gap:6px; flex-wrap:wrap; margin-top:5px; }
.chip { font-size:12px; padding:2px 8px; border-radius:20px; border:1px solid var(--line); background:var(--soft); cursor:pointer; }
.chip:hover { border-color:var(--accent); color:var(--accent); }
.note { padding:8px 10px; border-radius:8px; background:var(--soft); font-size:12.5px; color:var(--muted); }
.note.warn { background:var(--warn-bg); color:var(--warn); }
dialog { border:0; border-radius:14px; padding:0; width:min(560px,94vw); background:var(--card); color:var(--ink); box-shadow:0 20px 60px rgba(0,0,0,.25); }
dialog::backdrop { background:rgba(10,15,25,.45); }
dialog .mh { padding:14px 18px; border-bottom:1px solid var(--line); font-weight:700; font-size:15px; display:flex; align-items:center; }
dialog .mb { padding:16px 18px; max-height:72vh; overflow:auto; } dialog .mf { padding:12px 18px; border-top:1px solid var(--line); display:flex; gap:8px; justify-content:flex-end; }
.toast { position:fixed; bottom:18px; left:50%; transform:translateX(-50%); background:var(--ink); color:var(--bg); padding:9px 16px; border-radius:9px; z-index:99; font-weight:550; box-shadow:0 6px 20px rgba(0,0,0,.2); }
.toast.err { background:var(--neg); color:#fff; }
.bar-h { height:8px; border-radius:4px; background:var(--soft2); position:relative; min-width:80px; }
.bar-h i { position:absolute; top:0; bottom:0; border-radius:4px; }
svg text { fill:var(--muted); font:11px var(--sans); }
.chartwrap { position:relative; } .tip { position:absolute; pointer-events:none; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:7px 9px; font-size:12px; box-shadow:0 6px 18px rgba(0,0,0,.12); white-space:nowrap; z-index:5; }
.lesson { padding:12px 14px; border-bottom:1px solid var(--line); } .lesson:last-child { border-bottom:0; }
.lesson .lt { white-space:pre-wrap; margin-top:5px; }
.legx td { font-size:13px; } .legx .lbl { font-weight:600; }
kbd { font:11px var(--sans); border:1px solid var(--line); border-bottom-width:2px; border-radius:4px; padding:0 4px; color:var(--muted); }
.errbox { margin:16px; padding:12px 14px; border-radius:8px; background:var(--neg-bg); color:var(--neg); font-weight:600; }
</style>
</head>
<body>
<header class="top"><div class="topbar">
  <div class="brand"><i></i>Trade Log</div>
  <nav class="tabs"><a href="#/" data-tab="list">Trades</a><a href="#/insights" data-tab="insights">Insights</a><a href="#/lessons" data-tab="lessons">Lessons &amp; notes</a></nav>
  <div class="spacer"></div>
  <span class="asof" id="asof"></span>
  <button class="ghost" id="themeBtn" title="Light / dark" style="font-size:16px">☾</button>
  <button class="primary" id="newBtn" title="New trade (N)">+ New trade</button>
</div></header>
<?php if ($err): ?><div class="errbox"><?= h($err) ?></div><?php endif; ?>
<main id="app"></main>

<datalist id="dl-strategy"></datalist><datalist id="dl-broker"></datalist><datalist id="dl-sym"></datalist>

<dialog id="dlg"><form method="dialog" id="dlgForm"><div class="mh" id="dlgTitle"></div><div class="mb" id="dlgBody"></div>
  <div class="mf"><span class="spacer" id="dlgLeft" style="flex:1"></span><button value="cancel" formnovalidate class="ghost">Cancel</button><button value="ok" class="primary" id="dlgOk">Save</button></div></form></dialog>
<script>
"use strict";
const API = "trade_api.php";
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const N = v => (v === null || v === undefined || v === "") ? null : Number(v);
const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const dmy = d => { if (!d) return ""; const [y, m, dd] = String(d).slice(0, 10).split("-"); return `${dd}-${MON[+m - 1]}-${y.slice(2)}`; };
const fmt = (v, dec = 0) => N(v) === null ? "–" : Number(v).toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const px = v => N(v) === null ? "–" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 });
const inr = (v, sign = true) => { if (N(v) === null) return "–"; const x = Math.round(Number(v)); return (x < 0 ? "−" : (sign && x > 0 ? "+" : "")) + "₹" + Math.abs(x).toLocaleString("en-IN"); };
const cls = v => N(v) === null ? "" : (Number(v) > 0 ? "pos" : Number(v) < 0 ? "neg" : "");
const plSpan = (v, extra = "") => `<span class="num ${cls(v)} ${extra}">${inr(v)}</span>`;
const today = () => new Date().toISOString().slice(0, 10);
const store = { get(k, d) { try { const v = localStorage.getItem("tl." + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
                set(k, v) { try { localStorage.setItem("tl." + k, JSON.stringify(v)); } catch (e) {} } };
const PRESETS = ["Long Straddle","Short Straddle","Long Strangle","Short Strangle","Bull Call Spread","Bear Put Spread","Iron Condor","Iron Fly",
  "Covered Call","Protective Put","Calendar Spread","Ratio Spread","Future Long","Future Short","Cash Long","Option Buy","Option Sell","Hedge"];

async function api(a, params = {}, body = null) {
  const q = new URLSearchParams({ a, ...Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)) });
  const r = await fetch(API + "?" + q, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  let j; try { j = await r.json(); } catch (e) { throw new Error("Server error (" + r.status + ") - is PHP / MySQL running?"); }
  if (!j.ok) throw new Error(j.error || "Request failed");
  return j.data;
}
function toast(msg, err = false) {
  const t = document.createElement("div"); t.className = "toast" + (err ? " err" : ""); t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), err ? 5000 : 2200);
}
const S = { meta: null, filters: store.get("filters", { status: "OPEN" }), ins: store.get("ins", {}) };

// ------------------------------------------------------------------ dialog
let dlgHandler = null;
function openDialog({ title, body, ok = "Save", left = "", onOk, onOpen }) {
  $("#dlgTitle").innerHTML = title; $("#dlgBody").innerHTML = body; $("#dlgOk").textContent = ok; $("#dlgLeft").innerHTML = left;
  dlgHandler = onOk; $("#dlg").showModal(); onOpen && onOpen($("#dlgBody"));
  const f = $("#dlgBody input:not([type=hidden]), #dlgBody select, #dlgBody textarea"); f && f.focus();
}
$("#dlgForm").addEventListener("submit", async ev => {
  if (ev.submitter && ev.submitter.value === "cancel") return;
  ev.preventDefault();
  const btn = $("#dlgOk"); btn.disabled = true;
  try { if (dlgHandler && (await dlgHandler($("#dlgBody"))) !== false) $("#dlg").close(); }
  catch (e) { toast(e.message, true); } finally { btn.disabled = false; }
});
const fv = (root, name) => { const el = root.querySelector(`[name="${name}"]`); return el ? el.value.trim() : ""; };

// ------------------------------------------------------------------ boot / router
async function loadMeta() {
  S.meta = await api("meta");
  $("#asof").textContent = S.meta.latest ? "Data up to " + dmy(S.meta.latest) : "";
  const strat = [...new Set([...S.meta.strategies, ...PRESETS])];
  $("#dl-strategy").innerHTML = strat.map(s => `<option value="${esc(s)}">`).join("");
  $("#dl-broker").innerHTML = S.meta.brokers.map(s => `<option value="${esc(s)}">`).join("");
}
function route() {
  const h = location.hash.replace(/^#\/?/, "");
  const [p, id] = h.split("/");
  $$("nav.tabs a").forEach(a => a.classList.toggle("on", a.dataset.tab === (p === "t" || !p ? "list" : p)));
  if (p === "t" && id) return viewTrade(+id);
  if (p === "insights") return viewInsights();
  if (p === "lessons") return viewLessons();
  return viewList();
}
window.addEventListener("hashchange", route);
$("#newBtn").onclick = () => tradeDialog();
$("#themeBtn").onclick = () => { const r = document.documentElement; const dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  r.dataset.theme = dark ? "light" : "dark"; store.set("theme", r.dataset.theme); };
if (store.get("theme")) document.documentElement.dataset.theme = store.get("theme");
document.addEventListener("keydown", e => {
  if (e.target.closest("input,textarea,select,dialog")) return;
  if (e.key === "n" || e.key === "N") { e.preventDefault(); tradeDialog(); }
  if (e.key === "/") { const s = $("#f-q"); if (s) { e.preventDefault(); s.focus(); } }
});
const loading = () => { $("#app").innerHTML = `<div class="empty">Loading…</div>`; };
const showErr = e => { $("#app").innerHTML = `<div class="errbox">${esc(e.message)}</div>`; };

// ------------------------------------------------------------------ trade list
function optList(arr, sel, all = "All") { return `<option value="">${all}</option>` + arr.map(v => `<option ${v === sel ? "selected" : ""}>${esc(v)}</option>`).join(""); }
async function viewList() {
  const F = S.filters;
  $("#app").innerHTML = `
  <div class="kpis" id="kpis"></div>
  <div class="card filters">
    <input id="f-q" placeholder="Search name, symbol, lesson…  /" value="${esc(F.q || "")}" style="width:230px">
    <div class="seg" id="f-status">${["OPEN","CLOSED","ALL"].map(s => `<button type="button" data-v="${s}" class="${(F.status || "ALL") === s ? "on" : ""}">${s[0] + s.slice(1).toLowerCase()}</button>`).join("")}</div>
    <select id="f-strategy">${optList(S.meta.strategies, F.strategy, "All strategies")}</select>
    <select id="f-broker">${optList(S.meta.brokers, F.broker, "All brokers")}</select>
    <label>Start <input type="date" id="f-start_from" value="${F.start_from || ""}"> – <input type="date" id="f-start_to" value="${F.start_to || ""}"></label>
    <label>End <input type="date" id="f-end_from" value="${F.end_from || ""}"> – <input type="date" id="f-end_to" value="${F.end_to || ""}"></label>
    <span class="spacer" style="flex:1"></span>
    <button class="ghost sm" id="f-reset">Reset</button>
    <button class="sm" id="f-csv" title="One row per trade">CSV</button>
    <button class="sm primary" id="f-export" title="Trades + legs + daily journal for the trades shown, as CSV files in one zip">⤓ Export all</button>
  </div>
  <div class="card"><div class="tw" id="list"><div class="empty">Loading…</div></div></div>`;
  const apply = () => { store.set("filters", S.filters); loadList(); };
  let tm; $("#f-q").oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S.filters.q = e.target.value; apply(); }, 250); };
  $$("#f-status button").forEach(b => b.onclick = () => { S.filters.status = b.dataset.v; $$("#f-status button").forEach(x => x.classList.toggle("on", x === b)); apply(); });
  ["strategy","broker","start_from","start_to","end_from","end_to"].forEach(k => $("#f-" + k).onchange = e => { S.filters[k] = e.target.value; apply(); });
  $("#f-reset").onclick = () => { S.filters = { status: "OPEN" }; store.set("filters", S.filters); viewList(); };
  $("#f-csv").onclick = () => { location.href = API + "?" + new URLSearchParams({ a: "csv", ...S.filters }); };
  $("#f-export").onclick = () => { location.href = API + "?" + new URLSearchParams({ a: "export", ...S.filters }); toast("Exporting trades, legs and daily journal…"); };
  loadList();
}
async function loadList() {
  let d;
  try { d = await api("list", S.filters); } catch (e) { $("#list").innerHTML = `<div class="errbox">${esc(e.message)}</div>`; return; }
  const s = d.summary;
  $("#kpis").innerHTML = [
    ["Open trades", s.open, `${s.trades} in this view`],
    ["Open P&L", plSpan(s.open_pl), "marked at the last close"],
    ["Booked P&L", plSpan(s.booked), `${s.closed} closed`],
    ["Win rate", s.win_rate === null ? "–" : s.win_rate + "%", `${s.wins} won · ${s.losses} lost`],
    ["Profit factor", s.profit_factor ?? "–", `avg win ${inr(s.avg_win, false)} · loss ${inr(s.avg_loss, false)}`],
    ["Avg days held", s.avg_days ?? "–", s.avg_gave_back ? `gave back ${inr(s.avg_gave_back, false)} from peak` : ""],
  ].map(([l, v, sub]) => `<div class="card kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${sub}</div></div>`).join("");
  if (!d.rows.length) {
    $("#list").innerHTML = `<div class="empty"><b>No trades here yet</b>Create one with <kbd>N</kbd> or the “+ New trade” button, then add its legs.</div>`;
    return;
  }
  $("#list").innerHTML = `<table class="t"><thead><tr><th>Trade</th><th>Strategy</th><th>Broker</th><th>Legs</th><th>Start</th><th>End</th><th class="r">Days</th>
    <th class="r">Day</th><th class="r">P&amp;L</th><th class="r">Peak / Worst</th><th>Status</th><th>Latest note</th></tr></thead><tbody>` +
    d.rows.map(r => `<tr class="click" data-id="${r.id}">
      <td><div class="b">${esc(r.name)}</div><div class="sub">${esc(r.syms || "no legs yet")}${r.tags ? " · " + r.tags.split(",").map(t => `<span class="tag">${esc(t.trim())}</span>`).join("") : ""}</div></td>
      <td>${esc(r.strategy)}</td><td>${esc(r.broker)}</td>
      <td class="num">${r.legs}${+r.open_legs && r.status === "OPEN" ? ` <span class="sub">(${r.open_legs} open)</span>` : ""}</td>
      <td class="num">${dmy(r.start_dt)}</td><td class="num">${dmy(r.end_dt)}</td><td class="r">${r.days ?? ""}</td>
      <td class="r">${r.status === "OPEN" ? plSpan(r.day_pl) : ""}</td>
      <td class="r b">${plSpan(r.pl)}${r.ret !== null ? `<div class="sub">${r.ret}%</div>` : ""}</td>
      <td class="r small">${plSpan(r.pl_high)}<br>${plSpan(r.pl_low)}</td>
      <td><span class="pill ${r.status}">${r.status === "OPEN" ? "Open" : "Closed"}</span></td>
      <td class="sub" style="max-width:260px">${esc((r.last_note || "").slice(0, 120))}</td></tr>`).join("") + `</tbody></table>`;
  $$("#list tr.click").forEach(tr => tr.onclick = () => location.hash = "#/t/" + tr.dataset.id);
}

// ------------------------------------------------------------------ new / edit trade
function tradeDialog(t = null) {
  openDialog({
    title: t ? "Edit trade" : "New trade",
    body: `
      <label class="field"><span>Trade name (unique)</span><input name="name" required maxlength="120" value="${esc(t?.name)}" placeholder="e.g. NIFTY Nov straddle 24800"></label>
      <div class="row">
        <label class="field"><span>Broker / account</span><input name="broker" list="dl-broker" value="${esc(t?.broker)}" placeholder="ic-rax, dhan, zerodha…"></label>
        <label class="field"><span>Strategy</span><input name="strategy" list="dl-strategy" value="${esc(t?.strategy)}" placeholder="Long Straddle…"></label>
      </div>
      <label class="field"><span>Description / plan — why this trade, entry logic, exit plan</span><textarea name="description" rows="3">${esc(t?.description)}</textarea></label>
      <div class="row">
        <label class="field"><span>Capital / margin ₹ <i class="muted">(for return %)</i></span><input name="capital" inputmode="decimal" value="${t?.capital ?? ""}"></label>
        <label class="field"><span>Max loss ₹</span><input name="max_loss" inputmode="decimal" value="${t?.max_loss ?? ""}"></label>
        <label class="field"><span>Target ₹</span><input name="target" inputmode="decimal" value="${t?.target ?? ""}"></label>
      </div>
      <label class="field"><span>Tags <i class="muted">(comma separated: event, expiry-day, earnings…)</i></span><input name="tags" value="${esc(t?.tags)}"></label>
      <div class="note">Max loss and target are checked every day against the P&amp;L range and flagged in the daily remark.</div>`,
    ok: t ? "Save" : "Create & add legs",
    onOk: async b => {
      const body = { id: t?.id || 0 };
      ["name","broker","strategy","description","capital","max_loss","target","tags"].forEach(k => body[k] = fv(b, k));
      const r = await api("save_trade", {}, body);
      await loadMeta();
      toast(t ? "Trade saved" : "Trade created");
      if (t) route(); else { location.hash = "#/t/" + r.id; setTimeout(() => legDialog(r.id), 350); }
    },
  });
}
</script>
<script>
// ------------------------------------------------------------------ one trade
let CUR = null;
async function viewTrade(id, keepScroll = false) {
  const y = window.scrollY;
  if (!keepScroll) loading();
  let d; try { d = await api("get", { id }); } catch (e) { return showErr(e); }
  CUR = d;
  const t = d.trade, legs = d.legs, days = d.days;
  const gave = N(t.pl_high) !== null && N(t.pl) !== null ? Math.max(0, t.pl_high - t.pl) : null;
  const ret = t.capital && +t.capital > 0 && N(t.pl) !== null ? (t.pl / t.capital * 100).toFixed(2) + "%" : "–";
  const openLegs = legs.filter(l => !l.exit_dt).length, expired = legs.filter(l => l.expired);
  $("#app").innerHTML = `
  <a href="#/" class="back">← All trades</a>
  <div class="thead">
    <div style="flex:1;min-width:260px"><h1>${esc(t.name)} <span class="pill ${t.status}" style="vertical-align:middle">${t.status === "OPEN" ? "Open" : "Closed"}</span></h1>
      <div class="meta">${[t.strategy, t.broker].filter(Boolean).map(esc).join(" · ") || "no strategy / broker"}
        ${t.start_dt ? ` · ${dmy(t.start_dt)} → ${t.end_dt ? dmy(t.end_dt) : "now"}` : ""}${t.days !== null ? ` · ${t.days} days` : ""}
        ${t.tags ? " · " + t.tags.split(",").map(x => `<span class="tag">${esc(x.trim())}</span>`).join("") : ""}</div>
      ${t.description ? `<div style="margin-top:8px;white-space:pre-wrap;max-width:900px">${esc(t.description)}</div>` : ""}
    </div>
    <button id="t-edit">Edit</button><button class="primary" id="t-leg">+ Add leg</button>
  </div>
  ${expired.length ? `<div class="note warn" style="margin-bottom:12px">⚠ ${expired.map(l => esc(l.label)).join(", ")} ${expired.length > 1 ? "have" : "has"} expired and ${expired.length > 1 ? "are" : "is"} still open — close at the expiry settlement price.</div>` : ""}
  <div class="kpis">
    ${[["P&L", plSpan(t.pl), t.status === "OPEN" ? "at the last close" : "booked"],
       ["Peak", plSpan(t.pl_high), "best seen (day highs)"], ["Worst", plSpan(t.pl_low), "deepest drawdown"],
       ["Gave back", gave === null ? "–" : inr(-gave), "from the peak"], ["Return", ret, t.capital ? "on " + inr(t.capital, false) : "set capital to see"],
       ["Legs", `${legs.length}`, `${openLegs} open`],
       ...(t.max_loss || t.target ? [["Plan", `<span class="small">${t.max_loss ? "SL " + inr(-t.max_loss) : ""} ${t.target ? " · T " + inr(t.target) : ""}</span>`, "max loss · target"]] : [])]
      .map(([l, v, s]) => `<div class="card kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s}</div></div>`).join("")}
  </div>
  <div class="card" style="margin-bottom:14px"><div class="hd">P&amp;L by day <span class="sub" style="font-weight:400">line = close, band = day high/low</span></div><div class="bd chartwrap" id="chart"></div></div>
  <div class="card" style="margin-bottom:14px"><div class="hd">Legs</div><div class="tw" id="legs"></div></div>
  <div class="grid2">
    <div class="card"><div class="hd">Daily journal <span class="sub" style="font-weight:400">auto remark from end-of-day data + your remark (saves when you leave the box)</span>
      <span style="flex:1"></span><button class="ghost sm" id="j-order">${store.get("jasc", false) ? "Oldest first" : "Newest first"}</button></div><div id="journal"></div></div>
    <div class="card"><div class="hd">Review &amp; lessons</div><div class="bd" id="lessonBox"></div></div>
  </div>
  <div style="margin-top:18px;display:flex;gap:8px"><button class="ghost sm danger" id="t-del">Delete trade</button>
    <button class="ghost sm" id="t-rebuild">Recalculate</button><span class="sub" style="align-self:center">Prices up to ${dmy(d.latest)}</span></div>`;
  $("#t-edit").onclick = () => tradeDialog(t);
  $("#t-leg").onclick = () => legDialog(t.id);
  $("#t-del").onclick = async () => { if (!confirm(`Delete "${t.name}" with all its legs and remarks?`)) return; await api("delete_trade", {}, { id: t.id }); await loadMeta(); toast("Deleted"); location.hash = "#/"; };
  $("#t-rebuild").onclick = async () => { await api("rebuild", {}, { id: t.id }); viewTrade(t.id, true); toast("Recalculated"); };
  $("#j-order").onclick = () => { store.set("jasc", !store.get("jasc", false)); viewTrade(t.id, true); };
  drawChart($("#chart"), days.filter(x => N(x.close_pl) !== null), legs);
  renderLegs(legs, t);
  renderJournal(days, t);
  renderLessons(t);
  if (keepScroll) window.scrollTo(0, y);
}

function renderLegs(legs, t) {
  if (!legs.length) { $("#legs").innerHTML = `<div class="empty"><b>No legs yet</b>Add the first leg — cash, future or option, buy or sell.</div>`; return; }
  $("#legs").innerHTML = `<table class="t legx"><thead><tr><th></th><th>Instrument</th><th class="r">Qty</th><th>Entry</th><th class="r">Entry px</th>
    <th>Exit / last</th><th class="r">Px</th><th class="r">P&amp;L</th><th>Remark</th><th></th></tr></thead><tbody>` +
    legs.map(l => {
      const qty = l.kind === "CASH" ? fmt(l.qty) : `${+l.lots} × ${l.lot}`;
      const closed = !!l.exit_dt;
      return `<tr><td><span class="pill ${l.side}">${l.side === "B" ? "BUY" : "SELL"}</span></td>
        <td><span class="lbl">${esc(l.label.slice(2))}</span><div class="sub">${{ CASH: "Cash", FUT: "Future", OPT: "Option" }[l.kind]}${l.expired ? ' · <span class="pill warn">expired</span>' : ""}</div></td>
        <td class="r num">${qty}<div class="sub">${fmt(l.qty)} units</div></td>
        <td class="num">${dmy(l.entry_dt)}</td><td class="r">${px(l.entry_px)}</td>
        <td class="num">${closed ? `<b>closed</b> ${dmy(l.exit_dt)}` : `<span class="muted">last</span> ${dmy(l.last_dt)}`}</td>
        <td class="r">${px(closed ? l.exit_px : l.last_px)}</td>
        <td class="r b">${plSpan(l.pl)}</td>
        <td class="sub" style="max-width:240px">${esc(l.remark)}</td>
        <td class="right" style="white-space:nowrap">${closed ? `<button class="sm ghost" data-reopen="${l.id}">Reopen</button>` : `<button class="sm" data-close="${l.id}">Close</button>`}
          <button class="sm ghost" data-edit="${l.id}">Edit</button><button class="sm ghost danger" data-del="${l.id}" title="Delete leg">✕</button></td></tr>`;
    }).join("") + `</tbody></table>`;
  const leg = id => legs.find(x => x.id == id);
  $$("#legs [data-close]").forEach(b => b.onclick = () => closeDialog(leg(b.dataset.close)));
  $$("#legs [data-edit]").forEach(b => b.onclick = () => legDialog(t.id, leg(b.dataset.edit)));
  $$("#legs [data-reopen]").forEach(b => b.onclick = async () => { await api("reopen_leg", {}, { id: b.dataset.reopen }); toast("Leg reopened"); viewTrade(t.id, true); });
  $$("#legs [data-del]").forEach(b => b.onclick = async () => { if (!confirm("Delete leg " + leg(b.dataset.del).label + "?")) return;
    await api("delete_leg", {}, { id: b.dataset.del }); toast("Leg deleted"); viewTrade(t.id, true); });
}

function renderJournal(days, t) {
  if (!days.length) { $("#journal").innerHTML = `<div class="empty">Daily rows appear once the trade has a leg.</div>`; return; }
  const list = store.get("jasc", false) ? days : [...days].reverse();
  $("#journal").innerHTML = list.map(d => `<div class="day">
    <div><div class="dd">${dmy(d.dt)}</div><div class="pl ${cls(d.close_pl)}">${inr(d.close_pl)}</div>
      <div class="sub">day ${plSpan(d.day_pl)}</div></div>
    <div>${N(d.close_pl) !== null ? `<div class="rng"><span>open ${plSpan(d.open_pl)}</span><span>high ${plSpan(d.high_pl)}</span><span>low ${plSpan(d.low_pl)}</span>
        ${d.best_leg ? `<span>best: ${esc(d.best_leg)}</span>` : ""}</div>` : ""}
      <div class="auto">${esc(d.auto_remark)}</div>
      <textarea data-dt="${d.dt.slice(0, 10)}" placeholder="Your remark for ${dmy(d.dt)} — what you saw, what you did, how you felt…">${esc(d.my_remark)}</textarea></div></div>`).join("");
  $$("#journal textarea").forEach(ta => {
    let orig = ta.value;
    const save = async () => { if (ta.value === orig) return;
      try { await api("day_remark", {}, { trade_id: t.id, dt: ta.dataset.dt, text: ta.value }); orig = ta.value;
        const s = document.createElement("span"); s.className = "saved"; s.textContent = "✓ saved"; ta.after(s); setTimeout(() => s.remove(), 1500);
      } catch (e) { toast(e.message, true); } };
    ta.onblur = save; ta.onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); save(); } };
  });
}

function renderLessons(t) {
  const r = +t.rating || 0, fp = t.followed_plan === null ? "" : String(+t.followed_plan);
  $("#lessonBox").innerHTML = `
    <label class="field"><span>Did you follow the plan?</span>
      <div class="seg" id="l-plan">${[["1","Yes"],["0","No"],["","—"]].map(([v, l]) => `<button type="button" data-v="${v}" class="${fp === v ? "on" : ""}">${l}</button>`).join("")}</div></label>
    <label class="field"><span>Execution score</span><div class="stars" id="l-stars">${[1,2,3,4,5].map(i => `<button type="button" data-v="${i}" class="${i <= r ? "on" : ""}">★</button>`).join("")}</div></label>
    <label class="field"><span>Lesson learned</span><textarea id="l-text" rows="7" placeholder="What worked, what didn't, what you'll do differently next time…">${esc(t.lesson)}</textarea></label>
    <button class="primary" id="l-save" style="width:100%">Save review</button>
    ${t.status === "OPEN" ? `<div class="note" style="margin-top:10px">Tip: write the lesson when the last leg closes — while it's fresh.</div>` : ""}`;
  let plan = fp, rating = r;
  $$("#l-plan button").forEach(b => b.onclick = () => { plan = b.dataset.v; $$("#l-plan button").forEach(x => x.classList.toggle("on", x === b)); });
  $$("#l-stars button").forEach(b => b.onclick = () => { rating = +b.dataset.v === rating ? 0 : +b.dataset.v; $$("#l-stars button").forEach(x => x.classList.toggle("on", +x.dataset.v <= rating)); });
  $("#l-save").onclick = async () => {
    try { await api("save_trade", {}, { id: t.id, name: t.name, lesson: $("#l-text").value, followed_plan: plan, rating: rating || "" }); toast("Review saved"); }
    catch (e) { toast(e.message, true); }
  };
}

// ------------------------------------------------------------------ chart
function drawChart(el, days, legs) {
  if (days.length < 1) { el.innerHTML = `<div class="empty" style="padding:24px">No priced days yet.</div>`; return; }
  const W = Math.max(el.clientWidth - 28, 320), H = 220, P = { l: 64, r: 12, t: 12, b: 26 };
  const ys = days.flatMap(d => [+d.high_pl, +d.low_pl, +d.close_pl, 0]);
  let lo = Math.min(...ys), hi = Math.max(...ys); if (hi === lo) { hi += 1; lo -= 1; } const pad = (hi - lo) * .08; hi += pad; lo -= pad;
  const n = days.length, X = i => P.l + (n === 1 ? (W - P.l - P.r) / 2 : i * (W - P.l - P.r) / (n - 1)), Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b);
  const band = days.map((d, i) => `${X(i)},${Y(+d.high_pl)}`).join(" ") + " " + days.map((d, i) => `${X(i)},${Y(+d.low_pl)}`).reverse().join(" ");
  const line = days.map((d, i) => `${X(i)},${Y(+d.close_pl)}`).join(" ");
  const ticks = 4, grid = Array.from({ length: ticks + 1 }, (_, k) => lo + (hi - lo) * k / ticks);
  const last = +days[n - 1].close_pl, col = last >= 0 ? "var(--pos)" : "var(--neg)";
  const step = Math.max(1, Math.ceil(n / 8));
  const ev = new Set(legs.flatMap(l => [l.entry_dt, l.exit_dt]).filter(Boolean).map(s => s.slice(0, 10)));
  el.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
    ${grid.map(g => `<line x1="${P.l}" x2="${W - P.r}" y1="${Y(g)}" y2="${Y(g)}" stroke="var(--line)"/><text x="${P.l - 6}" y="${Y(g) + 4}" text-anchor="end">${inr(g, false).replace("₹", "")}</text>`).join("")}
    <line x1="${P.l}" x2="${W - P.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--muted)" stroke-dasharray="3 3"/>
    <polygon points="${band}" fill="${col}" opacity=".12"/>
    <polyline points="${line}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linejoin="round"/>
    ${days.map((d, i) => ev.has(d.dt.slice(0, 10)) ? `<circle cx="${X(i)}" cy="${Y(+d.close_pl)}" r="4" fill="var(--card)" stroke="var(--accent)" stroke-width="2"/>` : `<circle cx="${X(i)}" cy="${Y(+d.close_pl)}" r="2.2" fill="${col}"/>`).join("")}
    ${days.map((d, i) => i % step === 0 || i === n - 1 ? `<text x="${X(i)}" y="${H - 7}" text-anchor="middle">${dmy(d.dt).slice(0, 6)}</text>` : "").join("")}
    <line id="cx" y1="${P.t}" y2="${H - P.b}" stroke="var(--muted)" opacity="0"/><rect x="${P.l}" y="0" width="${W - P.l - P.r}" height="${H}" fill="transparent" id="hov"/></svg><div class="tip" hidden></div>`;
  const tip = $(".tip", el), cx = $("#cx", el);
  $("#hov", el).onmousemove = e => {
    const r = e.currentTarget.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left) / (r.width) * (n - 1))));
    const d = days[i]; cx.setAttribute("x1", X(i)); cx.setAttribute("x2", X(i)); cx.setAttribute("opacity", ".5");
    tip.hidden = false; tip.innerHTML = `<b>${dmy(d.dt)}</b><br>close ${plSpan(d.close_pl)} · day ${plSpan(d.day_pl)}<br><span class="muted">high</span> ${plSpan(d.high_pl)} <span class="muted">low</span> ${plSpan(d.low_pl)}`;
    tip.style.left = Math.min(X(i) + 20, W - 180) + "px"; tip.style.top = "10px";
  };
  $("#hov", el).onmouseleave = () => { tip.hidden = true; cx.setAttribute("opacity", "0"); };
}
</script>
<script>
"use strict";
// ------------------------------------------------------------------ leg dialog
function legDialog(tradeId, leg = null) {
  const L = leg || { kind: store.get("lastKind", "OPT"), side: "B", entry_dt: S.meta.fo_latest || S.meta.latest, lots: 1 };
  const st = { kind: L.kind, side: L.side, opt: L.opt && L.opt !== "XX" ? L.opt : "CE", pxDirty: !!leg, q: null, chain: null };
  openDialog({
    title: leg ? "Edit leg" : "Add leg",
    ok: leg ? "Save leg" : "Add leg",
    body: `
      <div class="row" style="margin-bottom:10px">
        <div class="seg" id="lg-kind">${[["OPT","Option"],["FUT","Future"],["CASH","Cash"]].map(([v, l]) => `<button type="button" data-v="${v}" class="${st.kind === v ? "on" : ""}">${l}</button>`).join("")}</div>
        <div class="seg b" id="lg-side" style="flex:0 0 auto">${[["B","Buy"],["S","Sell"]].map(([v, l]) => `<button type="button" data-v="${v}" class="${st.side === v ? "on" : ""}">${l}</button>`).join("")}</div>
      </div>
      <div class="row">
        <label class="field"><span>Entry date</span><input type="date" name="entry_dt" value="${(L.entry_dt || "").slice(0, 10)}" required></label>
        <label class="field"><span>Symbol</span><input name="sym" list="dl-sym" value="${esc(L.sym)}" autocomplete="off" required placeholder="NIFTY, RELIANCE…" style="text-transform:uppercase"></label>
      </div>
      <div class="row fo">
        <label class="field"><span>Expiry</span><select name="expdt"></select></label>
        <label class="field opt"><span>Strike</span><select name="stk"></select></label>
        <label class="field opt" style="flex:0 0 auto"><span>Type</span><div class="seg" id="lg-opt">${["CE","PE"].map(v => `<button type="button" data-v="${v}" class="${st.opt === v ? "on" : ""}">${v}</button>`).join("")}</div></label>
      </div>
      <div class="row">
        <label class="field fo"><span>Lots <i class="muted" id="lg-lot"></i></span><input name="lots" inputmode="decimal" value="${L.lots ? +L.lots : 1}"></label>
        <label class="field cash"><span>Quantity (shares)</span><input name="qty" inputmode="decimal" value="${L.kind === "CASH" ? +L.qty : ""}"></label>
        <label class="field"><span>Entry price</span><input name="entry_px" inputmode="decimal" value="${L.entry_px ?? ""}" required></label>
      </div>
      <div class="chips" id="lg-chips" style="margin:-4px 0 10px"></div>
      <div class="note" id="lg-info">Pick the instrument — the price fills with that day's open.</div>
      <label class="field" style="margin-top:10px"><span>Remark</span><input name="remark" value="${esc(L.remark)}" maxlength="500" placeholder="why this leg (hedge, adjustment, roll…)"></label>
      <input type="hidden" name="lot" value="${L.lot || ""}">`,
    onOpen: b => {
      const show = () => {
        $$(".fo", b).forEach(e => e.hidden = st.kind === "CASH"); $$(".opt", b).forEach(e => e.hidden = st.kind !== "OPT"); $$(".cash", b).forEach(e => e.hidden = st.kind !== "CASH");
      };
      const seg = (id, key, after) => $$(`#${id} button`, b).forEach(x => x.onclick = () => { st[key] = x.dataset.v; $$(`#${id} button`, b).forEach(y => y.classList.toggle("on", y === x)); after && after(); });
      seg("lg-kind", "kind", () => { store.set("lastKind", st.kind); show(); loadSyms(); loadExp(); });
      seg("lg-side", "side", info);
      seg("lg-opt", "opt", quote);
      const E = n => b.querySelector(`[name="${n}"]`);
      E("entry_px").oninput = () => { st.pxDirty = true; info(); };
      E("lots").oninput = E("qty").oninput = info;
      E("entry_dt").onchange = () => { loadSyms(); loadExp(); };
      let tm; E("sym").oninput = () => { clearTimeout(tm); tm = setTimeout(() => { if (st.kind === "CASH") cashSearch(); else loadExp(); }, 300); };
      E("expdt").onchange = loadChain; E("stk").onchange = quote;
      async function loadSyms() {
        if (st.kind === "CASH") { $("#dl-sym").innerHTML = ""; return; }
        try { const r = await api("fo_syms", { dt: E("entry_dt").value }); $("#dl-sym").innerHTML = r.syms.map(s => `<option value="${esc(s)}">`).join(""); } catch (e) {}
      }
      async function cashSearch() {
        const q = E("sym").value.trim(); if (q.length < 2) return quote();
        try { const r = await api("cash_search", { q }); $("#dl-sym").innerHTML = r.map(s => `<option value="${esc(s.symbol)}">${esc(s.name || "")}</option>`).join(""); } catch (e) {}
        quote();
      }
      async function loadExp() {
        if (st.kind === "CASH") return quote();
        const sym = E("sym").value.trim().toUpperCase(); if (!sym) return;
        const r = await api("expiries", { sym, dt: E("entry_dt").value }).catch(() => ({ rows: [] }));
        let rows = r.rows; if (st.kind === "FUT") rows = rows.filter(x => +x.fut);
        const want = (L.expdt || "").slice(0, 10) || E("expdt").value;
        E("expdt").innerHTML = rows.length ? rows.map(x => `<option value="${x.expdt}" ${x.expdt === want ? "selected" : ""}>${dmy(x.expdt)}${+x.fut ? " · monthly" : ""}</option>`).join("")
          : `<option value="">no contracts on ${dmy(r.dt || E("entry_dt").value)}</option>`;
        loadChain();
      }
      async function loadChain() {
        if (st.kind !== "OPT") return quote();
        const sym = E("sym").value.trim().toUpperCase(), ex = E("expdt").value; if (!sym || !ex) return;
        const r = await api("chain", { sym, expdt: ex, dt: E("entry_dt").value }).catch(() => ({ rows: [] }));
        st.chain = r;
        const atm = r.cash ? r.rows.reduce((a, x) => Math.abs(x.stk - r.cash) < Math.abs(a - r.cash) ? x.stk : a, r.rows[0]?.stk) : null;
        const want = L.stk ? +L.stk : atm;
        E("stk").innerHTML = r.rows.map(x => `<option value="${x.stk}" ${x.stk === want ? "selected" : ""}>${px(x.stk)}${x.stk === atm ? " ◆ATM" : ""} · CE ${px(x.CE?.c)} / PE ${px(x.PE?.c)}</option>`).join("");
        if (r.lot) { E("lot").value = r.lot; }
        quote();
      }
      async function quote() {
        const sym = E("sym").value.trim().toUpperCase(); if (!sym) return info();
        const p = { kind: st.kind, sym, dt: E("entry_dt").value };
        if (st.kind !== "CASH") { p.expdt = E("expdt").value; if (!p.expdt) return info(); }
        if (st.kind === "OPT") { p.stk = E("stk").value; p.opt = st.opt; }
        try { st.q = await api("quote", p); } catch (e) { st.q = null; }
        if (st.q) {
          if (st.kind !== "CASH" && st.q.lot) E("lot").value = st.q.lot;
          if (!st.pxDirty) E("entry_px").value = st.q.o;
          $("#lg-chips", b).innerHTML = [["Open", st.q.o], ["High", st.q.h], ["Low", st.q.l], ["Close", st.q.c]].map(([l, v]) => `<span class="chip" data-px="${v}">${l} ${px(v)}</span>`).join("");
          $$("#lg-chips .chip", b).forEach(c => c.onclick = () => { E("entry_px").value = c.dataset.px; st.pxDirty = true; info(); });
        } else $("#lg-chips", b).innerHTML = "";
        info();
      }
      function info() {
        const lot = +E("lot").value || 1, qty = st.kind === "CASH" ? +E("qty").value || 0 : (+E("lots").value || 0) * lot, p = +E("entry_px").value || 0;
        $("#lg-lot", b).textContent = st.kind !== "CASH" && E("lot").value ? `× ${lot} = ${fmt(qty)} units` : "";
        let s = "";
        if (st.q) s += `Prices for <b>${dmy(st.q.dt)}</b>${st.q.dt !== E("entry_dt").value ? ` <span class="pill warn">${E("entry_dt").value ? "nearest trading day" : ""}</span>` : ""}${st.q.u && st.kind !== "CASH" ? ` · underlying ${px(st.q.u)}` : ""}. `;
        else if (E("sym").value) s += `<span class="neg">No price found for this contract on or after ${dmy(E("entry_dt").value)}.</span> You can still type the price. `;
        if (qty && p) s += `${st.side === "B" ? "Buy" : "Sell"} ${fmt(qty)} × ${px(p)} = <b>₹${fmt(qty * p)}</b>${st.kind === "OPT" ? (st.side === "B" ? " premium paid" : " premium received") : ""}.`;
        $("#lg-info", b).innerHTML = s || "Pick the instrument — the price fills with that day's open.";
      }
      show(); loadSyms(); if (L.sym) (st.kind === "CASH" ? quote() : loadExp()); else info();
    },
    onOk: async b => {
      const body = { trade_id: tradeId, id: leg?.id || 0, kind: st.kind, side: st.side, opt: st.kind === "OPT" ? st.opt : "" };
      ["entry_dt","sym","expdt","stk","lots","qty","entry_px","remark","lot"].forEach(k => body[k] = fv(b, k));
      if (st.kind === "CASH") { delete body.expdt; delete body.stk; } if (st.kind === "FUT") delete body.stk;
      await api("save_leg", {}, body);
      toast(leg ? "Leg saved" : "Leg added"); viewTrade(tradeId, true);
    },
  });
}

// ------------------------------------------------------------------ close leg
function closeDialog(l) {
  const def = l.expired ? l.expdt.slice(0, 10) : (S.meta.latest || today());
  let q = null;
  openDialog({
    title: "Close leg", ok: "Close leg",
    body: `<div class="note" style="margin-bottom:12px"><span class="pill ${l.side}">${l.side === "B" ? "BUY" : "SELL"}</span> <b>${esc(l.label.slice(2))}</b> · ${fmt(l.qty)} units · entry ${px(l.entry_px)} on ${dmy(l.entry_dt)}</div>
      <div class="row"><label class="field"><span>Exit date</span><input type="date" name="exit_dt" value="${def}" required></label>
        <label class="field"><span>Exit price</span><input name="exit_px" inputmode="decimal" required></label></div>
      <div class="chips" id="cl-chips" style="margin:-4px 0 10px"></div>
      <div class="note" id="cl-info"></div>
      <label class="field" style="margin-top:10px"><span>Exit remark</span><input name="remark" placeholder="why you exited (target, SL, time, adjustment…)"></label>`,
    onOpen: b => {
      const E = n => b.querySelector(`[name="${n}"]`);
      const info = () => { const p = +E("exit_px").value; const sg = l.side === "B" ? 1 : -1;
        $("#cl-info", b).innerHTML = (q ? `Prices for <b>${dmy(q.dt)}</b>. ` : `<span class="neg">No price on or before that date.</span> `) +
          (E("exit_px").value !== "" ? `Leg P&amp;L: ${plSpan(sg * l.qty * (p - l.entry_px))}` : ""); };
      const load = async () => {
        const p = { kind: l.kind, sym: l.sym, dt: E("exit_dt").value, dir: "prev" };
        if (l.kind !== "CASH") p.expdt = l.expdt.slice(0, 10); if (l.kind === "OPT") { p.stk = l.stk; p.opt = l.opt; }
        try { q = await api("quote", p); } catch (e) { q = null; }
        if (q) { E("exit_px").value = q.c;
          $("#cl-chips", b).innerHTML = [["Open", q.o], ["High", q.h], ["Low", q.l], ["Close", q.c], ...(l.kind === "OPT" ? [["Worthless", 0]] : [])].map(([k, v]) => `<span class="chip" data-px="${v}">${k} ${px(v)}</span>`).join("");
          $$("#cl-chips .chip", b).forEach(c => c.onclick = () => { E("exit_px").value = c.dataset.px; info(); }); }
        info();
      };
      E("exit_dt").onchange = load; E("exit_px").oninput = info; load();
    },
    onOk: async b => {
      const r = await api("close_leg", {}, { id: l.id, exit_dt: fv(b, "exit_dt"), exit_px: fv(b, "exit_px"), remark: fv(b, "remark") });
      toast(r.status === "CLOSED" ? "Last leg closed — trade closed. Time to write the lesson." : "Leg closed");
      await viewTrade(l.trade_id, true);
      if (r.status === "CLOSED") { const ta = $("#l-text"); ta && (ta.scrollIntoView({ behavior: "smooth", block: "center" }), ta.focus()); }
    },
  });
}
</script>
<script>
"use strict";
// ------------------------------------------------------------------ insights
function groupTable(rows, label) {
  if (!rows.length) return `<div class="empty" style="padding:20px">Nothing yet.</div>`;
  const mx = Math.max(...rows.map(r => Math.abs(r.booked + r.open_pl)), 1);
  return `<div class="tw"><table class="t"><thead><tr><th>${label}</th><th class="r">Trades</th><th class="r">Win %</th><th class="r">Booked</th><th class="r">Open</th>
    <th class="r">Avg / trade</th><th class="r">Avg win</th><th class="r">Avg loss</th><th class="r">PF</th><th class="r">Days</th><th class="r">Gave back</th><th style="width:120px"></th></tr></thead><tbody>` +
    rows.map(r => { const tot = r.booked + r.open_pl, w = Math.abs(tot) / mx * 50;
      return `<tr><td class="b">${esc(r.key)}</td><td class="r">${r.trades}${r.open ? ` <span class="sub">(${r.open} open)</span>` : ""}</td>
        <td class="r">${r.win_rate ?? "–"}${r.win_rate !== null ? "%" : ""}</td><td class="r b">${plSpan(r.booked)}</td><td class="r">${r.open ? plSpan(r.open_pl) : ""}</td>
        <td class="r">${plSpan(r.avg_pl)}</td><td class="r">${plSpan(r.avg_win)}</td><td class="r">${plSpan(r.avg_loss)}</td><td class="r">${r.profit_factor ?? "–"}</td>
        <td class="r">${r.avg_days ?? "–"}</td><td class="r">${r.avg_gave_back ? inr(-r.avg_gave_back) : "–"}</td>
        <td><div class="bar-h"><i style="left:${tot >= 0 ? 50 : 50 - w}%;width:${w}%;background:${tot >= 0 ? "var(--pos)" : "var(--neg)"}"></i></div></td></tr>`; }).join("") + `</tbody></table></div>`;
}
async function viewInsights() {
  const F = S.ins;
  $("#app").innerHTML = `
  <div class="card filters">
    <label>Trades started <input type="date" id="i-start_from" value="${F.start_from || ""}"> – <input type="date" id="i-start_to" value="${F.start_to || ""}"></label>
    <select id="i-broker">${optList(S.meta.brokers, F.broker, "All brokers")}</select>
    <select id="i-strategy">${optList(S.meta.strategies, F.strategy, "All strategies")}</select>
    <button class="ghost sm" id="i-reset">Reset</button>
  </div><div id="ins"><div class="empty">Loading…</div></div>`;
  ["start_from","start_to","broker","strategy"].forEach(k => $("#i-" + k).onchange = e => { S.ins[k] = e.target.value; store.set("ins", S.ins); loadInsights(); });
  $("#i-reset").onclick = () => { S.ins = {}; store.set("ins", {}); viewInsights(); };
  loadInsights();
}
async function loadInsights() {
  let d; try { d = await api("insights", { ...S.ins, status: "ALL" }); } catch (e) { $("#ins").innerHTML = `<div class="errbox">${esc(e.message)}</div>`; return; }
  const s = d.summary;
  if (!s.trades) { $("#ins").innerHTML = `<div class="card empty"><b>No trades in this range</b>Insights fill in as you log and close trades.</div>`; return; }
  const top = d.strategy.find(x => x.closed);
  const card = (t, body, extra = "") => `<div class="card" style="margin-bottom:14px"><div class="hd">${t}${extra}</div>${body}</div>`;
  const tradeRows = rows => rows.length ? `<table class="t"><tbody>${rows.map(r => `<tr class="click" data-id="${r.id}"><td><b>${esc(r.name)}</b><div class="sub">${esc(r.strategy)} · ${dmy(r.start_dt)} → ${dmy(r.end_dt)}</div></td>
      <td class="r b">${plSpan(r.pl)}<div class="sub">peak ${inr(r.pl_high)}</div></td></tr>`).join("")}</tbody></table>` : `<div class="empty" style="padding:20px">None yet.</div>`;
  const legRows = Object.entries(d.legs).sort((a, b) => b[1].pl - a[1].pl);
  $("#ins").innerHTML = `
  <div class="kpis">${[
    ["Total P&L", plSpan(s.booked + s.open_pl), `booked ${inr(s.booked)} · open ${inr(s.open_pl)}`],
    ["Win rate", s.win_rate === null ? "–" : s.win_rate + "%", `${s.wins} / ${s.closed} closed`],
    ["Profit factor", s.profit_factor ?? "–", "gross win ÷ gross loss"],
    ["Expectancy", plSpan(s.avg_pl), "average per closed trade"],
    ["Best strategy", top ? esc(top.key) : "–", top ? `${inr(top.booked)} · ${top.win_rate ?? 0}% wins` : ""],
    ["Gave back", s.avg_gave_back ? inr(-s.avg_gave_back) : "–", "avg peak → exit"],
  ].map(([l, v, x]) => `<div class="card kpi"><div class="l">${l}</div><div class="v" style="font-size:${String(v).length > 30 ? 16 : 20}px">${v}</div><div class="s">${x}</div></div>`).join("")}</div>
  ${card("Strategy leaderboard", groupTable(d.strategy, "Strategy"), ` <span class="sub" style="font-weight:400">ranked by total P&amp;L</span>`)}
  ${card("Booked P&amp;L by month", `<div class="bd chartwrap" id="mchart"></div>`)}
  <div class="grid2b">
    ${card("Top 5 winners", tradeRows(d.top.filter(r => +r.pl > 0)))}
    ${card("Worst 5 losers", tradeRows(d.bottom.filter(r => +r.pl < 0)))}
  </div>
  ${d.plan.length ? card("Discipline — followed the plan vs not", groupTable(d.plan, "")) : ""}
  <div class="grid2b">
    ${card("By leg type", legRows.length ? `<table class="t"><thead><tr><th>Leg</th><th class="r">Legs</th><th class="r">Win %</th><th class="r">P&amp;L</th></tr></thead><tbody>${legRows.map(([k, v]) =>
      `<tr><td class="b">${k}</td><td class="r">${v.n}</td><td class="r">${Math.round(v.wins / v.n * 100)}%</td><td class="r">${plSpan(v.pl)}</td></tr>`).join("")}</tbody></table>` : "")}
    ${card("By broker", groupTable(d.broker, "Broker").replace(/<th style="width:120px"><\/th>/, "<th></th>"))}
  </div>
  ${d.tags.length ? card("By tag", groupTable(d.tags, "Tag")) : ""}
  ${card("By symbol (top 15)", groupTable(d.symbol, "Symbol"))}`;
  $$("#ins tr.click").forEach(tr => tr.onclick = () => location.hash = "#/t/" + tr.dataset.id);
  monthChart($("#mchart"), d.months);
}
function monthChart(el, m) {
  if (!m.length) { el.innerHTML = `<div class="empty" style="padding:20px">No closed trades yet.</div>`; return; }
  const W = Math.max(el.clientWidth - 28, 320), H = 200, P = { l: 64, r: 12, t: 12, b: 26 };
  const vals = m.flatMap(x => [x.pl, x.cum, 0]); let lo = Math.min(...vals), hi = Math.max(...vals); if (hi === lo) hi += 1;
  const Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b), bw = Math.min(90, (W - P.l - P.r) / m.length), X = i => P.l + i * bw + bw / 2;
  el.innerHTML = `<svg width="${W}" height="${H}"><line x1="${P.l}" x2="${W - P.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--muted)"/>
    ${[hi, (hi + lo) / 2, lo].map(g => `<text x="${P.l - 6}" y="${Y(g) + 4}" text-anchor="end">${inr(g, false).replace("₹", "")}</text>`).join("")}
    ${m.map((x, i) => `<rect x="${X(i) - bw * .32}" width="${bw * .64}" y="${Math.min(Y(x.pl), Y(0))}" height="${Math.max(1, Math.abs(Y(x.pl) - Y(0)))}" rx="3" fill="${x.pl >= 0 ? "var(--pos)" : "var(--neg)"}" opacity=".85"><title>${x.month}: ${inr(x.pl)} (cumulative ${inr(x.cum)})</title></rect>
      <text x="${X(i)}" y="${H - 7}" text-anchor="middle">${MON[+x.month.slice(5) - 1]} ${x.month.slice(2, 4)}</text>`).join("")}
    <polyline points="${m.map((x, i) => `${X(i)},${Y(x.cum)}`).join(" ")}" fill="none" stroke="var(--accent)" stroke-width="2"/></svg>
    <div class="sub">Bars: P&amp;L booked in the month (by trade end date) · line: cumulative.</div>`;
}

// ------------------------------------------------------------------ lessons & notes
async function viewLessons() {
  const F = store.get("les", {});
  $("#app").innerHTML = `<div class="card filters"><input id="n-q" placeholder="Search lessons and daily remarks…" value="${esc(F.q || "")}" style="width:300px">
    <select id="n-strategy">${optList(S.meta.strategies, F.strategy, "All strategies")}</select></div>
    <div class="grid2b"><div class="card"><div class="hd">Lessons learned</div><div id="n-les"></div></div>
    <div class="card"><div class="hd">Daily remarks</div><div id="n-notes"></div></div></div>`;
  const load = async () => {
    store.set("les", F);
    let d; try { d = await api("notes", F); } catch (e) { $("#n-les").innerHTML = `<div class="errbox">${esc(e.message)}</div>`; return; }
    $("#n-les").innerHTML = d.lessons.length ? d.lessons.map(l => `<div class="lesson"><a href="#/t/${l.id}" class="b">${esc(l.name)}</a>
      <span class="sub"> · ${esc(l.strategy)} · ${dmy(l.start_dt)} → ${l.end_dt ? dmy(l.end_dt) : "open"}</span> <span style="float:right">${plSpan(l.pl)}</span>
      <div class="sub">${l.followed_plan === null ? "" : (+l.followed_plan ? "✓ followed plan" : "✗ broke the plan")} ${l.rating ? " · " + "★".repeat(l.rating) : ""}</div>
      ${l.lesson ? `<div class="lt">${esc(l.lesson)}</div>` : ""}</div>`).join("") : `<div class="empty">No lessons recorded yet — add one in a trade's “Review &amp; lessons” box.</div>`;
    $("#n-notes").innerHTML = d.notes.length ? d.notes.map(n => `<div class="lesson"><a href="#/t/${n.trade_id}" class="b">${esc(n.name)}</a>
      <span class="sub"> · ${dmy(n.dt)}</span> <span style="float:right" class="small">${plSpan(n.close_pl)} <span class="sub">(day ${inr(n.day_pl)})</span></span>
      <div class="lt">${esc(n.my_remark)}</div></div>`).join("") : `<div class="empty">No daily remarks yet.</div>`;
  };
  let tm; $("#n-q").oninput = e => { clearTimeout(tm); tm = setTimeout(() => { F.q = e.target.value; load(); }, 250); };
  $("#n-strategy").onchange = e => { F.strategy = e.target.value; load(); };
  load();
}

// ------------------------------------------------------------------ start
(async () => {
  try { await loadMeta(); } catch (e) { return showErr(e); }
  route();
})();
let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { if (CUR && location.hash.startsWith("#/t/")) drawChart($("#chart"), CUR.days.filter(x => N(x.close_pl) !== null), CUR.legs); }, 200); });
</script>
</body>
</html>
