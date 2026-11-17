<?php
/**
 * Trade log - create trades with cash / future / option legs (buy or sell), follow them day by day with an automatic
 * remark plus your own, close legs by hand (the trade closes with its last leg), record lessons and see which
 * strategies work.  Start: trade.bat (or oc.bat) -> http://localhost:8090/trade.php
 * Diary tab: one rich-text page per day (tbltradediary).  Portfolio tab: cash-stock trades (tblportfolio_txn), holdings worked
 * out with weighted average cost, per broker and in total; broker RAX = an adjustment entry.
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
/* ---- diary */
.diary { display:grid; grid-template-columns:290px minmax(0,1fr); gap:14px; align-items:start; }
@media (max-width:900px) { .diary { grid-template-columns:1fr; } }
.cal { padding:10px 12px; } .cal .ch { display:flex; align-items:center; gap:6px; margin-bottom:6px; } .cal .ch b { flex:1; text-align:center; }
.cal .g { display:grid; grid-template-columns:repeat(7,1fr); gap:2px; text-align:center; }
.cal .g span { font-size:11px; color:var(--muted); padding:3px 0; }
.cal .g a { display:block; padding:5px 0; border-radius:7px; color:var(--ink); position:relative; font-variant-numeric:tabular-nums; font-size:12.5px; }
.cal .g a:hover { background:var(--soft); text-decoration:none; } .cal .g a.out { visibility:hidden; }
.cal .g a.has { background:var(--accent-bg); color:var(--accent); font-weight:650; }
.cal .g a.today { box-shadow:inset 0 0 0 1px var(--muted); } .cal .g a.sel { background:var(--accent); color:#fff; }
.dlist { max-height:52vh; overflow:auto; } .dlist a { display:block; padding:9px 12px; border-top:1px solid var(--line); color:var(--ink); }
.dlist a:hover { background:var(--soft); text-decoration:none; } .dlist a.on { background:var(--accent-bg); }
.dlist .sn { color:var(--muted); font-size:12px; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.dhead { display:flex; align-items:center; gap:8px; padding:10px 12px; border-bottom:1px solid var(--line); flex-wrap:wrap; }
.dhead h2 { margin:0; font-size:17px; letter-spacing:-.2px; }
.d-title { font-size:17px; font-weight:650; letter-spacing:-.2px; border:1px solid transparent; background:transparent; padding:3px 6px; min-width:240px; flex:0 1 420px; }
.d-title:hover { border-color:var(--line); } .d-title:focus { border-color:var(--accent); background:var(--card); } .dstat { font-size:12px; color:var(--muted); margin-left:auto; }
.tbar { display:flex; flex-wrap:wrap; gap:2px; padding:6px 8px; border-bottom:1px solid var(--line); background:var(--soft); position:sticky; top:53px; z-index:4; align-items:center; }
.tbar button { border:0; background:transparent; padding:4px 8px; min-width:30px; border-radius:6px; font-size:13px; }
.tbar button:hover { background:var(--soft2); } .tbar button.on { background:var(--accent-bg); color:var(--accent); }
.tbar select { padding:3px 6px; font-size:12.5px; } .tbar i.sep { width:1px; height:20px; background:var(--line); margin:0 4px; }
.tbar .sw { display:inline-flex; gap:2px; align-items:center; } .tbar .sw b { width:16px; height:16px; border-radius:4px; cursor:pointer; display:inline-block; border:1px solid var(--line); }
.ed { min-height:62vh; padding:18px 22px; outline:none; font-size:15px; line-height:1.6; overflow-wrap:anywhere; }
.ed:empty:before { content:attr(data-ph); color:var(--muted); }
.ed h1 { font-size:24px; margin:.6em 0 .3em; } .ed h2 { font-size:19px; margin:.6em 0 .3em; } .ed h3 { font-size:16px; margin:.6em 0 .3em; }
.ed p, .ed div { margin:0 0 .35em; } .ed img { max-width:100%; height:auto; border-radius:6px; border:1px solid var(--line); }
.ed blockquote { margin:.4em 0; padding:4px 12px; border-left:3px solid var(--accent); background:var(--soft); border-radius:0 6px 6px 0; }
.ed table { border-collapse:collapse; } .ed td, .ed th { border:1px solid var(--line); padding:4px 8px; }
.ed pre { background:var(--soft); padding:8px 10px; border-radius:6px; white-space:pre-wrap; } .ed hr { border:0; border-top:1px solid var(--line); margin:12px 0; }
/* ---- portfolio */
.pill.adj { background:var(--warn-bg); color:var(--warn); }
.pfb { display:flex; gap:4px; flex-wrap:wrap; } .pfb button.on { background:var(--accent); border-color:var(--accent); color:#fff; }
table.t tr.sel td { background:var(--accent-bg); }
th.srt { cursor:pointer; user-select:none; } th.srt:hover { color:var(--ink); } th.srt.on { color:var(--accent); }
th.srt .sa { font-size:9px; margin-left:3px; display:none; } th.srt.on .sa { display:inline; }
dialog.wide { width:min(1000px,96vw); }
table.gx td, table.gx th { padding:5px 6px; vertical-align:middle; } table.gx select { max-width:230px; }
table.gx .gx-n { width:76px; text-align:right; } table.gx .gx-rm { width:150px; } table.gx .gx-sym { width:96px; text-transform:uppercase; }
table.gx input[type=date] { width:132px; } table.gx tr.gx-closed td { background:var(--soft); }
.gx-side { min-width:52px; font-weight:700; font-size:11.5px; padding:4px 6px; } .gx-side.B { color:var(--pos); border-color:var(--pos); } .gx-side.S { color:var(--neg); border-color:var(--neg); }
.gx-foot { display:flex; gap:12px; align-items:center; padding:8px 6px; }
.qa-more { margin-top:12px; border-top:1px solid var(--line); padding-top:8px; } .qa-more summary { cursor:pointer; font-weight:600; margin-bottom:8px; }
table.t.compact td { white-space:nowrap; padding-top:6px; padding-bottom:6px; } table.t.compact td.nm { max-width:340px; overflow:hidden; text-overflow:ellipsis; }
.t-copy { font-size:15px; padding:2px 8px; vertical-align:middle; color:var(--muted); } .t-copy:hover { color:var(--accent); }
.errbox { margin:16px; padding:12px 14px; border-radius:8px; background:var(--neg-bg); color:var(--neg); font-weight:600; }
</style>
</head>
<body>
<header class="top"><div class="topbar">
  <div class="brand"><i></i>Trade Log</div>
  <nav class="tabs"><a href="#/" data-tab="list">Trades</a><a href="#/insights" data-tab="insights">Insights</a><a href="#/lessons" data-tab="lessons">Lessons &amp; notes</a><a href="#/diary" data-tab="diary">Diary</a><a href="#/portfolio" data-tab="portfolio">Portfolio</a></nav>
  <div class="spacer"></div>
  <span class="asof" id="asof"></span>
  <button id="expBtn" title="Export the diary, every trade and the portfolio to the data folder">⤓ Export</button>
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
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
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
  if (DI.dirty) diarySave();              // leaving / changing a diary page: save what was typed first
  const h = location.hash.replace(/^#\/?/, "");
  const [p, id] = h.split("/");
  $$("nav.tabs a").forEach(a => a.classList.toggle("on", a.dataset.tab === (p === "t" || !p ? "list" : p === "note" ? "diary" : p)));
  if (p === "t" && id) return viewTrade(+id);
  if (p === "insights") return viewInsights();
  if (p === "lessons") return viewLessons();
  if (p === "diary") return viewDiary(id);
  if (p === "note" && id) return viewDiary(null, +id);
  if (p === "portfolio") return viewPortfolio();
  return viewList();
}
window.addEventListener("hashchange", route);
$("#newBtn").onclick = () => quickAdd();
$("#themeBtn").onclick = () => { const r = document.documentElement; const dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  r.dataset.theme = dark ? "light" : "dark"; store.set("theme", r.dataset.theme); };
if (store.get("theme")) document.documentElement.dataset.theme = store.get("theme");
document.addEventListener("keydown", e => {
  if (e.target.closest("input,textarea,select,dialog,[contenteditable]")) return;
  if (e.key === "n" || e.key === "N") { e.preventDefault(); quickAdd(); }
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
    <select id="f-broker" title="pick “deleted” to see deleted trades">${optList(S.meta.brokers, F.broker, "All brokers")}</select>
    <label>Start <input type="date" id="f-start_from" value="${F.start_from || ""}"> – <input type="date" id="f-start_to" value="${F.start_to || ""}"></label>
    <label>End <input type="date" id="f-end_from" value="${F.end_from || ""}"> – <input type="date" id="f-end_to" value="${F.end_to || ""}"></label>
    <span class="spacer" style="flex:1"></span>
    <div class="seg" id="f-view" title="Compact: one line per trade">${[["c","Compact"],["d","Detailed"]].map(([v, l]) => `<button type="button" data-v="${v}" class="${store.get("listView", "c") === v ? "on" : ""}">${l}</button>`).join("")}</div>
    <button class="ghost sm" id="f-reset">Reset</button>
  </div>
  <div class="card"><div class="tw" id="list"><div class="empty">Loading…</div></div></div>`;
  const apply = () => { store.set("filters", S.filters); loadList(); };
  let tm; $("#f-q").oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S.filters.q = e.target.value; apply(); }, 250); };
  $$("#f-status button").forEach(b => b.onclick = () => { S.filters.status = b.dataset.v; $$("#f-status button").forEach(x => x.classList.toggle("on", x === b)); apply(); });
  ["strategy","broker","start_from","start_to","end_from","end_to"].forEach(k => $("#f-" + k).onchange = e => { S.filters[k] = e.target.value; apply(); });
  $("#f-reset").onclick = () => { S.filters = { status: "OPEN" }; store.set("filters", S.filters); viewList(); };
  $$("#f-view button").forEach(b => b.onclick = () => { store.set("listView", b.dataset.v); $$("#f-view button").forEach(x => x.classList.toggle("on", x === b)); renderList(); });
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
  S.listData = d;
  renderList();
}
function renderList() {
  const d = S.listData; if (!d) return;
  if (store.get("listView", "c") === "c" && d.rows.length) {           // compact: one line per trade
    $("#list").innerHTML = `<table class="t compact"><thead><tr><th>Trade</th><th>Symbol</th><th>Strategy</th><th>Start</th><th class="r">Days</th>
      <th class="r">P&amp;L</th><th class="r">Return</th><th>Status</th></tr></thead><tbody>` +
      d.rows.map(r => `<tr class="click" data-id="${r.id}"><td class="b nm" title="${esc(r.name)}">${esc(r.name)}</td><td>${esc(r.syms || "–")}</td>
        <td>${esc(r.strategy || "")}</td><td class="num">${dmy(r.start_dt)}</td><td class="r">${r.days ?? ""}</td>
        <td class="r b">${plSpan(r.pl)}</td><td class="r">${r.ret !== null && r.ret !== undefined ? `<span class="${cls(r.ret)}">${r.ret}%</span>` : "–"}</td>
        <td><span class="pill ${r.status}">${r.status === "OPEN" ? "Open" : "Closed"}</span></td></tr>`).join("") + `</tbody></table>`;
    $$("#list tr.click").forEach(tr => tr.onclick = () => location.hash = "#/t/" + tr.dataset.id);
    return;
  }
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
    <div style="flex:1;min-width:260px"><h1>${esc(t.name)} <button type="button" class="ghost sm t-copy" id="t-copy" title="Copy the trade name">⧉</button> <span class="pill ${t.status}" style="vertical-align:middle">${t.status === "OPEN" ? "Open" : "Closed"}</span></h1>
      <div class="meta">${[t.strategy, t.broker].filter(Boolean).map(esc).join(" · ") || "no strategy / broker"}
        ${t.start_dt ? ` · ${dmy(t.start_dt)} → ${t.end_dt ? dmy(t.end_dt) : "now"}` : ""}${t.days !== null ? ` · ${t.days} days` : ""}
        ${t.tags ? " · " + t.tags.split(",").map(x => `<span class="tag">${esc(x.trim())}</span>`).join("") : ""}</div>
      ${t.description ? `<div style="margin-top:8px;white-space:pre-wrap;max-width:900px">${esc(t.description)}</div>` : ""}
    </div>
    <button id="t-edit">Edit</button><button class="primary" id="t-leg">+ Add leg</button>
  </div>
  ${String(t.broker).trim().toLowerCase() === "deleted" ? `<div class="note warn" style="margin-bottom:12px">🗑 This trade is <b>deleted</b> (broker “deleted”): it is left out of the list, KPIs, insights and notes. To restore it, <b>Edit</b> and set its real broker.</div>` : ""}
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
  <div class="card" style="margin-bottom:14px"><div class="hd">Legs <span style="flex:1"></span><button class="sm" id="t-legedit">Edit legs</button></div><div class="tw" id="legs"></div></div>
  <div class="grid2">
    <div class="card"><div class="hd">Daily journal <span class="sub" style="font-weight:400">auto remark from end-of-day data + your remark (saves when you leave the box)</span>
      <span style="flex:1"></span><button class="ghost sm" id="j-order">${store.get("jasc", false) ? "Oldest first" : "Newest first"}</button></div><div id="journal"></div></div>
    <div class="card"><div class="hd">Review &amp; lessons</div><div class="bd" id="lessonBox"></div></div>
  </div>
  <div style="margin-top:18px;display:flex;gap:8px"><button class="ghost sm danger" id="t-del">Delete trade</button>
    <button class="ghost sm" id="t-rebuild">Recalculate</button><span class="sub" style="align-self:center">Prices up to ${dmy(d.latest)}</span></div>`;
  $("#t-edit").onclick = () => tradeDialog(t);
  $("#t-copy").onclick = e => copyName(t.name, e.currentTarget);
  $("#t-leg").onclick = () => editLegs(t, legs, true);
  $("#t-legedit").onclick = () => editLegs(t, legs);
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
  if (!legs.length) { $("#legs").innerHTML = `<div class="empty"><b>No legs yet</b>Press “+ Add leg” — cash, future or option, buy or sell.</div>`; return; }
  $("#legs").innerHTML = `<table class="t legx"><thead><tr><th>Side</th><th>Instrument</th><th class="r">Qty</th><th>Entry</th><th class="r">Entry px</th>
    <th>Exit / last</th><th class="r">Px</th><th class="r">P&amp;L</th><th>Remark</th><th></th></tr></thead><tbody>` +
    legs.map(l => {
      const qty = l.kind === "CASH" ? fmt(l.qty) : `${+l.lots} × ${l.lot}`;
      const closed = !!l.exit_dt;
      return `<tr><td><span class="pill ${l.side}">${l.side === "B" ? "BUY" : "SELL"}</span></td>
        <td><span class="lbl">${esc(l.label.slice(2))}</span><div class="sub">${{ CASH: "Cash", FUT: "Future", OPT: "Option" }[l.kind]}${l.expired ? ' · <span class="pill warn">expired</span>' : ""}</div></td>
        <td class="r num" data-v="${l.qty}">${qty}<div class="sub">${fmt(l.qty)} units</div></td>
        <td class="num">${dmy(l.entry_dt)}</td><td class="r">${px(l.entry_px)}</td>
        <td class="num">${closed ? `<b>closed</b> ${dmy(l.exit_dt)}` : `<span class="muted">last</span> ${dmy(l.last_dt)}`}</td>
        <td class="r">${px(closed ? l.exit_px : l.last_px)}</td>
        <td class="r b">${plSpan(l.pl)}</td>
        <td class="sub" style="max-width:240px">${esc(l.remark)}</td>
        <td class="right" style="white-space:nowrap">${closed ? `<button class="sm ghost" data-reopen="${l.id}">Reopen</button>` : `<button class="sm" data-close="${l.id}">Close</button>`}
</td></tr>`;
    }).join("") + `</tbody></table>`;
  const leg = id => legs.find(x => x.id == id);
  $$("#legs [data-close]").forEach(b => b.onclick = () => closeDialog(leg(b.dataset.close)));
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
          $("#lg-chips", b).innerHTML = [["Open", st.q.o], ["High", st.q.h], ["Low", st.q.l], [st.kind === "CASH" ? "Close" : "Last", st.q.c]].map(([l, v]) => `<span class="chip" data-px="${v}">${l} ${px(v)}</span>`).join("");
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
          $("#cl-chips", b).innerHTML = [["Open", q.o], ["High", q.h], ["Low", q.l], [l.kind === "CASH" ? "Close" : "Last", q.c], ...(l.kind === "OPT" ? [["Worthless", 0]] : [])].map(([k, v]) => `<span class="chip" data-px="${v}">${k} ${px(v)}</span>`).join("");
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

// ------------------------------------------------------------------ diary (one rich-text page per day)
const DAYN = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];
const dObj = d => { const [y, m, dd] = d.split("-").map(Number); return new Date(y, m - 1, dd); };
const dStr = o => `${o.getFullYear()}-${String(o.getMonth() + 1).padStart(2, "0")}-${String(o.getDate()).padStart(2, "0")}`;
const addDays = (d, n) => { const o = dObj(d); o.setDate(o.getDate() + n); return dStr(o); };
const DI = { dt: null, month: null, q: "", dirty: false, timer: null, saving: null, list: null };

/** Keep only safe formatting from pasted / stored HTML. */
const KEEP = new Set("P BR B STRONG I EM U S STRIKE DEL H1 H2 H3 H4 UL OL LI BLOCKQUOTE A IMG SPAN FONT DIV PRE CODE HR TABLE THEAD TBODY TR TD TH SUB SUP MARK".split(" "));
const DROP = new Set("SCRIPT STYLE IFRAME OBJECT EMBED META LINK HEAD TITLE FORM INPUT BUTTON SELECT TEXTAREA SVG CANVAS VIDEO AUDIO NOSCRIPT TEMPLATE".split(" "));
const CSS_OK = /^(color|background-color|text-align|font-weight|font-style|text-decoration(-line)?)$/i;
function cleanHTML(html) {
  const doc = new DOMParser().parseFromString(`<body>${html}</body>`, "text/html");
  const walk = el => {
    for (const n of [...el.childNodes]) {
      if (n.nodeType === 8) { n.remove(); continue; }
      if (n.nodeType !== 1) continue;
      const t = n.tagName;
      if (DROP.has(t)) { n.remove(); continue; }
      walk(n);
      if (!KEEP.has(t)) { n.replaceWith(...n.childNodes); continue; }
      for (const a of [...n.attributes]) {
        const k = a.name.toLowerCase(), v = a.value.trim();
        let ok = false;
        if (k === "href" && t === "A") ok = /^(https?:|mailto:|#)/i.test(v);
        else if (k === "src" && t === "IMG") ok = /^(data:image\/|https?:)/i.test(v);
        else if (k === "alt" || ((k === "colspan" || k === "rowspan") && /^T[DH]$/.test(t)) || (k === "color" && t === "FONT")) ok = true;
        else if (k === "style") {
          const keep = v.split(";").map(x => x.trim()).filter(x => x && CSS_OK.test(x.split(":")[0].trim()) && !/url\(|expression/i.test(x));
          if (keep.length) { n.setAttribute("style", keep.join("; ")); continue; }
        }
        if (!ok) n.removeAttribute(a.name);
      }
      if (t === "A") { n.setAttribute("target", "_blank"); n.setAttribute("rel", "noopener"); }
    }
  };
  walk(doc.body);
  return doc.body.innerHTML;
}

/** A pasted / chosen picture, scaled down to 1400px wide and stored inside the page. */
function imageData(file) {
  return new Promise((res, rej) => {
    const fr = new FileReader();
    fr.onerror = () => rej(new Error("Could not read the picture"));
    fr.onload = () => {
      const img = new Image();
      img.onerror = () => rej(new Error("Not a picture"));
      img.onload = () => {
        const W = 1400;
        if (img.width <= W && file.size < 350000) return res(fr.result);
        const k = Math.min(1, W / img.width), c = document.createElement("canvas");
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
        res(c.toDataURL("image/jpeg", 0.85));
      };
      img.src = fr.result;
    };
    fr.readAsDataURL(file);
  });
}

function diaryStatus(txt) { const s = $("#d-stat"); if (s) s.textContent = txt; }
async function diarySave() {
  clearTimeout(DI.timer);
  const ed = $("#ed");
  if (!DI.dirty || !ed) return DI.saving;
  DI.dirty = false;
  const dt = DI.dt, nid = DI.nid, html = cleanHTML(ed.innerHTML), plain = ed.innerText.replace(/\s+/g, " ").trim();
  if (html.length > 14e6) toast("This page is very large (pictures) - it may not save. Use smaller pictures.", true);
  diaryStatus("Saving…");
  if (nid) {                                 // a note: kept even when empty (delete it with 🗑)
    DI.saving = api("note_save", {}, { id: nid, html, plain }).then(r => {
      if (DI.nid === nid) diaryStatus(`Saved ${new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })} · ${r.words} words`);
      diaryLoadList(true);
    }).catch(e => { DI.dirty = true; diaryStatus("Not saved!"); toast("Note not saved: " + e.message, true); });
    return DI.saving;
  }
  DI.saving = api("diary_save", {}, { dt, html, plain }).then(r => {
    if (DI.dt === dt) diaryStatus(r.deleted ? "Empty page - nothing saved" : `Saved ${new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })} · ${r.words} words`);
    diaryMarks(dt, !r.deleted);
  }).catch(e => { DI.dirty = true; diaryStatus("Not saved!"); toast("Diary not saved: " + e.message, true); });
  return DI.saving;
}
function diaryMarks(dt, has) {           // refresh the calendar dot + side list after a save
  if (!DI.list) return;
  const i = DI.list.days.indexOf(dt);
  if (has && i < 0) DI.list.days.push(dt); else if (!has && i >= 0) DI.list.days.splice(i, 1);
  diaryLoadList(true);
}
window.addEventListener("beforeunload", e => {
  if (!DI.dirty || !$("#ed")) return;
  const ed = $("#ed");
  try { fetch(API + "?a=" + (DI.nid ? "note_save" : "diary_save"), { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dt: DI.dt, id: DI.nid, html: cleanHTML(ed.innerHTML), plain: ed.innerText.replace(/\s+/g, " ").trim() }) }); } catch (x) {}
  e.preventDefault(); e.returnValue = "";
});

function renderCal() {
  const [y, m] = DI.month.split("-").map(Number);
  const first = new Date(y, m - 1, 1), n = new Date(y, m, 0).getDate(), lead = (first.getDay() + 6) % 7;   // weeks start Monday
  const has = new Set(DI.list ? DI.list.days : []), td = today();
  let h = "";
  for (let i = 0; i < lead; i++) h += `<a class="out"></a>`;
  for (let d = 1; d <= n; d++) {
    const ds = `${DI.month}-${String(d).padStart(2, "0")}`;
    h += `<a href="#/diary/${ds}" class="${has.has(ds) ? "has" : ""} ${ds === td ? "today" : ""} ${ds === DI.dt ? "sel" : ""}">${d}</a>`;
  }
  $("#cal").innerHTML = `<div class="ch"><button class="ghost sm" id="cm-p" title="Previous month">‹</button><b>${MON[m - 1]} ${y}</b>
    <button class="ghost sm" id="cm-n" title="Next month">›</button></div>
    <div class="g">${["Mo","Tu","We","Th","Fr","Sa","Su"].map(x => `<span>${x}</span>`).join("")}${h}</div>`;
  const mv = k => { const o = new Date(y, m - 1 + k, 1); DI.month = dStr(o).slice(0, 7); diaryLoadList(); };
  $("#cm-p").onclick = () => mv(-1); $("#cm-n").onclick = () => mv(1);
}
async function diaryLoadList(keep = false) {
  if (!keep || !DI.list || DI.list.month !== DI.month) {
    try { DI.list = await api("diary_list", { month: DI.month, q: DI.q }); } catch (e) { toast(e.message, true); return; }
  } else {
    try { const r = await api("diary_list", { month: DI.month, q: DI.q }); DI.list = r; } catch (e) {}
  }
  if (!$("#cal")) return;
  renderCal();
  const L = DI.list;
  $("#d-count").textContent = L.total ? `${L.total} page${L.total === 1 ? "" : "s"}` : "";
  $("#dlist").innerHTML = L.rows.length ? L.rows.map(r => `<a href="#/diary/${r.dt}" class="${r.dt === DI.dt ? "on" : ""}">
      <div class="b">${DAYN[dObj(r.dt).getDay()].slice(0, 3)}, ${dmy(r.dt)} <span class="sub" style="float:right">${r.words} w</span></div>
      <div class="sn">${esc(r.snippet) || "<i>(picture)</i>"}</div></a>`).join("")
    : `<div class="empty" style="padding:20px">${DI.q ? "Nothing found." : "No pages yet - start writing today."}</div>`;
  const NL = L.notes || [];
  $("#n-count").textContent = L.notes_total ? `${L.notes_total}` : "";
  $("#nlist").innerHTML = NL.length ? NL.map(n => `<a href="#/note/${n.id}" class="${n.id === DI.nid ? "on" : ""}">
      <div class="b">📝 ${esc(n.title)} <span class="sub" style="float:right">${n.words} w</span></div>
      <div class="sn">${esc(n.snippet) || `<i>edited ${dmy(n.updated_at)}</i>`}</div></a>`).join("")
    : `<div class="empty" style="padding:14px">${DI.q ? "No note matches." : "No notes yet - press “+ New note”, or type a title (not a date) on a day page."}</div>`;
}
/** "2026-11-16", "16-Nov-26", "16-Nov-2026", "16/11/2026", "Monday, 16-Nov-26" -> "2026-11-16" (else null). */
function titleDate(v) {
  v = String(v || "").trim().replace(/^[A-Za-z]+,\s*/, "");
  let m = v.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (m) return v;
  m = v.match(/^(\d{1,2})[-\s/]([A-Za-z]{3})[a-z]*[-\s/](\d{2}|\d{4})$/);
  if (m) { const mi = MON.findIndex(x => x.toLowerCase() === m[2].toLowerCase()); if (mi >= 0) { const y = m[3].length === 2 ? "20" + m[3] : m[3]; return `${y}-${String(mi + 1).padStart(2, "0")}-${m[1].padStart(2, "0")}`; } }
  m = v.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$/);
  if (m) return `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
  return null;
}
const dayTitle = dt => `${DAYN[dObj(dt).getDay()]}, ${dmy(dt)}`;
async function newNote(title) {
  if (DI.dirty) await diarySave();
  const r = await api("note_create", {}, { title });
  if (r.existing) toast(`“${r.title}” already exists - opened it`);
  location.hash = "#/note/" + r.id;
  return r;
}

async function viewDiary(dt, nid) {
  if (DI.dirty) await diarySave();
  const fresh = !$("#ed");
  if (nid) { DI.dt = null; DI.nid = nid; if (!DI.month) DI.month = today().slice(0, 7); }
  else {
    dt = /^\d{4}-\d{2}-\d{2}$/.test(dt || "") ? dt : today();
    DI.dt = dt; DI.nid = null;
    if (!DI.month || DI.month !== dt.slice(0, 7)) DI.month = dt.slice(0, 7);
  }
  if (fresh) {
    $("#app").innerHTML = `<div class="diary">
      <div><div class="card"><div id="cal" class="cal"></div>
        <div style="padding:0 12px 10px;display:flex;gap:6px"><button class="sm" id="d-today">Today</button>
          <input id="d-q" placeholder="Search the diary…" value="${esc(DI.q)}" style="flex:1"></div>
        <div class="hd" style="border-top:1px solid var(--line)">Days <span class="sub" id="d-count"></span></div>
        <div class="dlist" id="dlist"></div>
        <div class="hd" style="border-top:1px solid var(--line)">Notes <span class="sub" id="n-count"></span><span style="flex:1"></span>
          <button class="sm" id="n-new" title="A page with its own title, not tied to a day">+ New note</button></div>
        <div class="dlist" id="nlist"></div></div></div>
      <div class="card" style="overflow:visible">
        <div class="dhead"><button class="ghost sm d-day" id="d-prev" title="Previous day (Alt+←)">‹</button>
          <input id="d-title" class="d-title" spellcheck="false" title="Day page: type a title that is not a date to start a new note (Enter). Note: edit to rename.">
          <button class="ghost sm d-day" id="d-next" title="Next day (Alt+→)">›</button><input type="date" id="d-pick" class="d-day" style="width:140px">
          <span class="dstat" id="d-stat"></span><button class="ghost sm danger" id="d-del" title="Delete this note" hidden>🗑</button></div>
        <div class="tbar" id="tbar">
          <button data-c="undo" title="Undo (Ctrl+Z)">↶</button><button data-c="redo" title="Redo (Ctrl+Y)">↷</button><i class="sep"></i>
          <select id="t-block" title="Style"><option value="P">Normal</option><option value="H1">Heading 1</option><option value="H2">Heading 2</option>
            <option value="H3">Heading 3</option><option value="BLOCKQUOTE">Quote</option><option value="PRE">Code</option></select><i class="sep"></i>
          <button data-c="bold" title="Bold (Ctrl+B)"><b>B</b></button><button data-c="italic" title="Italic (Ctrl+I)"><i>I</i></button>
          <button data-c="underline" title="Underline (Ctrl+U)"><u>U</u></button><button data-c="strikeThrough" title="Strike"><s>S</s></button><i class="sep"></i>
          <span class="sw" title="Text colour">A ${["#18202b","#d7443a","#0f9d63","#2f6fde","#b7791f","#7c5cff"].map(c => `<b data-fc="${c}" style="background:${c}"></b>`).join("")}</span><i class="sep"></i>
          <span class="sw" title="Highlight">▮ ${["#fff3a3","#c9f2d8","#ffd6d2","#d7e6ff"].map(c => `<b data-hc="${c}" style="background:${c}"></b>`).join("")}<b data-hc="transparent" title="No highlight" style="background:linear-gradient(135deg,#fff 45%,#d7443a 50%,#fff 55%)"></b></span><i class="sep"></i>
          <button data-c="insertUnorderedList" title="Bullet list">• ≡</button><button data-c="insertOrderedList" title="Numbered list">1. ≡</button>
          <button data-c="outdent" title="Outdent">⇤</button><button data-c="indent" title="Indent">⇥</button>
          <button data-c="justifyLeft" title="Align left">⫷</button><button data-c="justifyCenter" title="Centre">≡</button><i class="sep"></i>
          <button id="t-link" title="Link (Ctrl+K)">🔗</button><button id="t-img" title="Picture (or paste a screenshot)">🖼</button>
          <button data-c="insertHorizontalRule" title="Line">―</button><button id="t-time" title="Insert the time">⏱</button>
          <button data-c="removeFormat" title="Clear formatting">⨯</button>
          <input type="file" id="t-file" accept="image/*" multiple hidden></div>
        <div class="ed" id="ed" contenteditable="true" spellcheck="true" data-ph="Write about today - the market, your trades, what you felt, what you learned…  (paste screenshots straight in)"></div>
      </div></div>`;
    diaryWire();
  }
  $$(".d-day").forEach(x => x.hidden = !!nid);
  $("#d-del").hidden = !nid;
  const ed = $("#ed");
  ed.contentEditable = "false"; ed.innerHTML = ""; diaryStatus("Loading…");
  if (nid) {
    $("#d-title").value = ""; ed.dataset.ph = "Write your note - rules, setups, ideas, checklists…  (paste screenshots straight in)";
    let n; try { n = await api("note_get", { id: nid }); } catch (e) { diaryStatus(""); toast(e.message, true); return (location.hash = "#/diary"); }
    if (DI.nid !== nid) return;
    DI.title = n.title; $("#d-title").value = n.title;
    ed.innerHTML = cleanHTML(n.html || ""); ed.contentEditable = "true"; DI.dirty = false;
    diaryStatus(`Note · ${n.words} words · edited ${dmy(n.updated_at)}`);
    if (!n.html) ed.focus();
    return diaryLoadList(true);
  }
  ed.dataset.ph = "Write about today - the market, your trades, what you felt, what you learned…  (paste screenshots straight in)";
  DI.title = dayTitle(dt); $("#d-title").value = DI.title;
  $("#d-pick").value = dt;
  let d; try { d = await api("diary_get", { dt }); } catch (e) { diaryStatus(""); return toast(e.message, true); }
  if (DI.dt !== dt) return;
  ed.innerHTML = cleanHTML(d.html || ""); ed.contentEditable = "true"; DI.dirty = false;
  diaryStatus(d.updated_at ? `Saved · ${d.words} words` : (dt === today() ? "New page" : "No entry for this day"));
  if (!d.html) ed.focus();
  diaryLoadList(DI.list && DI.list.month === DI.month);
}

function diaryWire() {
  const ed = $("#ed");
  const ti = $("#d-title");
  ti.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); ti.blur(); } if (e.key === "Escape") { ti.value = DI.title || ""; ti.blur(); } };
  ti.onchange = async () => {
    const v = ti.value.trim().replace(/\s+/g, " ");
    if (!v || v === DI.title) { ti.value = DI.title || ""; return; }
    try {
      if (DI.nid) {                                       // a note: rename (titles are unique)
        const r = await api("note_rename", {}, { id: DI.nid, title: v });
        DI.title = r.title; ti.value = r.title; toast("Note renamed"); diaryLoadList(true);
        return;
      }
      const d = titleDate(v);                             // a day page: a date goes to that day, anything else = a new note
      ti.value = DI.title;
      if (d) { location.hash = "#/diary/" + d; return; }
      await newNote(v);
    } catch (e) { ti.value = DI.title || ""; toast(e.message, true); }
  };
  $("#n-new").onclick = async () => {
    const t = new Date(), stamp = `${dmy(today())} ${String(t.getHours()).padStart(2, "0")}:${String(t.getMinutes()).padStart(2, "0")}`;
    try { await newNote("New note " + stamp); setTimeout(() => { const x = $("#d-title"); if (x) { x.focus(); x.select(); } }, 400); }
    catch (e) { toast(e.message, true); }
  };
  $("#d-del").onclick = async () => {
    if (!DI.nid) return;
    if (!confirm(`Delete the note “${DI.title}”? This cannot be undone.`)) return;
    try { DI.dirty = false; clearTimeout(DI.timer); await api("note_delete", {}, { id: DI.nid }); toast("Note deleted"); location.hash = "#/diary"; }
    catch (e) { toast(e.message, true); }
  };
  document.execCommand("styleWithCSS", false, true);
  const changed = () => { DI.dirty = true; diaryStatus("Editing…"); clearTimeout(DI.timer); DI.timer = setTimeout(diarySave, 1000); syncBar(); };
  ed.addEventListener("input", changed);
  ed.addEventListener("blur", () => DI.dirty && diarySave());
  const syncBar = () => {
    $$("#tbar button[data-c]").forEach(b => { try { b.classList.toggle("on", ["bold","italic","underline","strikeThrough","insertUnorderedList","insertOrderedList"].includes(b.dataset.c) && document.queryCommandState(b.dataset.c)); } catch (e) {} });
    try { const v = String(document.queryCommandValue("formatBlock") || "").toUpperCase().replace(/[<>]/g, ""); $("#t-block").value = ["H1","H2","H3","BLOCKQUOTE","PRE"].includes(v) ? v : "P"; } catch (e) {}
  };
  DI.syncBar = syncBar;
  let saved = null;
  const keepSel = () => { const s = getSelection(); if (s.rangeCount && ed.contains(s.anchorNode)) saved = s.getRangeAt(0).cloneRange(); };
  const backSel = () => { ed.focus(); if (saved) { const s = getSelection(); s.removeAllRanges(); s.addRange(saved); } };
  const cmd = (c, v = null) => { backSel(); document.execCommand(c, false, v); changed(); };
  $("#tbar").addEventListener("mousedown", e => { if (e.target.closest("button,b")) { e.preventDefault(); keepSel(); } });
  $$("#tbar button[data-c]").forEach(b => b.onclick = () => cmd(b.dataset.c));
  $$("#tbar [data-fc]").forEach(b => b.onclick = () => cmd("foreColor", b.dataset.fc));
  $$("#tbar [data-hc]").forEach(b => b.onclick = () => cmd("hiliteColor", b.dataset.hc));
  $("#t-block").onmousedown = keepSel;
  $("#t-block").onchange = e => cmd("formatBlock", e.target.value);
  $("#t-time").onclick = () => cmd("insertHTML", `<b>${new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</b>&nbsp;`);
  const addImgs = async files => {
    for (const f of files) {
      if (!f.type.startsWith("image/")) continue;
      try { const src = await imageData(f); cmd("insertHTML", `<p><img src="${src}" alt=""></p><p><br></p>`); } catch (e) { toast(e.message, true); }
    }
  };
  $("#t-img").onclick = () => { keepSel(); $("#t-file").click(); };
  $("#t-file").onchange = e => { addImgs([...e.target.files]); e.target.value = ""; };
  const link = () => {
    keepSel();
    const txt = saved ? saved.toString() : "";
    openDialog({ title: "Link", ok: "Insert",
      body: `<label class="field"><span>Address</span><input name="url" placeholder="https://…" value="https://"></label>
        ${txt ? "" : `<label class="field"><span>Text</span><input name="txt"></label>`}`,
      onOk: root => {
        let u = fv(root, "url"); if (!u || u === "https://") return false;
        if (!/^(https?:|mailto:)/i.test(u)) u = "https://" + u;
        backSel();
        if (txt) document.execCommand("createLink", false, u);
        else document.execCommand("insertHTML", false, `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(fv(root, "txt") || u)}</a>&nbsp;`);
        changed();
      } });
  };
  $("#t-link").onclick = link;
  ed.addEventListener("paste", e => {
    const cd = e.clipboardData; if (!cd) return;
    const imgs = [...cd.files].filter(f => f.type.startsWith("image/"));
    if (imgs.length) { e.preventDefault(); keepSel(); addImgs(imgs); return; }
    const html = cd.getData("text/html");
    if (html) { e.preventDefault(); document.execCommand("insertHTML", false, cleanHTML(html.replace(/<!--(Start|End)Fragment-->/g, ""))); changed(); }
  });
  ed.addEventListener("drop", e => {
    const imgs = [...(e.dataTransfer?.files || [])].filter(f => f.type.startsWith("image/"));
    if (imgs.length) { e.preventDefault(); keepSel(); addImgs(imgs); }
  });
  ed.addEventListener("click", e => { const a = e.target.closest("a"); if (a && (e.ctrlKey || e.metaKey)) window.open(a.href, "_blank"); });
  ed.addEventListener("keydown", e => {
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && k === "s") { e.preventDefault(); DI.dirty = true; diarySave(); }
    if ((e.ctrlKey || e.metaKey) && k === "k") { e.preventDefault(); link(); }
    if (e.key === "Tab") { e.preventDefault(); cmd(e.shiftKey ? "outdent" : "indent"); }
  });
  $("#d-prev").onclick = () => location.hash = "#/diary/" + addDays(DI.dt, -1);
  $("#d-next").onclick = () => location.hash = "#/diary/" + addDays(DI.dt, 1);
  $("#d-today").onclick = () => location.hash = "#/diary/" + today();
  $("#d-pick").onchange = e => { if (e.target.value) location.hash = "#/diary/" + e.target.value; };
  let tm; $("#d-q").oninput = e => { clearTimeout(tm); tm = setTimeout(() => { DI.q = e.target.value.trim(); diaryLoadList(); }, 250); };
}
document.addEventListener("selectionchange", () => { const ed = $("#ed"); if (ed && document.activeElement === ed && DI.syncBar) DI.syncBar(); });
document.addEventListener("keydown", e => {
  if (!$("#ed") || !e.altKey) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); $("#d-prev").click(); }
  if (e.key === "ArrowRight") { e.preventDefault(); $("#d-next").click(); }
});

// ------------------------------------------------------------------ portfolio (cash stocks, weighted average cost)
const PF = { broker: store.get("pfb", ""), sym: "", q: "", closed: false, data: null };
const qty = v => N(v) === null ? "–" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: 4 });
const pct = v => N(v) === null ? "" : `${Number(v) > 0 ? "+" : ""}${Number(v).toFixed(2)}%`;
const brokerTag = t => t.broker === "RAX"
  ? `<span class="pill adj" title="Adjustment entry">RAX adj</span>${t.adj_broker ? ` <span class="sub">→ ${esc(t.adj_broker)}</span>` : ""}`
  : esc(t.broker);

async function viewPortfolio() {
  $("#app").innerHTML = `<div class="card filters"><div class="pfb" id="pf-b"></div><div class="spacer"></div>
      <label><input type="checkbox" id="pf-closed" ${PF.closed ? "checked" : ""}> closed positions</label>
      <label title="portfolio trades with broker “deleted” - left out of holdings"><input type="checkbox" id="pf-del" ${PF.del ? "checked" : ""}> show deleted <span class="sub" id="pf-ndel"></span></label>
      <button class="primary" id="pf-add">+ Add trade</button></div>
    <div class="kpis" id="pf-k"></div><div id="pf-note"></div>
    <div class="card" style="margin-bottom:14px"><div class="hd">Holdings <span class="sub" id="pf-hn"></span></div><div class="tw" id="pf-h"></div></div>
    <div class="card" id="pf-cw" style="margin-bottom:14px" ${PF.closed ? "" : "hidden"}><div class="hd">Closed positions <span class="sub">(realised P&amp;L)</span></div><div class="tw" id="pf-c"></div></div>
    <div class="card"><div class="hd">Trades <span id="pf-sym"></span><span class="spacer"></span>
      <input id="pf-q" placeholder="Search symbol / ref / note…" value="${esc(PF.q)}" style="width:220px;font-weight:400"></div><div class="tw" id="pf-t"></div></div>`;
  $("#pf-add").onclick = () => pfDialog();
  $("#pf-closed").onchange = e => { PF.closed = e.target.checked; $("#pf-cw").hidden = !PF.closed; };
  $("#pf-del").onchange = e => { PF.del = e.target.checked; pfTxns(); };
  let tm; $("#pf-q").oninput = e => { clearTimeout(tm); tm = setTimeout(() => { PF.q = e.target.value.trim(); pfTxns(); }, 250); };
  pfLoad();
}
async function pfLoad() {
  let d; try { d = PF.data = await api("pf", { broker: PF.broker }); } catch (e) { return showErr(e); }
  if (!$("#pf-h")) return;
  if (PF.broker && !d.buckets.some(b => b.broker === PF.broker)) { PF.broker = ""; store.set("pfb", ""); return pfLoad(); }
  $("#pf-b").innerHTML = [{ broker: "", open: null }, ...d.buckets].map(b => `<button class="sm ${b.broker === PF.broker ? "on" : ""}" data-b="${esc(b.broker)}">
      ${b.broker === "" ? "All brokers" : b.broker === "RAX" ? "RAX adj" : esc(b.broker)}${b.open !== null ? ` <span class="small" style="opacity:.7">${b.open}</span>` : ""}</button>`).join("");
  $$("#pf-b button").forEach(b => b.onclick = () => { PF.broker = b.dataset.b; store.set("pfb", PF.broker); pfLoad(); });
  const K = d.kpi;
  $("#pf-k").innerHTML = `
    <div class="card kpi"><div class="l">Invested</div><div class="v">${inr(K.cost, false)}</div><div class="s">${K.count} holding${K.count === 1 ? "" : "s"}</div></div>
    <div class="card kpi"><div class="l">Current value</div><div class="v">${inr(K.value, false)}</div><div class="s">${K.ltp_dt ? "close of " + dmy(K.ltp_dt) : "no prices"}</div></div>
    <div class="card kpi"><div class="l">Unrealised P&amp;L</div><div class="v ${cls(K.unreal)}">${inr(K.unreal)}</div><div class="s ${cls(K.unreal)}">${pct(K.unreal_pct)}</div></div>
    <div class="card kpi"><div class="l">Day's change</div><div class="v ${cls(K.day)}">${inr(K.day)}</div><div class="s">last close vs previous</div></div>
    <div class="card kpi"><div class="l">Realised P&amp;L</div><div class="v ${cls(K.realised)}">${inr(K.realised)}</div><div class="s">booked on sells (avg cost)</div></div>`;
  $("#pf-note").innerHTML = K.unpriced ? `<div class="note warn" style="margin-bottom:12px">${K.unpriced} holding${K.unpriced === 1 ? " has" : "s have"} no price in the market database - counted at cost.</div>` : "";
  $("#pf-hn").textContent = PF.broker ? `· ${PF.broker === "RAX" ? "RAX adjustments (not linked to a broker)" : PF.broker}` : "· all brokers";
  const all = !PF.broker;
  $("#pf-h").innerHTML = d.rows.length ? `<table class="t"><thead><tr><th>Symbol</th><th class="r">Qty</th><th class="r">Avg</th><th class="r">Invested</th>
      <th class="r">LTP</th><th class="r">Value</th><th class="r">Unrealised</th><th class="r">Day</th><th class="r">Realised</th><th class="r">Weight</th></tr></thead><tbody>
      ${d.rows.map(r => `<tr class="click ${r.sym === PF.sym ? "sel" : ""}" data-s="${esc(r.sym)}">
        <td><span class="b">${esc(r.sym)}</span>${r.short ? ` <span class="pill warn" title="Sold more than was held at some point - check the trades">sold &gt; held</span>` : ""}
          ${all && r.brokers.length ? `<div class="sub">${r.brokers.map(b => `${b.broker === "RAX" ? "RAX adj" : esc(b.broker)} ${qty(b.qty)}`).join(" · ")}</div>` : `<div class="sub">since ${dmy(r.first_dt)}</div>`}</td>
        <td class="r">${qty(r.qty)}</td><td class="r">${px(r.avg)}</td><td class="r">${inr(r.cost, false)}</td>
        <td class="r">${px(r.ltp)}${r.ltp_dt && K.ltp_dt && r.ltp_dt < K.ltp_dt ? `<div class="sub">${dmy(r.ltp_dt)}</div>` : ""}</td>
        <td class="r">${r.value === null ? "–" : inr(r.value, false)}</td>
        <td class="r"><span class="${cls(r.unreal)}">${inr(r.unreal)}</span><div class="sub ${cls(r.unreal)}">${pct(r.unreal_pct)}</div></td>
        <td class="r"><span class="${cls(r.day)}">${inr(r.day)}</span><div class="sub ${cls(r.day)}">${pct(r.day_pct)}</div></td>
        <td class="r">${Math.abs(r.realised) > 0.005 ? plSpan(r.realised) : "–"}</td>
        <td class="r">${r.weight === null ? "–" : r.weight.toFixed(1) + "%"}</td></tr>`).join("")}</tbody></table>`
    : `<div class="empty"><b>No holdings${PF.broker ? " at " + esc(PF.broker) : ""}</b>Add your first trade with “+ Add trade”.</div>`;
  $("#pf-c").innerHTML = d.closed.length ? `<table class="t"><thead><tr><th>Symbol</th><th>Held</th><th class="r">Trades</th><th class="r">Realised P&amp;L</th></tr></thead><tbody>
      ${d.closed.map(r => `<tr class="click ${r.sym === PF.sym ? "sel" : ""}" data-s="${esc(r.sym)}"><td class="b">${esc(r.sym)}</td><td>${dmy(r.first_dt)} → ${dmy(r.last_dt)}</td>
        <td class="r">${r.trades}</td><td class="r">${plSpan(r.realised)}</td></tr>`).join("")}</tbody></table>`
    : `<div class="empty" style="padding:20px">No closed positions.</div>`;
  $$("#pf-h tr[data-s], #pf-c tr[data-s]").forEach(tr => tr.onclick = () => { PF.sym = PF.sym === tr.dataset.s ? "" : tr.dataset.s; pfLoad(); });
  pfTxns();
}
async function pfTxns() {
  $("#pf-sym").innerHTML = PF.sym ? `<span class="chip" id="pf-x" title="Show all">${esc(PF.sym)} ✕</span>` : "";
  if ($("#pf-x")) $("#pf-x").onclick = () => { PF.sym = ""; pfLoad(); };
  if ($("#pf-ndel") && PF.data) $("#pf-ndel").textContent = PF.data.deleted ? `(${PF.data.deleted})` : "";
  let rows; try { rows = await api("pf_txns", { sym: PF.sym, broker: PF.broker, q: PF.q, deleted: PF.del ? 1 : "" }); } catch (e) { $("#pf-t").innerHTML = `<div class="errbox">${esc(e.message)}</div>`; return; }
  $("#pf-t").innerHTML = rows.length ? `<table class="t"><thead><tr><th>Date</th><th>Symbol</th><th>Side</th><th class="r">Qty</th><th class="r">Avg price</th><th class="r">Amount</th>
      <th>Broker</th><th>Trade ref</th><th>Note</th><th></th></tr></thead><tbody>
      ${rows.map(t => `<tr><td>${dmy(t.dt)}</td><td class="b">${esc(t.sym)}</td><td><span class="pill ${t.side}">${t.side === "B" ? "Buy" : "Sell"}</span></td>
        <td class="r">${qty(t.qty)}</td><td class="r">${px(t.price)}</td><td class="r">${inr(t.qty * t.price, false)}</td><td>${brokerTag(t)}</td>
        <td class="small">${esc(t.ref)}</td><td class="small">${esc(t.note)}</td>
        <td class="r"><button class="sm ghost" data-e="${t.id}">Edit</button><button class="sm ghost danger" data-d="${t.id}">✕</button></td></tr>`).join("")}</tbody></table>`
    : `<div class="empty" style="padding:20px">No trades${PF.sym || PF.q ? " match" : " yet"}.</div>`;
  $$("#pf-t [data-e]").forEach(b => b.onclick = () => pfDialog(rows.find(t => t.id == b.dataset.e)));
  $$("#pf-t [data-d]").forEach(b => b.onclick = async () => {
    const t = rows.find(x => x.id == b.dataset.d);
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Delete?"; setTimeout(() => { b.dataset.sure = ""; b.textContent = "✕"; }, 3000); return; }
    try { await api("pf_delete", { id: t.id }); toast(`Deleted ${t.sym} ${t.side === "B" ? "buy" : "sell"} of ${dmy(t.dt)}`); pfLoad(); } catch (e) { toast(e.message, true); }
  });
}
function pfDialog(t = null) {
  const names = PF.data ? PF.data.brokers : ["ICICI", "Dhan", "Zerodha"];
  const b0 = t ? t.broker : "";                          // new trade: broker always starts blank - pick it each time
  openDialog({ title: t ? `Edit trade · ${esc(t.sym)}` : "Add portfolio trade", ok: t ? "Save" : "Add",
    left: `<span class="sub" id="pf-amt"></span>`,
    body: `<div class="row"><label class="field"><span>Date</span><input type="date" name="dt" required value="${t ? t.dt : today()}"></label>
        <label class="field"><span>Broker</span><input name="broker" list="pf-dlb" required value="${esc(b0)}" placeholder="ICICI / Dhan / Zerodha / RAX"></label></div>
      <datalist id="pf-dlb">${names.map(n => `<option value="${esc(n)}">`).join("")}<option value="RAX">adjustment entry</option></datalist>
      <div id="pf-adj" class="note warn" style="margin-bottom:10px" hidden><b>RAX = adjustment entry</b> - opening balance, transfer, bonus / split (Buy at price 0), correction.
        Changes qty and average cost; a RAX sell takes shares out at the average cost with no realised P&amp;L.
        <label class="field" style="margin:8px 0 0"><span>Adjusts the holding at</span><select name="adj_broker"><option value="">— own RAX bucket —</option>
          ${names.map(n => `<option ${t && t.adj_broker === n ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label></div>
      <label class="field"><span>Symbol</span><input name="sym" list="pf-dls" required autocomplete="off" value="${esc(t ? t.sym : PF.sym)}" style="text-transform:uppercase" placeholder="e.g. RELIANCE"></label>
      <datalist id="pf-dls"></datalist>
      <div class="field"><span>Side</span><div class="seg b" id="pf-side"><button type="button" data-v="B">Buy</button><button type="button" data-v="S">Sell</button></div></div>
      <div class="row"><label class="field"><span>Qty</span><input name="qty" required inputmode="decimal" value="${t ? +t.qty : ""}"></label>
        <label class="field"><span>Avg price</span><input name="price" inputmode="decimal" value="${t ? +t.price : ""}"></label></div>
      <div class="row"><label class="field"><span>Trade ref</span><input name="ref" value="${esc(t ? t.ref : "")}" placeholder="order / trade no."></label>
        <label class="field"><span>Note</span><input name="note" value="${esc(t ? t.note : "")}"></label></div>
      <div id="pf-hold" class="sub"></div>`,
    onOpen: root => {
      let side = t ? t.side : "B";
      const seg = () => $$("#pf-side button", root).forEach(b => b.classList.toggle("on", b.dataset.v === side));
      $$("#pf-side button", root).forEach(b => b.onclick = () => { side = b.dataset.v; seg(); });
      seg(); root.dataset.side = side;
      $("#pf-side", root).addEventListener("click", () => root.dataset.side = side);
      const bi = root.querySelector("[name=broker]"), si = root.querySelector("[name=sym]");
      const isAdj = () => /^rax\b/i.test(bi.value.trim());
      const adj = () => { $("#pf-adj", root).hidden = !isAdj(); hold(); };
      const amt = () => { const q = N(fv(root, "qty").replace(/,/g, "")), p = N(fv(root, "price").replace(/,/g, "")); $("#pf-amt").textContent = q && p !== null ? "Amount " + inr(q * p, false) : ""; };
      const hold = () => {               // what is held now at that broker - a quick check before a sell
        const s = si.value.trim().toUpperCase(), b = isAdj() ? (root.querySelector("[name=adj_broker]").value || "RAX") : bi.value.trim();
        const r = PF.data && PF.data.rows.find(x => x.sym === s);
        const at = r && r.brokers.find(x => x.broker.toLowerCase() === b.toLowerCase());
        $("#pf-hold", root).textContent = s && PF.data && !PF.broker ? (at ? `Held at ${b}: ${qty(at.qty)} @ ${px(at.avg)}` : `Nothing held in ${s} at ${b || "this broker"}.`) : "";
      };
      bi.oninput = adj; root.querySelector("[name=adj_broker]").onchange = hold;
      root.querySelector("[name=qty]").oninput = amt; root.querySelector("[name=price]").oninput = amt;
      let st; si.oninput = () => { hold(); clearTimeout(st); const q = si.value.trim(); if (q.length < 1) return;
        st = setTimeout(async () => { try { const r = await api("cash_search", { q }); $("#pf-dls").innerHTML = r.map(x => `<option value="${esc(x.symbol)}">${esc(x.name || "")}</option>`).join(""); } catch (e) {} }, 200); };
      adj(); amt();
    },
    onOk: async root => {
      const broker = fv(root, "broker");
      const body = { id: t ? t.id : 0, dt: fv(root, "dt"), broker: /^rax\b/i.test(broker) ? "RAX" : broker, adj_broker: fv(root, "adj_broker"),
        sym: fv(root, "sym").toUpperCase(), side: root.dataset.side || "B", qty: fv(root, "qty"), price: fv(root, "price"), ref: fv(root, "ref"), note: fv(root, "note") };
      await api("pf_save", {}, body);
      toast(t ? "Trade saved" : `Added ${body.side === "B" ? "buy" : "sell"} ${body.sym}`);
      PF.sym = body.sym; pfLoad();
    } });
}


// ------------------------------------------------------------------ app-level export (diary + trades + portfolio to a folder)
$("#expBtn").onclick = async () => {
  if (DI.dirty) await diarySave();
  let info; try { info = await api("export_info"); } catch (e) { return toast(e.message, true); }
  const dir = store.get("expDir", "") || info.dir;
  openDialog({ title: "Export to folder", ok: "Export",
    body: `<label class="field"><span>Folder</span><input name="dir" value="${esc(dir)}" spellcheck="false"></label>
      <div class="note">Writes, inside this folder:<br>
        <b>diary\\</b> one <code>.html</code> page per diary day (opens in a browser, pictures included)<br>
        <b>trades\\</b> one <code>.json</code> per trade - the trade, its legs and its daily journal<br>
        <b>portfolio.json</b> portfolio trades and positions · <b>export.json</b> what was exported<br>
        Exporting again updates only the files that changed, and removes diary / trade files for days or trades you have deleted.</div>
      <div class="sub" style="margin-top:8px">Default comes from <code>TRADE_DATA_DIR</code> in <code>web\\.env</code>${info.from_env ? "" : " (not set - using the built-in default)"}; a folder typed here is remembered in this browser.
        <a href="#" id="exp-def">use default</a></div>`,
    onOpen: root => { $("#exp-def", root).onclick = e => { e.preventDefault(); root.querySelector("[name=dir]").value = info.dir; }; },
    onOk: async root => {
      const d = fv(root, "dir");
      toast("Exporting…");
      const r = await api("export_run", {}, { dir: d });
      store.set("expDir", d === info.dir ? "" : d);
      const line = (n, c) => `<tr><td class="b">${n}</td><td class="r">${c.files}</td><td class="r">${c.new}</td><td class="r">${c.updated}</td><td class="r">${c.same}</td><td class="r">${c.removed}</td></tr>`;
      setTimeout(() => openDialog({ title: "Export done", ok: "Close",
        body: `<div class="sub" style="margin-bottom:8px">${esc(r.dir)} · ${esc(r.at)}</div>
          <table class="t"><thead><tr><th></th><th class="r">Files</th><th class="r">New</th><th class="r">Updated</th><th class="r">Unchanged</th><th class="r">Removed</th></tr></thead>
          <tbody>${line("diary", r.diary)}${r.notes ? line("notes", r.notes) : ""}${line("trades", r.trades)}</tbody></table>
          <div class="sub" style="margin-top:8px">portfolio.json: ${r.portfolio.trades} trades, ${r.portfolio.positions} positions (${r.portfolio.file === "same" ? "unchanged" : r.portfolio.file})</div>`,
        onOk: () => true }), 50);
    } });
};

// ------------------------------------------------------------------ sortable tables (every table with a header row)
// Click a column header to sort, click again to reverse. Numbers / ₹ / % and dates sort by value (largest / newest first),
// text A→Z; blank and "–" cells stay at the bottom. The choice is remembered per table.
const MONI = Object.fromEntries(MON.map((m, i) => [m, i]));
const DMY = /(\d{2})-([A-Z][a-z]{2})-(\d{2})\b/;
function sortKey(td) {
  if (td.dataset.v !== undefined) { const n = Number(td.dataset.v); return td.dataset.v === "" ? null : (isNaN(n) ? td.dataset.v.toLowerCase() : n); }
  const t = td.innerText.trim();
  if (!t || t === "–" || t === "-") return null;
  const first = t.split(/\s+/)[0];
  if (/^[+\-−]?₹?[\d,]*\.?\d+%?$/.test(first)) return Number(first.replace(/[₹,%+]/g, "").replace("−", "-"));
  const d = t.match(DMY);
  if (d && (t.startsWith(d[0]) || /^(closed|last)\b/i.test(t))) return new Date(2000 + +d[3], MONI[d[2]] ?? 0, +d[1]).getTime();
  return t.toLowerCase();
}
function tableId(tb) { return (location.hash.split("/")[1] || "list") + ":" + $$("thead th", tb).map(th => th.textContent.trim()).join("|"); }
function sortTable(tb, col, dir) {
  const body = tb.tBodies[0]; if (!body) return;
  const rows = [...body.rows].map((r, i) => ({ r, i, k: r.cells[col] ? sortKey(r.cells[col]) : null }));
  rows.sort((a, b) => {
    if (a.k === null || b.k === null) return a.k === null && b.k === null ? a.i - b.i : (a.k === null ? 1 : -1);
    let c = typeof a.k === "number" && typeof b.k === "number" ? a.k - b.k : String(a.k).localeCompare(String(b.k), "en", { numeric: true });
    return (c || (a.i - b.i) * dir) * dir;
  });
  rows.forEach(x => body.appendChild(x.r));
  $$("thead th", tb).forEach((th, i) => { th.classList.toggle("on", i === col); const a = th.querySelector(".sa"); if (a) a.textContent = i === col ? (dir > 0 ? "▲" : "▼") : ""; });
}
function makeSortable(tb) {
  if (tb.dataset.srt || !tb.tHead || !tb.tBodies[0] || tb.tBodies[0].rows.length < 2) return;
  tb.dataset.srt = "1";
  const id = tableId(tb), saved = store.get("sort", {})[id];
  $$("thead th", tb).forEach((th, i) => {
    if (!th.textContent.trim()) return;                 // blank header (bar, buttons): not sortable
    th.classList.add("srt"); th.title = th.title || "Sort";
    th.insertAdjacentHTML("beforeend", `<span class="sa"></span>`);
    th.onclick = () => {
      const cur = store.get("sort", {});
      let dir;
      if (cur[id] && cur[id].col === i) dir = -cur[id].dir;
      else { const k = [...tb.tBodies[0].rows].map(r => r.cells[i] ? sortKey(r.cells[i]) : null).find(v => v !== null); dir = typeof k === "number" ? -1 : 1; }
      cur[id] = { col: i, dir }; store.set("sort", cur);
      sortTable(tb, i, dir);
    };
  });
  if (saved && saved.col < tb.tHead.rows[0].cells.length) sortTable(tb, saved.col, saved.dir);
}
new MutationObserver(() => $$("table.t").forEach(makeSortable)).observe(document.body, { childList: true, subtree: true });

// ------------------------------------------------------------------ leg grid (quick add + editable leg list)
// One row per leg. New rows: Buy/Sell · CE / PE / FUT / CASH · expiry · strike (ATM marked) · lots (or shares) · price
// (that day's open, until you type one). Existing legs (edit mode): the contract is fixed; side, lots, entry, exit and
// remark can be changed, and a leg can be deleted.
const GC = { exp: {}, chain: {}, quote: {} };             // caches per symbol / expiry / day
async function gExp(sym, dt) { const k = sym + "|" + dt; return GC.exp[k] || (GC.exp[k] = api("expiries", { sym, dt }).catch(() => ({ rows: [] }))); }
async function gChain(sym, expdt, dt) { const k = [sym, expdt, dt].join("|"); return GC.chain[k] || (GC.chain[k] = api("chain", { sym, expdt, dt }).catch(() => ({ rows: [] }))); }
async function gQuote(p) { const k = JSON.stringify(p); return GC.quote[k] || (GC.quote[k] = api("quote", p).catch(() => null)); }
const TYPES = [["CE", "CE"], ["PE", "PE"], ["FUT", "FUT"], ["CASH", "Cash"]];
const rowType = r => r.kind === "OPT" ? r.opt : r.kind;

class LegGrid {
  /** el: container; ctx(): { sym, dt } for new rows; opts.edit = existing-legs mode (shows entry / exit / remark). */
  constructor(el, ctx, opts = {}) { this.el = el; this.ctx = ctx; this.edit = !!opts.edit; this.rows = []; this.deleted = []; this.onChange = opts.onChange || (() => {}); }
  add(r = {}) {
    const prev = this.rows.filter(x => !x.id).slice(-1)[0];
    const row = { side: "S", kind: "OPT", opt: "CE", lots: 1, ...(prev ? { kind: prev.kind, opt: prev.opt === "CE" ? "PE" : prev.opt, expdt: prev.expdt, side: prev.side } : {}),
                  ...r, _k: Math.random().toString(36).slice(2), _px: false };
    this.rows.push(row); this.render(); this.refresh(row);
    return row;
  }
  load(legs) {
    this.rows = legs.map(l => ({ id: l.id, kind: l.kind, side: l.side, opt: l.opt, sym: l.sym, expdt: (l.expdt || "").slice(0, 10), stk: l.stk === null ? null : +l.stk,
      lot: +l.lot || 1, lots: l.lots === null ? null : +l.lots, qty: +l.qty, entry_dt: (l.entry_dt || "").slice(0, 10), entry_px: +l.entry_px,
      exit_dt: l.exit_dt ? l.exit_dt.slice(0, 10) : "", exit_px: l.exit_px === null ? "" : +l.exit_px, remark: l.remark || "", label: l.label.slice(2),
      last_px: l.last_px, pl: l.pl, _k: "L" + l.id, _px: true, _orig: null }));
    this.rows.forEach(r => r._orig = JSON.stringify(this.payload(r)));
    this.deleted = []; this.render();
  }
  payload(r) {
    const c = this.ctx();
    const p = { id: r.id || 0, kind: r.kind, side: r.side, sym: (r.sym || c.sym || "").toUpperCase(), entry_dt: r.entry_dt || c.dt, entry_px: r.entry_px, remark: r.remark || "", lot: r.lot || "" };
    if (r.kind === "CASH") p.qty = r.qty; else { p.expdt = r.expdt; p.lots = r.lots; }
    if (r.kind === "OPT") { p.stk = r.stk; p.opt = r.opt; }
    if (this.edit) { p.exit_dt = r.exit_dt || ""; p.exit_px = r.exit_px === "" || r.exit_px === null || r.exit_px === undefined ? "" : r.exit_px; }
    return p;
  }
  changed() { return [...this.rows.filter(r => !r.id || JSON.stringify(this.payload(r)) !== r._orig)]; }
  units(r) { return r.kind === "CASH" ? (+r.qty || 0) : (+r.lots || 0) * (+r.lot || 1); }

  async refresh(r) {                                          // fill expiry / strike / price lists of a new row
    if (r.id) return;
    const c = this.ctx(), sym = (r.sym || c.sym || "").toUpperCase(), dt = r.entry_dt || c.dt;
    r.info = "";
    if (!sym) { r.info = "symbol?"; return this.render(); }
    if (r.kind === "CASH") {
      const q = await gQuote({ kind: "CASH", sym, dt });
      r.lot = 1; if (!r._px) r.entry_px = q ? q.o : ""; if (!q) r.info = "no price";
      return this.render();
    }
    const ex = await gExp(sym, dt);
    r.exps = (ex.rows || []).filter(x => r.kind === "OPT" || +x.fut);
    if (!r.exps.length) { r.info = `no ${r.kind === "FUT" ? "futures" : "options"} on ${dmy(ex.dt || dt)}`; return this.render(); }
    if (!r.exps.some(x => x.expdt === r.expdt)) r.expdt = r.exps[0].expdt;
    if (r.kind === "FUT") {
      const q = await gQuote({ kind: "FUT", sym, dt, expdt: r.expdt });
      r.lot = (q && q.lot) || +(r.exps.find(x => x.expdt === r.expdt) || {}).lot || r.lot || 1;
      if (!r._px) r.entry_px = q ? q.o : ""; if (!q) r.info = "no price";
      return this.render();
    }
    const ch = await gChain(sym, r.expdt, dt);
    r.chain = ch; r.lot = ch.lot || +(r.exps.find(x => x.expdt === r.expdt) || {}).lot || r.lot || 1;
    const rows = (ch.rows || []).filter(x => x[r.opt]);
    if (!rows.length) { r.info = "no strikes"; return this.render(); }
    r.atm = ch.cash ? rows.reduce((a, x) => Math.abs(x.stk - ch.cash) < Math.abs(a - ch.cash) ? x.stk : a, rows[0].stk) : rows[Math.floor(rows.length / 2)].stk;
    if (!rows.some(x => x.stk === r.stk)) r.stk = r.atm;
    if (!r._px) { const x = rows.find(y => y.stk === r.stk); r.entry_px = x && x[r.opt] ? x[r.opt].o : ""; }
    this.render();
  }

  render() {
    const E = this.edit, net = this.rows.reduce((a, r) => a + (r.side === "S" ? 1 : -1) * this.units(r) * (+r.entry_px || 0) * (r.kind === "FUT" ? 0 : 1), 0);
    const head = `<tr><th>Side</th><th>Type</th><th>Contract</th><th class="r">Lots / qty</th>${E ? "<th>Entry</th>" : ""}<th class="r">Price</th>
      ${E ? "<th>Exit date</th><th class='r'>Exit px</th><th>Remark</th>" : "<th class='r'>Value</th>"}<th></th></tr>`;
    const body = this.rows.map(r => {
      const fixed = !!r.id, u = this.units(r);
      let contract;
      if (fixed) contract = `<b>${esc(r.label)}</b>`;
      else if (r.kind === "CASH") contract = (E ? `<input data-f="sym" value="${esc(r.sym || "")}" class="gx-sym" list="dl-sym"> ` : "") + `<span class="sub">${E ? "" : esc((r.sym || this.ctx().sym || "").toUpperCase()) + " "}shares</span>`;
      else {
        const exps = r.exps || [];
        contract = (E ? `<input data-f="sym" value="${esc(r.sym || "")}" class="gx-sym" list="dl-sym" title="symbol"> ` : "") + `<select data-f="expdt">${exps.map(x => `<option value="${x.expdt}" ${x.expdt === r.expdt ? "selected" : ""}>${dmy(x.expdt)}${+x.fut ? " · M" : ""}</option>`).join("") || `<option>${esc(r.info || "…")}</option>`}</select>`;
        if (r.kind === "OPT") {
          const rows = ((r.chain || {}).rows || []).filter(x => x[r.opt]);
          contract += ` <select data-f="stk">${rows.map(x => `<option value="${x.stk}" ${x.stk === r.stk ? "selected" : ""}>${px(x.stk)}${x.stk === r.atm ? " ◆ATM" : ""} · ${px(x[r.opt].o)}</option>`).join("") || `<option>${esc(r.info || "…")}</option>`}</select>`;
        }
      }
      const lotsCell = r.kind === "CASH" ? `<input data-f="qty" value="${r.qty ?? ""}" inputmode="decimal" class="gx-n" placeholder="shares">`
        : `<input data-f="lots" value="${r.lots ?? 1}" inputmode="decimal" class="gx-n"><div class="sub">× ${r.lot || "?"} = ${fmt(u)}</div>`;
      return `<tr data-k="${r._k}" class="${fixed && r.exit_dt ? "gx-closed" : ""}">
        <td><button type="button" class="gx-side ${r.side}" data-act="side">${r.side === "B" ? "BUY" : "SELL"}</button></td>
        <td>${fixed ? `<span class="sub">${{ CASH: "Cash", FUT: "FUT", OPT: r.opt }[r.kind]}</span>` : `<select data-f="type">${TYPES.map(([v, l]) => `<option value="${v}" ${rowType(r) === v ? "selected" : ""}>${l}</option>`).join("")}</select>`}</td>
        <td>${contract}${r.info && !fixed ? `<div class="sub neg">${esc(r.info)}</div>` : ""}</td>
        <td class="r">${lotsCell}</td>
        ${E ? `<td><input type="date" data-f="entry_dt" value="${r.entry_dt || this.ctx().dt || ""}"></td>` : ""}
        <td class="r"><input data-f="entry_px" value="${r.entry_px ?? ""}" inputmode="decimal" class="gx-n"></td>
        ${E ? `<td><input type="date" data-f="exit_dt" value="${r.exit_dt || ""}"></td>
               <td class="r"><input data-f="exit_px" value="${r.exit_px ?? ""}" inputmode="decimal" class="gx-n" placeholder="open"></td>
               <td><input data-f="remark" value="${esc(r.remark || "")}" class="gx-rm"></td>`
            : `<td class="r num">${u && r.entry_px ? "₹" + fmt(u * r.entry_px) : "–"}</td>`}
        <td><button type="button" class="ghost sm danger" data-act="del" title="remove this leg">✕</button></td></tr>`;
    }).join("");
    this.el.innerHTML = `<table class="t gx">${head}${body || `<tr><td colspan="9" class="empty">No legs - add one below.</td></tr>`}</table>
      <div class="gx-foot"><button type="button" class="sm" data-act="add">+ Add leg</button>
        <span class="sub">${this.rows.length} leg${this.rows.length === 1 ? "" : "s"}${this.rows.length && !E ? ` · ${net >= 0 ? "net credit" : "net debit"} <b>₹${fmt(Math.abs(net))}</b>` : ""}${E && this.changed().length + this.deleted.length ? ` · <b>${this.changed().length + this.deleted.length} unsaved change(s)</b>` : ""}</span></div>`;
    this.wire();
    this.onChange();
  }
  wire() {
    $$("tr[data-k]", this.el).forEach(tr => {
      const r = this.rows.find(x => x._k === tr.dataset.k);
      $$("[data-f]", tr).forEach(inp => inp.onchange = () => {
        const f = inp.dataset.f, v = inp.value;
        if (f === "type") { if (v === "CASH" || v === "FUT") { r.kind = v; } else { r.kind = "OPT"; r.opt = v; } r._px = false; return this.refresh(r); }
        if (f === "sym") { r.sym = v.trim().toUpperCase(); r._px = false; r.expdt = ""; r.stk = null; return this.refresh(r); }
        if (f === "expdt") { r.expdt = v; r._px = false; return this.refresh(r); }
        if (f === "stk") { r.stk = +v; r._px = false; return this.refresh(r); }
        if (f === "entry_px") { r.entry_px = v === "" ? "" : +v; r._px = true; return this.render(); }
        if (f === "lots" || f === "qty" || f === "exit_px") { r[f] = v === "" ? "" : +v; return this.render(); }
        r[f] = v;
        if (f === "entry_dt" && !r.id) { r._px = false; return this.refresh(r); }
        this.render();
      });
      $$("[data-act=side]", tr).forEach(b => b.onclick = () => { r.side = r.side === "B" ? "S" : "B"; this.render(); });
      $$("[data-act=del]", tr).forEach(b => b.onclick = () => {
        if (r.id) this.deleted.push(r.id);
        this.rows = this.rows.filter(x => x !== r); this.render();
      });
    });
    $$("[data-act=add]", this.el).forEach(b => b.onclick = () => this.add(this.edit ? { entry_dt: this.ctx().dt, sym: this.ctx().sym } : {}));
  }
  refreshAll() { this.rows.filter(r => !r.id).forEach(r => { r._px = r._px && !!r.entry_px; this.refresh(r); }); }
}

// ------------------------------------------------------------------ quick add: one screen, trade + legs
/** Auto name: Stock (proper case) + Strategy (each word capitalised, no spaces) + date ddMonyy, letters / digits only.
 *  BIOCON + "Put Buy" + 2026-11-03 -> BioconPutBuy03Nov26 · BAJAJ-AUTO -> Bajajauto · M&M -> Mm */
function tradeAutoName(sym, strategy, dt) {
  const cap = w => w ? w[0].toUpperCase() + w.slice(1).toLowerCase() : "";
  const stock = cap(String(sym || "").replace(/[^A-Za-z0-9]/g, ""));
  const strat = String(strategy || "").split(/[^A-Za-z0-9]+/).filter(Boolean).map(cap).join("");
  let day = "";
  if (/^\d{4}-\d{2}-\d{2}/.test(dt || "")) { const [y, m, d] = dt.slice(0, 10).split("-"); day = d + MON[+m - 1] + y.slice(2); }
  return stock + strat + day;
}
async function copyName(text, btn) {
  try { await navigator.clipboard.writeText(text); }
  catch (e) { const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
  if (btn) { const o = btn.textContent; btn.textContent = "✓"; setTimeout(() => btn.textContent = o, 1200); }
  toast(`Copied "${text}"`);
}
function quickAdd() {
  const dt0 = S.meta.fo_latest || S.meta.latest || today();
  let nameDirty = false, grid;
  openDialog({
    title: "New trade", ok: "Save trade",
    body: `
      <div class="row">
        <label class="field" style="flex:0 0 140px"><span>Date</span><input type="date" name="dt" value="${dt0}"></label>
        <label class="field"><span>Symbol</span><input name="sym" list="dl-sym" autocomplete="off" required placeholder="NIFTY, RELIANCE…" style="text-transform:uppercase"></label>
        <label class="field"><span>Strategy</span><input name="strategy" list="dl-strategy" placeholder="Short Straddle…"></label>
        <label class="field"><span>Broker</span><input name="broker" list="dl-broker" value="" placeholder="pick the broker"></label>
      </div>
      <label class="field"><span>Name <i class="muted">(made up for you - change it if you like)</i></span><input name="name" maxlength="120"></label>
      <div class="hd" style="padding:6px 0 4px">Legs <span class="sub">price = that day's open · ◆ = ATM · FUT has no premium in the net</span></div>
      <div id="qa-grid"></div>
      <details class="qa-more"><summary>More details <span class="sub">plan, capital, max loss, target, tags</span></summary>
        <label class="field"><span>Description / plan</span><textarea name="description" rows="2"></textarea></label>
        <div class="row">
          <label class="field"><span>Capital / margin ₹</span><input name="capital" inputmode="decimal"></label>
          <label class="field"><span>Max loss ₹</span><input name="max_loss" inputmode="decimal"></label>
          <label class="field"><span>Target ₹</span><input name="target" inputmode="decimal"></label>
        </div>
        <label class="field"><span>Tags <i class="muted">(comma separated)</i></span><input name="tags"></label>
      </details>`,
    onOpen: b => {
      $("#dlg").classList.add("wide");
      $("#dlg").addEventListener("close", () => $("#dlg").classList.remove("wide"), { once: true });
      const E = n => b.querySelector(`[name="${n}"]`);
      const autoName = () => { if (!nameDirty) E("name").value = tradeAutoName(E("sym").value, E("strategy").value, E("dt").value); };
      grid = new LegGrid($("#qa-grid", b), () => ({ sym: E("sym").value.trim().toUpperCase(), dt: E("dt").value }));
      b._grid = grid;
      E("name").oninput = () => { nameDirty = E("name").value.trim() !== ""; };
      E("strategy").oninput = autoName;
      let tm;
      const symChanged = () => { autoName(); clearTimeout(tm); tm = setTimeout(async () => {
        try { const r = await api("fo_syms", { dt: E("dt").value }); $("#dl-sym").innerHTML = r.syms.map(s => `<option value="${esc(s)}">`).join(""); } catch (e) {}
        if (!grid.rows.length && E("sym").value.trim()) grid.add(); else grid.refreshAll();
      }, 350); };
      E("sym").oninput = symChanged; E("dt").onchange = () => { autoName(); grid.refreshAll(); };
      autoName(); grid.render();
      api("fo_syms", { dt: dt0 }).then(r => { $("#dl-sym").innerHTML = r.syms.map(s => `<option value="${esc(s)}">`).join(""); }).catch(() => {});
    },
    onOk: async b => {
      const g = b._grid, f = n => fv(b, n);
      if (!f("sym")) throw new Error("Symbol is required");
      if (!g.rows.length) throw new Error("Add at least one leg");
      const body = { sym: f("sym").toUpperCase(), dt: f("dt"), name: f("name"), auto_name: !nameDirty, strategy: f("strategy"), broker: f("broker"),
                     description: f("description"), capital: f("capital"), max_loss: f("max_loss"), target: f("target"), tags: f("tags"),
                     legs: g.rows.map(r => g.payload(r)) };
      const r = await api("quick_trade", {}, body);
      await loadMeta();
      toast(`Saved "${r.name}" with ${r.legs} leg${r.legs === 1 ? "" : "s"}`);
      location.hash = "#/t/" + r.id;
    },
  });
}

// ------------------------------------------------------------------ editable leg list on a trade
function editLegs(t, legs, addNew = false) {
  const card = $("#legs");
  const sym0 = (legs[0] && legs[0].sym) || "";
  card.innerHTML = `<div id="lg-grid"></div><div class="row" style="padding:10px 12px;gap:8px;justify-content:flex-end">
      <span class="sub" style="flex:1">Contract fixed for saved legs - delete and add to change it. Exit date + price closes a leg; clear both to reopen it.</span>
      <button class="ghost" id="lg-cancel">Cancel</button><button class="primary" id="lg-save">Save legs</button></div>`;
  // new legs start on the trade's latest price day (its legs' last data day), else the latest F&O day
  const day0 = legs.map(l => (l.last_dt || "").slice(0, 10)).filter(Boolean).sort().pop() || S.meta.fo_latest || S.meta.latest;
  const g = new LegGrid($("#lg-grid"), () => ({ sym: sym0, dt: day0 }), { edit: true });
  g.load(legs);
  if (addNew || !legs.length) g.add({ sym: sym0, entry_dt: day0 });
  $("#t-legedit").hidden = true;
  $("#lg-cancel").onclick = () => viewTrade(t.id, true);
  $("#lg-save").onclick = async e => {
    const ch = g.changed();
    if (!ch.length && !g.deleted.length) return viewTrade(t.id, true);
    if (g.deleted.length && !confirm(`Delete ${g.deleted.length} leg(s)?`)) return;
    e.target.disabled = true;
    try {
      const r = await api("save_legs", {}, { trade_id: t.id, legs: ch.map(x => g.payload(x)), delete: g.deleted });
      toast(`Legs saved${r.deleted ? `, ${r.deleted} deleted` : ""}`); viewTrade(t.id, true);
    } catch (err) { toast(err.message, true); e.target.disabled = false; }
  };
}
// ------------------------------------------------------------------ start
(async () => {
  try { await loadMeta(); } catch (e) { return showErr(e); }
  if (!store.get("pxLtp", false)) {         // once: F&O legs are now valued at the last traded price - recalculate the stored daily P&L
    try { const r = await api("rebuild"); store.set("pxLtp", true); if (r.rebuilt) toast(`Recalculated ${r.rebuilt} trade${r.rebuilt === 1 ? "" : "s"} at last traded prices`); } catch (e) {}
  }
  route();
})();
let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { if (CUR && location.hash.startsWith("#/t/")) drawChart($("#chart"), CUR.days.filter(x => N(x.close_pl) !== null), CUR.legs); }, 200); });
</script>
</body>
</html>
