<?php
/**
 * Option chain - history and backtest.
 * Pick a symbol and a past date: every expiry's chain is shown on one page. Click a price to buy / sell it
 * (or build a calendar spread), place it as a backtest trade, then step to the next date: every trade is
 * valued again on that day. Data: NSE F&O bhavcopy (tblfo). Trades: oc_bt_trade / oc_bt_leg in rcstock.
 *
 * Start with oc.bat (php -S localhost:8090) and open http://localhost:8090/oc.php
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
<title>Option Chain Backtest</title>
<style>
:root {
  --bg: #f3f5f8; --card: #fff; --ink: #172033; --muted: #667085; --line: #e2e6ec; --soft: #f6f8fb; --soft2: #eef2f7;
  --accent: #1f5fbf; --buy: #0d8457; --buy-bg: #e3f4ec; --sell: #c2372a; --sell-bg: #fbe8e5;
  --call: #f2f7ff; --put: #fff5f5; --itm: #fffbe6; --atm: #ffe9a8; --warn: #a15c00; --warn-bg: #fff2d6;
  --mono: ui-monospace, "Cascadia Mono", Consolas, monospace; --sans: "Segoe UI", system-ui, Roboto, Arial, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f1216; --card: #171b21; --ink: #e5e8ec; --muted: #98a1ad; --line: #2a3038; --soft: #1d2229; --soft2: #232932;
    --accent: #5b9bf0; --buy: #3ccf91; --buy-bg: #11301f; --sell: #ff6e61; --sell-bg: #3a1a17;
    --call: #16202d; --put: #261a1c; --itm: #2a2614; --atm: #4a3d12; --warn: #f0b04a; --warn-bg: #3a2a10;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 13px/1.4 var(--sans); }
button, input, select { font: inherit; color: var(--ink); }
input, select { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 5px 7px; }
button { cursor: pointer; border: 1px solid var(--line); background: var(--soft); border-radius: 6px; padding: 5px 10px; }
button:hover:not(:disabled) { border-color: var(--muted); } button:disabled { opacity: .45; cursor: default; }
button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
button.ghost { background: transparent; } button.tiny { padding: 1px 7px; font-size: 12px; }
button.danger { color: var(--sell); border-color: var(--sell); background: transparent; }
.num { font-variant-numeric: tabular-nums; } .muted { color: var(--muted); } .small { font-size: 12px; }
.pos { color: var(--buy); } .neg { color: var(--sell); }
header.top { position: sticky; top: 0; z-index: 30; background: var(--card); border-bottom: 1px solid var(--line); }
.bar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding: 8px 14px; }
.brand { font-weight: 700; font-size: 15px; margin-right: 6px; }
.grp { display: inline-flex; align-items: center; gap: 4px; }
.grp label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-right: 2px; }
.seg { display: inline-flex; } .seg button { border-radius: 0; margin-left: -1px; }
.seg button:first-child { border-radius: 6px 0 0 6px; margin-left: 0; } .seg button:last-child { border-radius: 0 6px 6px 0; }
.seg button.on { background: var(--accent); border-color: var(--accent); color: #fff; }
#dt { min-width: 150px; font-variant-numeric: tabular-nums; }
#symIn { width: 130px; text-transform: uppercase; }
.strip { display: flex; flex-wrap: wrap; gap: 6px; padding: 6px 14px 8px; border-top: 1px solid var(--line); background: var(--soft); align-items: center; }
.chip { border: 1px solid var(--line); background: var(--card); border-radius: 999px; padding: 2px 9px; font-size: 12px; white-space: nowrap; }
.chip b { font-variant-numeric: tabular-nums; }
.chip.exp { cursor: pointer; user-select: none; } .chip.exp.on { background: var(--accent); color: #fff; border-color: var(--accent); }
.chip.fut { cursor: pointer; } .chip.fut:hover { border-color: var(--accent); }
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 500px; gap: 12px; padding: 12px 14px 40px; align-items: start; }
@media (max-width: 1100px) { .layout { grid-template-columns: 1fr; } }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; margin-bottom: 12px; }
.card-h { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 8px 12px; border-bottom: 1px solid var(--line); }
.card-h h2 { font-size: 14px; margin: 0; } .card-h .grow { flex: 1; }
.card-b { padding: 10px 12px; }
.side { position: sticky; top: 104px; max-height: calc(100vh - 116px); overflow: auto; }
.scroll { overflow-x: auto; }
table.oc { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
table.oc th, table.oc td { padding: 3px 6px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
table.oc th { font-size: 11px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .3px; background: var(--soft); position: sticky; top: 0; }
table.oc td.gl { border-left: 2px solid var(--line); }
td.px.op { font-weight: 500; color: var(--muted); }
table.oc td.k { text-align: center; font-weight: 700; background: var(--soft2); }
table.oc td.c { background: var(--call); } table.oc td.p { background: var(--put); }
table.oc td.c.itm, table.oc td.p.itm { background: var(--itm); }
table.oc tr.atm td { background: var(--atm) !important; }
table.oc tr.mk td { padding: 0; border-bottom: 0; background: transparent !important; text-align: left; }
table.oc tr.mk td div { border-top: 2px solid var(--mkc); line-height: 1; height: 0; position: relative; }
table.oc tr.mk td span { position: relative; top: -8px; left: 50%; transform: translateX(-50%); display: inline-block; background: var(--mkc); color: #fff;
  font-size: 11px; font-weight: 700; padding: 1px 8px; border-radius: 999px; white-space: nowrap; }
table.oc tr.mk.o { --mkc: #c27c0e; } table.oc tr.mk.c { --mkc: #1f5fbf; }
.spoto { color: #c27c0e; font-weight: 700; } .spotc { color: #1f5fbf; font-weight: 700; }
table.oc th.gc { text-align: center; color: var(--buy); } table.oc th.gp { text-align: center; color: var(--sell); }
td.px { position: relative; font-weight: 600; min-width: 92px; }
td.px .bs { display: none; position: absolute; left: 3px; top: 50%; transform: translateY(-50%); gap: 2px; }
td.px:hover .bs { display: inline-flex; }
.bs button { padding: 0 5px; font-size: 11px; line-height: 16px; border-radius: 4px; font-weight: 700; }
.bs .b { background: var(--buy); border-color: var(--buy); color: #fff; } .bs .s { background: var(--sell); border-color: var(--sell); color: #fff; }
td.px.in-ticket { outline: 2px solid var(--accent); outline-offset: -2px; }
td.c .oih { margin-left: auto; }
.oih { display: block; height: 3px; border-radius: 2px; background: currentColor; opacity: .35; margin-top: 1px; }
.empty { padding: 30px; text-align: center; color: var(--muted); }
.error { margin: 12px 14px; padding: 10px 12px; border-radius: 8px; background: var(--sell-bg); color: var(--sell); font-weight: 600; }
.legrow { display: grid; grid-template-columns: 46px 1fr 44px 70px 90px 22px; gap: 6px; align-items: center; padding: 4px 0; border-bottom: 1px dashed var(--line); }
.legrow input { width: 100%; padding: 3px 5px; }
.sidebtn { font-weight: 700; padding: 2px 0; width: 46px; }
.sidebtn.buy { background: var(--buy-bg); color: var(--buy); border-color: var(--buy); } .sidebtn.sell { background: var(--sell-bg); color: var(--sell); border-color: var(--sell); }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 8px; }
.row .grow { flex: 1; }
.calb { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
.calb label { display: block; font-size: 11px; color: var(--muted); margin-bottom: 2px; }
.calb select, .calb input { width: 100%; }
.tsum { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; }
.tsum b { font-size: 15px; }
.trade { border: 1px solid var(--line); border-radius: 8px; margin-top: 8px; }
.trade-h { display: flex; gap: 8px; align-items: center; padding: 6px 8px; background: var(--soft); border-radius: 8px 8px 0 0; flex-wrap: wrap; }
.trade-h .nm { font-weight: 700; } .trade-h .grow { flex: 1; } .trade-h .pl { font-weight: 700; font-size: 14px; }
.st { font-size: 11px; padding: 0 7px; border-radius: 99px; font-weight: 600; background: var(--soft2); color: var(--muted); }
.st.open { background: var(--buy-bg); color: var(--buy); } .st.expired { background: var(--warn-bg); color: var(--warn); }
.st.closed { background: var(--soft2); color: var(--muted); }
.legs-wrap { overflow-x: auto; }
table.legs { width: 100%; border-collapse: collapse; font-size: 12px; font-variant-numeric: tabular-nums; }
table.legs td, table.legs th { padding: 3px 5px; border-top: 1px solid var(--line); text-align: right; white-space: nowrap; }
table.legs th { font-size: 10px; color: var(--muted); text-transform: uppercase; font-weight: 600; }
table.legs td.l, table.legs th.l { text-align: left; }
table.legs td.l { white-space: normal; min-width: 150px; }
.flag { font-size: 10px; color: var(--warn); }
.trade-f { display: flex; gap: 6px; padding: 6px 8px; flex-wrap: wrap; border-top: 1px solid var(--line); }
.path { padding: 6px 8px; border-top: 1px solid var(--line); }
.path svg { width: 100%; height: 70px; display: block; }
.path .days { max-height: 170px; overflow-y: auto; }
.path table { width: 100%; font-size: 11px; border-collapse: collapse; font-variant-numeric: tabular-nums; }
.path td { padding: 1px 4px; text-align: right; } .path td:first-child { text-align: left; }
#toasts { position: fixed; right: 14px; bottom: 14px; z-index: 80; display: flex; flex-direction: column; gap: 6px; max-width: 420px; }
.toast { background: var(--ink); color: var(--bg); padding: 8px 12px; border-radius: 8px; }
.toast.err { background: var(--sell); color: #fff; }
.loading { opacity: .55; pointer-events: none; }
kbd { font-family: var(--mono); font-size: 11px; border: 1px solid var(--line); border-bottom-width: 2px; border-radius: 4px; padding: 0 4px; background: var(--soft); }
.exph { display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; }
.exph .big { font-weight: 700; font-size: 14px; }
</style>
</head>
<body>
<header class="top">
  <div class="bar">
    <span class="brand">Option chain · backtest</span>
    <a href="oc_strategy.php" id="stratLink" class="small" style="color:var(--accent);text-decoration:none" title="test sell-at-open / buy-back-at-close over many days">strategy test →</a>
    <a href="ocr.php" class="small" style="color:var(--accent);text-decoration:none" title="daily OI range report across expiries">OI report →</a>
    <a href="bt.php" class="small" style="color:var(--accent);text-decoration:none" title="backtests and saved runs">backtests →</a>
    <span class="grp"><label for="symIn">Symbol</label><input id="symIn" list="symList" autocomplete="off" spellcheck="false"><datalist id="symList"></datalist></span>
    <span class="grp"><label for="dt">Date</label>
      <button id="prevDt" title="previous trading day (←)">◀</button>
      <select id="dt"></select>
      <button id="nextDt" title="next trading day (→)">▶</button>
      <button id="latestDt" class="ghost tiny" title="latest day in the data">latest</button>
      <input id="jumpDt" type="date" title="jump to a date" style="width:130px">
    </span>
    <span class="grp"><label>View</label><span class="seg" id="viewSeg"><button data-v="chains" class="on">Chains</button><button data-v="grid">Strike × expiry</button></span></span>
    <span class="grp"><label for="nStk">Strikes</label><select id="nStk"><?php foreach ([6, 10, 14, 20, 30, 0] as $n): ?><option value="<?= $n ?>" <?= $n === 10 ? 'selected' : '' ?>><?= $n ? "±$n" : 'all' ?></option><?php endforeach; ?></select></span>
    <span class="grp"><label>Price</label><span class="seg" id="basisSeg"><button data-b="cls" class="on" title="bhavcopy closing price">Close</button><button data-b="lst" title="last traded price">LTP</button></span></span>
  </div>
  <div class="strip" id="strip"><span class="muted small">loading…</span></div>
</header>

<?php if ($setupError !== ''): ?>
  <div class="error"><?= h($setupError) ?></div>
<?php endif; ?>

<div class="layout">
  <main id="chains"><div class="empty">Pick a symbol and a date.</div></main>

  <aside class="side">
    <section class="card">
      <div class="card-h"><h2>Ticket</h2><span class="muted small" id="tkDate"></span><span class="grow"></span>
        <span class="seg" id="tkFill" title="price every leg fills at (each leg can be changed below)"><button data-f="opn" class="on">fill at Open</button><button data-f="cls">at Close</button></span>
        <button class="ghost tiny" id="tkClear">clear</button></div>
      <div class="card-b">
        <div id="tkLegs"><div class="muted small">Hover a price in the chain and press <b class="pos">B</b> or <b class="neg">S</b>. Legs fill at the <b>Open</b>; switch a leg (or all, above) to Close if you want.</div></div>
        <div class="row small" id="tkTotals"></div>
        <div class="row">
          <input id="tkName" placeholder="trade name (optional)" class="grow" maxlength="60">
          <select id="tkInto" title="place as a new trade, or add the legs to an open trade (a roll)"><option value="0">new trade</option></select>
          <button class="primary" id="tkPlace" disabled>Place</button>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="card-h"><h2>Trades</h2><span class="muted small" id="trAsOf"></span><span class="grow"></span>
        <span class="seg" id="trScope"><button data-s="sym" class="on">this symbol</button><button data-s="all">all</button></span></div>
      <div class="card-b">
        <div class="tsum" id="trSum"></div>
        <div id="trList"></div>
      </div>
    </section>
    <p class="muted small" style="padding:0 4px">Keys: <kbd>←</kbd> <kbd>→</kbd> previous / next day. P&amp;L is gross (no charges), at bhavcopy prices.
      A trade filled at the Open shows its intraday result (Open → Close) on its entry day.
      A leg past its expiry is valued at its expiry-day price.</p>
  </aside>
</div>
<div id="toasts"></div>

<script>
"use strict";
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const API = "oc_api.php";
const S = { dates: [], sym: "", dt: "", chain: null, view: "chains", n: 10, basis: "cls", expOn: null, ticket: [], trades: [], scope: "sym", paths: {}, fill: "opn" };
const FILL = { opn: "Open", cls: "Close", custom: "typed" };

const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const f2 = v => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const f0 = v => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const rs = v => (v < 0 ? "-₹" : "₹") + f0(Math.abs(v));
const pn = v => v > 0 ? "pos" : v < 0 ? "neg" : "";
const kOi = v => v === null || v === undefined ? "-" : Math.abs(v) >= 1e7 ? (v / 1e7).toFixed(2) + "cr" : Math.abs(v) >= 1e5 ? (v / 1e5).toFixed(1) + "L" : f0(v);
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dmy = d => d ? `${d.slice(8, 10)}-${MON[+d.slice(5, 7) - 1]}-${d.slice(2, 4)}` : "";
const wd = d => new Date(d + "T00:00:00").toLocaleDateString("en-GB", { weekday: "short" });
function toast(m, err = false) { const t = document.createElement("div"); t.className = "toast" + (err ? " err" : ""); t.textContent = m; $("#toasts").appendChild(t); setTimeout(() => t.remove(), err ? 7000 : 3500); }
async function api(a, params = {}, body) {
  const q = new URLSearchParams({ a, basis: S.basis, ...params });
  let r, j;
  try {
    r = await fetch(`${API}?${q}`, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    j = await r.json();
  } catch (e) { throw new Error(`cannot reach oc_api.php (${e.message})`); }
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
const store = { get(k, d) { try { const v = localStorage.getItem("oc." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
                set(k, v) { try { localStorage.setItem("oc." + k, JSON.stringify(v)); } catch { /* private window */ } } };
function saveUrl() { const u = new URLSearchParams({ sym: S.sym, dt: S.dt, view: S.view }); history.replaceState(null, "", "?" + u); }
const legKey = L => `${L.expdt}|${L.opt}|${L.opt === "XX" ? 0 : Number(L.stk)}`;
const legLabel = L => L.opt === "XX" ? `FUT ${dmy(L.expdt)}` : `${f0(L.stk)} ${L.opt} ${dmy(L.expdt)}`;

// ------------------------------------------------------------------ boot
async function boot() {
  const u = new URLSearchParams(location.search);
  S.view = u.get("view") || store.get("view", "chains");
  S.n = +store.get("n", 10); $("#nStk").value = String(S.n);
  S.basis = store.get("basis", "cls");
  S.scope = store.get("scope", "sym");
  S.ticket = store.get("ticket", []);
  S.fill = "opn";                                        // always start at the Open
  S.ticket.forEach(L => { if (L.fill !== "custom") L.fill = "opn"; });   // a ticket kept from an earlier visit too (typed prices stay)
  syncSegs();
  let meta;
  try { meta = await api("meta"); } catch (e) { $("#strip").innerHTML = `<span class="neg">${esc(e.message)}</span>`; return; }
  S.dates = meta.dates;
  $("#dt").innerHTML = S.dates.map(d => `<option value="${d}">${dmy(d)} · ${wd(d)}</option>`).join("");
  $("#jumpDt").min = S.dates[0]; $("#jumpDt").max = S.dates[S.dates.length - 1];
  S.dt = S.dates.includes(u.get("dt")) ? u.get("dt") : (store.get("dt", null) && S.dates.includes(store.get("dt"))) ? store.get("dt") : meta.latest;
  S.sym = (u.get("sym") || store.get("sym", "NIFTY")).toUpperCase();
  $("#strip").innerHTML = `<span class="muted small">data ${esc(meta.fo_table)} · trades in ${esc(meta.trade_db)} · ${S.dates.length} trading days ${dmy(S.dates[0])} → ${dmy(meta.latest)}</span>`;
  await goDate(S.dt, true);
}
function syncSegs() {
  $$("#viewSeg button").forEach(b => b.classList.toggle("on", b.dataset.v === S.view));
  $$("#basisSeg button").forEach(b => b.classList.toggle("on", b.dataset.b === S.basis));
  $$("#trScope button").forEach(b => b.classList.toggle("on", b.dataset.s === S.scope));
  $$("#tkFill button").forEach(b => b.classList.toggle("on", b.dataset.f === S.fill));
}

// ------------------------------------------------------------------ date + symbol
async function goDate(dt, first = false) {
  if (!S.dates.includes(dt)) {                            // snap to the nearest trading day on or before
    const before = S.dates.filter(d => d <= dt); dt = before.length ? before[before.length - 1] : S.dates[0];
  }
  S.dt = dt; store.set("dt", dt);
  $("#dt").value = dt; $("#jumpDt").value = dt;
  const i = S.dates.indexOf(dt);
  $("#prevDt").disabled = i <= 0; $("#nextDt").disabled = i >= S.dates.length - 1;
  $("#tkDate").textContent = `entry ${dmy(dt)}`;
  try {
    const syms = await api("symbols", { dt });
    $("#symList").innerHTML = syms.map(s => `<option value="${esc(s)}">`).join("");
    if (!syms.includes(S.sym)) { if (!first) toast(`${S.sym} has no options on ${dmy(dt)}`, true); S.sym = syms.includes("NIFTY") ? "NIFTY" : syms[0] || ""; }
  } catch (e) { toast(e.message, true); }
  $("#symIn").value = S.sym;
  await loadAll();
}
async function loadAll() {
  saveUrl(); store.set("sym", S.sym);
  document.body.classList.add("loading");
  try { await Promise.all([loadChain(), loadTrades()]); } finally { document.body.classList.remove("loading"); }
}
async function loadChain() {
  if (!S.sym) { $("#chains").innerHTML = `<div class="empty">No symbols on this date.</div>`; return; }
  try { S.chain = await api("chain", { sym: S.sym, dt: S.dt }); }
  catch (e) { S.chain = null; $("#chains").innerHTML = `<div class="empty">${esc(e.message)}</div>`; renderStrip(); return; }
  const exps = S.chain.expiries.map(e => e.expdt);
  const saved = store.get("exp." + S.sym, null);                   // remember which expiries you look at, per symbol (by distance)
  if (!S.expOn || S.expOn.sym !== S.sym) S.expOn = { sym: S.sym, n: saved ?? Math.min(4, exps.length), pick: null };
  renderStrip(); renderChains(); renderTicket();
}

// ------------------------------------------------------------------ strip: spot, futures, expiry chips
function visibleExpiries() {
  const ex = S.chain ? S.chain.expiries : [];
  if (S.expOn.pick) return ex.filter(e => S.expOn.pick.includes(e.expdt));
  return ex.slice(0, S.expOn.n || ex.length);
}
// where the spot came from: tblcm (cash bhavcopy) or the F&O underlying price
function spotBadge(c) {
  if (c.spot_src === "tblyahoo") return `<span class="small pos" style="font-weight:600">✓ tblyahoo</span>`;
  if (c.spot_src === "tblcm") return `<span class="small pos" style="font-weight:600">✓ tblcm ${c.spot_ss ? esc(c.spot_ss) : "(Dhan)"}</span>`;
  const t = c.spot_table || "tblcm";
  return `<span class="small neg" style="font-weight:600">✗ ${c.cm_table === false ? "no " + t + " table" : "not in " + t} · F&amp;O price</span>`;
}
function spotTip(c) {
  if (c.spot_src === "tblyahoo") return `Index close from tblyahoo for ${c.dt}` + (c.fo_spot ? `\nF&O underlying price ${f2(c.fo_spot)} (diff ${f2(c.spot - c.fo_spot)})` : "");
  if (c.spot_src === "tblcm") return `Cash close from tblcm (series ${c.spot_ss || "blank - Dhan"}) for ${c.dt}` +
    (c.fo_spot ? `\nF&O underlying price ${f2(c.fo_spot)} (diff ${f2(c.spot - c.fo_spot)})` : "");
  const t = c.spot_table || "tblcm";
  return c.cm_table === false ? `Table ${t} was not found in FO_DB_NAME / DB_NAME - using the F&O underlying price`
    : `${S.sym} has no ${t === "tblyahoo" ? "tblyahoo or tblcm" : "tblcm (series EQ or blank)"} row for ${c.dt} - using the F&O bhavcopy underlying price`;
}
function renderStrip() {
  const c = S.chain;
  if (!c) { $("#strip").innerHTML = `<span class="muted small">no data</span>`; return; }
  const vis = new Set(visibleExpiries().map(e => e.expdt));
  $("#strip").innerHTML =
    `<span class="chip" title="${esc(spotTip(c))}">Spot open <span class="spoto">${c.spot_open ? f2(c.spot_open) : "-"}</span> · close <span class="spotc">${f2(c.spot)}</span>` +
      (c.spot_open ? ` <span class="small ${pn(c.spot - c.spot_open)}">${c.spot > c.spot_open ? "+" : ""}${f2(c.spot - c.spot_open)} (${(100 * (c.spot - c.spot_open) / c.spot_open).toFixed(2)}%)</span>` : "") +
      ` ${spotBadge(c)}</span>` +
    `<span class="muted small" style="margin-left:6px">expiries:</span>` +
    c.expiries.map(e => `<span class="chip exp ${vis.has(e.expdt) ? "on" : ""}" data-exp="${e.expdt}" title="${e.dte} days to expiry · lot ${e.lot}">${dmy(e.expdt)} <span class="small">${e.dte}d</span></span>`).join("") +
    `<button class="ghost tiny" id="expAll">all</button><button class="ghost tiny" id="expNear">near 4</button>` +
    `<button class="tiny" id="copyChat" style="margin-left:auto" title="copy the futures and the chains of the shown expiries (strikes ±N) as Markdown, to paste into a chat">📋 Copy for chat</button>`;
  $$("#strip [data-exp]").forEach(ch => ch.onclick = () => {
    const cur = visibleExpiries().map(e => e.expdt), x = ch.dataset.exp;
    const pick = cur.includes(x) ? cur.filter(e => e !== x) : [...cur, x].sort();
    S.expOn.pick = pick.length ? pick : [x]; renderStrip(); renderChains();
  });
  $("#expAll").onclick = () => { S.expOn = { sym: S.sym, n: 0, pick: null }; store.set("exp." + S.sym, 0); renderStrip(); renderChains(); };
  $("#expNear").onclick = () => { S.expOn = { sym: S.sym, n: 4, pick: null }; store.set("exp." + S.sym, 4); renderStrip(); renderChains(); };
  $("#copyChat").onclick = copyForChat;
}

// ------------------------------------------------------------------ copy for chat: futures + the shown chains as Markdown
function chainMarkdown() {
  const c = S.chain, n = (v, dp = 2) => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toFixed(dp).replace(/\.?0+$/, "") || "0";
  const i0 = v => v === null || v === undefined || isNaN(v) ? "-" : String(Math.round(v));
  const sg = v => v === null || v === undefined || isNaN(v) ? "-" : (v > 0 ? "+" : "") + n(v);
  const dch = x => x && x.opn > 0 && x.cls !== null ? x.cls - x.opn : null;
  const out = [];
  out.push(`# ${S.sym} option chain · ${dmy(c.dt)} (${wd(c.dt)})`);
  out.push(`Spot open: ${c.spot_open ? n(c.spot_open) : "-"} · close: ${n(c.spot)} (${c.spot_src === "tblyahoo" ? "index close, tblyahoo" : c.spot_src === "tblcm" ? "cash bhavcopy" + (c.spot_ss ? " " + c.spot_ss : "") : "F&O underlying price - no cash close found"}) · Source: NSE F&O bhavcopy (EOD) · Chg = Close − Open (intraday) · OI, Chg OI and Volume as reported in the bhavcopy`);
  out.push(`Strikes: ${S.n ? `ATM ±${S.n}` : "all"} per expiry · Summary lines use the full chain.`);
  if (c.futures.length) {
    out.push("", "## Futures", "", "| Expiry | DTE | Lot | Open | High | Low | Close | LTP | Chg | Chg % | Basis | OI | Chg OI | Volume |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|");
    c.futures.forEach(f => {
      const v = dch(f), dte = Math.round((new Date(f.expdt) - new Date(c.dt)) / 864e5);
      out.push(`| ${dmy(f.expdt)} | ${dte} | ${f.lot} | ${n(f.opn)} | ${n(f.hgh)} | ${n(f.low)} | ${n(f.cls)} | ${n(f.lst)} | ${sg(v)} | ${v === null ? "-" : sg(100 * v / f.opn) + "%"} | ${c.spot ? sg(f.cls - c.spot) : "-"} | ${i0(f.oi)} | ${i0(f.chg_oi)} | ${i0(f.vol)} |`);
    });
  }
  visibleExpiries().forEach(e => {
    let ceT = 0, peT = 0, ceMax = null, peMax = null;
    e.rows.forEach(r => {
      if (r.ce && r.ce.oi) { ceT += r.ce.oi; if (!ceMax || r.ce.oi > ceMax.oi) ceMax = { stk: r.stk, oi: r.ce.oi }; }
      if (r.pe && r.pe.oi) { peT += r.pe.oi; if (!peMax || r.pe.oi > peMax.oi) peMax = { stk: r.stk, oi: r.pe.oi }; }
    });
    out.push("", `## Expiry ${dmy(e.expdt)} · ${e.dte} days · lot ${e.lot} · ATM ${n(e.atm)}`);
    out.push(`Summary: PCR (OI) ${ceT ? (peT / ceT).toFixed(2) : "-"} · total CE OI ${i0(ceT)} · total PE OI ${i0(peT)} · max CE OI at ${ceMax ? n(ceMax.stk) + " (" + i0(ceMax.oi) + ")" : "-"} · max PE OI at ${peMax ? n(peMax.stk) + " (" + i0(peMax.oi) + ")" : "-"}`);
    out.push("", "| CE OI | CE Chg OI | CE Vol | CE Open | CE Close | CE LTP | CE Chg | Strike | PE Chg | PE LTP | PE Close | PE Open | PE Vol | PE Chg OI | PE OI |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|");
    windowRows(e).forEach(r => {
      const C = r.ce, P = r.pe, f = (x, k, int) => x ? (int ? i0(x[k]) : n(x[k])) : "-";
      const stk = r.stk === e.atm ? `**${n(r.stk)} ATM**` : n(r.stk);
      out.push(`| ${f(C, "oi", 1)} | ${f(C, "chg_oi", 1)} | ${f(C, "vol", 1)} | ${f(C, "opn")} | ${f(C, "cls")} | ${f(C, "lst")} | ${sg(dch(C))} | ${stk} | ${sg(dch(P))} | ${f(P, "lst")} | ${f(P, "cls")} | ${f(P, "opn")} | ${f(P, "vol", 1)} | ${f(P, "chg_oi", 1)} | ${f(P, "oi", 1)} |`);
    });
  });
  return out.join("\n") + "\n";
}
async function copyForChat() {
  const b = $("#copyChat");
  if (!S.chain) return;
  const text = chainMarkdown();
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; }
  catch {
    const t = document.createElement("textarea"); t.value = text; t.style.position = "fixed"; t.style.opacity = "0";
    document.body.appendChild(t); t.select();
    try { ok = document.execCommand("copy"); } catch { ok = false; }
    t.remove();
  }
  const was = "📋 Copy for chat";
  b.textContent = ok ? `✓ Copied (${visibleExpiries().length} expiries, ${text.length.toLocaleString()} chars)` : "Copy failed";
  setTimeout(() => { if ($("#copyChat")) $("#copyChat").textContent = was; }, 2500);
}

// ------------------------------------------------------------------ chains
function windowRows(e) {
  if (!S.n) return e.rows;
  const i = Math.max(0, e.rows.findIndex(r => r.stk === e.atm));
  return e.rows.slice(Math.max(0, i - S.n), i + S.n + 1);
}
const priceName = () => S.basis === "lst" ? "LTP" : "Close";
function bsCell(x, cls, leg, field) {
  // one price cell with hover B / S buttons; field: "opn" (fills at the open) or "px" (the close / LTP)
  if (!x || x[field] === null || x[field] === undefined || (field === "opn" && !(x.opn > 0))) return `<td class="${cls}">-</td>`;
  const fill = field === "opn" ? "opn" : "cls";
  const inT = field === "px" && S.ticket.some(L => legKey(L) === legKey(leg));
  const d = `${leg.expdt}|${leg.opt}|${leg.stk}|${fill}`;
  const tip = `${leg.opt === "XX" ? "FUT" : leg.opt + " " + leg.stk} ${dmy(leg.expdt)} - B / S adds it to the ticket at the ${S.fill === "opn" ? "open" : "close"}\n` +
    `O ${f2(x.opn)} H ${f2(x.hgh)} L ${f2(x.low)} C ${f2(x.cls)} · LTP ${f2(x.lst)}\nOI ${f0(x.oi)} (${x.chg_oi > 0 ? "+" : ""}${f0(x.chg_oi)}) · vol ${f0(x.vol)}`;
  return `<td class="${cls} px ${field === "px" ? "cl" : "op"} ${inT ? "in-ticket" : ""}" title="${esc(tip)}"><span class="bs"><button class="b" data-leg="buy|${d}">B</button>` +
    `<button class="s" data-leg="sell|${d}">S</button></span>${f2(x[field])}</td>`;
}
const chg = x => x && x.opn > 0 && x.px !== null ? x.px - x.opn : null;
function chgCell(x, cls) {
  const v = chg(x);
  if (v === null) return `<td class="${cls}">-</td>`;
  const pct = x.opn ? ` title="${(100 * v / x.opn).toFixed(1)}% of the open"` : "";
  return `<td class="${cls} ${pn(v)}"${pct}>${v > 0 ? "+" : ""}${f2(v)}</td>`;
}
function futCard(c) {
  if (!c.futures.length) return "";
  return `<section class="card"><div class="card-h"><h2>Futures</h2><span class="muted small">every expiry · hover Open or ${priceName()} for <b class="pos">B</b> / <b class="neg">S</b></span></div>
    <div class="scroll"><table class="oc"><thead><tr><th style="text-align:left">Expiry</th><th>Days</th><th>Lot</th><th>Open</th><th>${priceName()}</th><th>Chng</th><th>Chng %</th>
    <th title="future minus spot">Basis</th><th>OI</th><th>Chg OI</th><th>Volume</th></tr></thead><tbody>` +
    c.futures.map(f => {
      const leg = { expdt: f.expdt, opt: "XX", stk: 0 }, v = chg(f), dte = Math.round((new Date(f.expdt) - new Date(c.dt)) / 864e5);
      return `<tr><td style="text-align:left"><b>${dmy(f.expdt)}</b></td><td>${dte}</td><td>${f0(f.lot)}</td>${bsCell(f, "", leg, "opn")}${bsCell(f, "", leg, "px")}
        ${chgCell(f, "")}<td class="${pn(v)}">${v === null ? "-" : (100 * v / f.opn).toFixed(2) + "%"}</td>
        <td class="${pn(f.px - c.spot)}">${c.spot ? f2(f.px - c.spot) : "-"}</td><td>${kOi(f.oi)}</td><td class="${pn(f.chg_oi)}">${kOi(f.chg_oi)}</td><td>${kOi(f.vol)}</td></tr>`;
    }).join("") + `</tbody></table></div></section>`;
}
// underlying Open / Close as bar rows between strikes: marks before the first strike above each price
function spotMarks() {
  const c = S.chain, m = [];
  if (c && c.spot_open) m.push({ cls: "o", v: c.spot_open, lbl: "▲ Open" });
  if (c && c.spot) m.push({ cls: "c", v: c.spot, lbl: "● Close" });
  return m.sort((a, b) => a.v - b.v);
}
function withMarks(stks, rowHtml, span) {
  const M = spotMarks(), out = [];
  const mk = (x, note = "") => `<tr class="mk ${x.cls}"><td colspan="${span}"><div><span>${x.lbl} ${f2(x.v)}${note}</span></div></td></tr>`;
  let j = 0;
  if (stks.length && M.length) while (j < M.length && M[j].v < stks[0]) { out.push(mk(M[j], stks.length > 1 && M[j].v < stks[0] - (stks[1] - stks[0]) ? " · below the strikes shown" : "")); j++; }
  stks.forEach((k, i) => {
    out.push(rowHtml(k, i));
    while (j < M.length && M[j].v >= k && (i === stks.length - 1 || M[j].v < stks[i + 1])) {
      const above = i === stks.length - 1 && stks.length > 1 && M[j].v > k + (k - stks[i - 1]);
      out.push(mk(M[j], above ? " · above the strikes shown" : "")); j++;
    }
  });
  return out.join("");
}
function renderChains() {
  const c = S.chain; if (!c) return;
  const exps = visibleExpiries();
  if (!exps.length) { $("#chains").innerHTML = `<div class="empty">Pick at least one expiry above.</div>`; return; }
  const spot = c.spot;
  if (S.view === "grid") {
    // one table: strikes down, expiries across (CE | PE close each) - the view for calendars
    const stks = [...new Set(exps.flatMap(e => windowRows(e).map(r => r.stk)))].sort((a, b) => a - b);
    const atm = exps[0].atm;
    const byE = Object.fromEntries(exps.map(e => [e.expdt, Object.fromEntries(e.rows.map(r => [r.stk, r]))]));
    $("#chains").innerHTML = futCard(c) + `<section class="card"><div class="card-h"><h2>${esc(c.sym)} · ${dmy(c.dt)}</h2><span class="muted small">Open, ${priceName()}
      and Chng (${priceName()} − Open) of CE and PE for each expiry · hover Open or ${priceName()} for <b class="pos">B</b> / <b class="neg">S</b></span></div><div class="scroll"><table class="oc"><thead>
      <tr><th></th>${exps.map(e => `<th colspan="6" style="text-align:center;border-left:2px solid var(--line)">${dmy(e.expdt)} <span class="small">${e.dte}d · lot ${e.lot}</span></th>`).join("")}</tr>
      <tr><th></th>${exps.map(() => `<th colspan="3" class="gc" style="border-left:2px solid var(--line)">CE</th><th colspan="3" class="gp">PE</th>`).join("")}</tr>
      <tr><th style="text-align:center">Strike</th>${exps.map(() => `<th style="border-left:2px solid var(--line)">Open</th><th>${priceName()}</th><th>Chng</th><th>Open</th><th>${priceName()}</th><th>Chng</th>`).join("")}</tr></thead><tbody>` +
      withMarks(stks, k => `<tr class="${k === atm ? "atm" : ""}"><td class="k">${f0(k)}</td>` + exps.map(e => {
        const r = byE[e.expdt][k];
        if (!r) return `<td class="c" style="border-left:2px solid var(--line)">-</td><td class="c">-</td><td class="c">-</td><td class="p">-</td><td class="p">-</td><td class="p">-</td>`;
        const ci = "c" + (spot && k < spot ? " itm" : ""), pi = "p" + (spot && k > spot ? " itm" : "");
        const ce = { expdt: e.expdt, opt: "CE", stk: k }, pe = { expdt: e.expdt, opt: "PE", stk: k };
        return bsCell(r.ce, ci + " gl", ce, "opn") + bsCell(r.ce, ci, ce, "px") + chgCell(r.ce, ci) + bsCell(r.pe, pi, pe, "opn") + bsCell(r.pe, pi, pe, "px") + chgCell(r.pe, pi);
      }).join("") + `</tr>`, 1 + 6 * exps.length) + `</tbody></table></div></section>`;
  } else {
    $("#chains").innerHTML = futCard(c) + exps.map(e => {
      const rows = windowRows(e);
      const maxOi = Math.max(1, ...rows.flatMap(r => [r.ce?.oi || 0, r.pe?.oi || 0]));
      const bar = v => `<span class="oih" style="width:${Math.round(100 * (v || 0) / maxOi)}%"></span>`;
      const pcr = e.ce_oi ? (e.pe_oi / e.ce_oi).toFixed(2) : "-";
      return `<section class="card"><div class="card-h"><div class="exph"><span class="big">${dmy(e.expdt)}</span>
        <span class="muted small">${e.dte} days · lot ${e.lot} · ATM ${f0(e.atm)} · PCR ${pcr}</span></div></div>
        <div class="scroll"><table class="oc"><thead><tr><th colspan="6" class="gc">Calls</th><th></th><th colspan="6" class="gp">Puts</th></tr>
        <tr><th>OI</th><th>Chg OI</th><th>Volume</th><th>Open</th><th>${priceName()}</th><th title="${priceName()} minus Open (intraday)">Chng</th><th style="text-align:center">Strike</th>
        <th title="${priceName()} minus Open (intraday)">Chng</th><th>${priceName()}</th><th>Open</th><th>Volume</th><th>Chg OI</th><th>OI</th></tr></thead><tbody>` +
        withMarks(rows.map(r => r.stk), (k, i) => { const r = rows[i];
          const ci = spot && r.stk < spot ? " itm" : "", pi = spot && r.stk > spot ? " itm" : "";
          return `<tr class="${r.stk === e.atm ? "atm" : ""}">
            <td class="c${ci}">${kOi(r.ce?.oi)}${bar(r.ce?.oi)}</td><td class="c${ci} ${pn(r.ce?.chg_oi)}">${kOi(r.ce?.chg_oi)}</td><td class="c${ci}">${kOi(r.ce?.vol)}</td>
            ${bsCell(r.ce, "c" + ci, { expdt: e.expdt, opt: "CE", stk: r.stk }, "opn")}${bsCell(r.ce, "c" + ci, { expdt: e.expdt, opt: "CE", stk: r.stk }, "px")}${chgCell(r.ce, "c" + ci)}
            <td class="k">${f0(r.stk)}</td>
            ${chgCell(r.pe, "p" + pi)}${bsCell(r.pe, "p" + pi, { expdt: e.expdt, opt: "PE", stk: r.stk }, "px")}${bsCell(r.pe, "p" + pi, { expdt: e.expdt, opt: "PE", stk: r.stk }, "opn")}
            <td class="p${pi}">${kOi(r.pe?.vol)}</td><td class="p${pi} ${pn(r.pe?.chg_oi)}">${kOi(r.pe?.chg_oi)}</td><td class="p${pi}">${kOi(r.pe?.oi)}${bar(r.pe?.oi)}</td></tr>`;
        }, 13) + `</tbody></table></div></section>`;
    }).join("");
  }
  $$("#chains [data-leg]").forEach(b => b.onclick = ev => {
    ev.stopPropagation();
    const [side, expdt, opt, stk, fill] = b.dataset.leg.split("|");
    addLeg({ side, expdt, opt, stk: +stk, fill });
  });
}

// ------------------------------------------------------------------ ticket
function chainRow(L) {
  const c = S.chain; if (!c) return null;
  if (L.opt === "XX") return c.futures.find(x => x.expdt === L.expdt) || null;
  const e = c.expiries.find(x => x.expdt === L.expdt); if (!e) return null;
  const r = e.rows.find(x => x.stk === Number(L.stk));
  return (r && (L.opt === "CE" ? r.ce : r.pe)) || null;
}
// fill "opn" -> the day's open (falls back to the close when the contract did not trade at the open)
function chainPx(L, fill = L.fill || S.fill) {
  const x = chainRow(L); if (!x) return null;
  if (fill === "opn") return x.opn > 0 ? x.opn : x.px;
  return x.px;
}
function lotOf(L) {
  const c = S.chain; if (!c) return 1;
  const e = L.opt === "XX" ? c.futures.find(x => x.expdt === L.expdt) : c.expiries.find(x => x.expdt === L.expdt);
  return e ? e.lot || 1 : 1;
}
function addLeg(L) {
  if (S.ticket.length && S.ticket[0].sym !== S.sym) { S.ticket = []; toast("ticket cleared - it held another symbol"); }
  const fill = S.fill;                                   // every new leg starts at the ticket's fill (Open unless you switched)
  const px = chainPx(L, fill);
  if (px === null) { toast("no price for that contract today", true); return; }
  const x = chainRow(L);
  if (fill === "opn" && !(x && x.opn > 0)) toast("no open price for that contract today - using the close");
  const same = S.ticket.find(y => legKey(y) === legKey(L) && y.side === L.side && y.fill === fill);
  if (same) same.lots += L.lots || 1;
  else S.ticket.push({ sym: S.sym, side: L.side, expdt: L.expdt, stk: L.opt === "XX" ? 0 : Number(L.stk), opt: L.opt, lots: L.lots || 1, px, fill });
  saveTicket(); renderTicket(); renderChains();
}
function saveTicket() { store.set("ticket", S.ticket); }
function renderTicket() {
  // prices follow the day being viewed unless you typed one
  S.ticket.forEach(L => {
    if (!L.fill) L.fill = L.auto === false ? "custom" : "opn";                  // tickets saved by the earlier version
    if (L.fill !== "custom" && L.sym === S.sym) { const p = chainPx(L); if (p !== null) L.px = p; }
  });
  const T = S.ticket;
  $("#tkPlace").disabled = !T.length;
  if (!T.length) { $("#tkLegs").innerHTML = `<div class="muted small">Hover a price in the chain and press <b class="pos">B</b> or <b class="neg">S</b>. Legs fill at the <b>Open</b>; switch a leg (or all, above) to Close if you want.</div>`; $("#tkTotals").innerHTML = ""; return; }
  $("#tkLegs").innerHTML = `<div class="legrow small muted"><span>side</span><span>contract</span><span>lots</span><span>fill at</span><span>price</span><span></span></div>` +
    T.map((L, i) => `<div class="legrow"><button class="sidebtn ${L.side}" data-flip="${i}">${L.side.toUpperCase()}</button>
      <span><b>${esc(L.sym)}</b> ${esc(legLabel(L))} <span class="muted small">×${lotOf(L)}</span></span>
      <input type="number" min="1" value="${L.lots}" data-lots="${i}">
      <select data-fill="${i}">${Object.entries(FILL).map(([k, v]) => `<option value="${k}" ${L.fill === k ? "selected" : ""}>${v}</option>`).join("")}</select>
      <input type="number" step="0.05" value="${L.px}" data-px="${i}" title="fill price - the day's ${FILL[L.fill] || ""} price; type to use your own">
      <button class="ghost tiny" data-rm="${i}" title="remove">✕</button></div>`).join("");
  const net = T.reduce((a, L) => a + (L.side === "buy" ? -1 : 1) * L.px * L.lots * lotOf(L), 0);
  // what the ticket would make by the day's close: the intraday result of a trade placed at the open
  const toClose = T.reduce((a, L) => { const c = chainPx(L, "cls"); return c === null ? a : a + (L.side === "buy" ? 1 : -1) * (c - L.px) * L.lots * lotOf(L); }, 0);
  const allClose = T.every(L => L.fill === "cls");
  $("#tkTotals").innerHTML = `<span>${T.length} leg(s) · ${net < 0 ? "debit (you pay)" : "credit (you receive)"} <b class="${pn(net)}">${rs(net)}</b></span>` +
    (allClose ? "" : `<span>· by the ${priceName().toLowerCase()} of ${dmy(S.dt)}: <b class="${pn(toClose)}">${rs(toClose)}</b></span>`);
  $$("[data-flip]").forEach(b => b.onclick = () => { const L = T[+b.dataset.flip]; L.side = L.side === "buy" ? "sell" : "buy"; saveTicket(); renderTicket(); });
  $$("[data-rm]").forEach(b => b.onclick = () => { T.splice(+b.dataset.rm, 1); saveTicket(); renderTicket(); renderChains(); });
  $$("[data-lots]").forEach(inp => inp.onchange = () => { T[+inp.dataset.lots].lots = Math.max(1, parseInt(inp.value) || 1); saveTicket(); renderTicket(); });
  $$("[data-px]").forEach(inp => inp.onchange = () => { const L = T[+inp.dataset.px]; L.px = parseFloat(inp.value) || L.px; L.fill = "custom"; saveTicket(); renderTicket(); });
  $$("[data-fill]").forEach(sel => sel.onchange = () => { T[+sel.dataset.fill].fill = sel.value; saveTicket(); renderTicket(); renderChains(); });
}
$("#tkClear").onclick = () => { S.ticket = []; saveTicket(); renderTicket(); renderChains(); };
$$("#tkFill button").forEach(b => b.onclick = () => {
  S.fill = b.dataset.f; syncSegs();
  S.ticket.forEach(L => { L.fill = S.fill; });                                  // every leg, typed prices included
  saveTicket(); renderTicket(); renderChains();
});
$("#tkPlace").onclick = async () => {
  const into = +$("#tkInto").value;
  try {
    const r = await api("place", {}, { sym: S.sym, dt: S.dt, name: $("#tkName").value.trim(), trade_id: into || undefined,
      legs: S.ticket.map(L => ({ side: L.side, expdt: L.expdt, stk: L.stk, opt: L.opt, lots: L.lots, px: L.px, fill: L.fill })) });
    toast(into ? `added ${r.legs} leg(s) to trade #${into}` : `trade #${r.trade_id} placed on ${dmy(S.dt)} - its P&L below is to the day's ${priceName().toLowerCase()}; step forward with → for the next days`);
    S.ticket = []; saveTicket(); $("#tkName").value = ""; renderTicket(); renderChains(); loadTrades();
  } catch (e) { toast(e.message, true); }
};


// ------------------------------------------------------------------ trades
async function loadTrades() {
  try { S.trades = await api("trades", { dt: S.dt, sym: S.scope === "sym" ? S.sym : "" }); } catch (e) { $("#trList").innerHTML = `<div class="neg small">${esc(e.message)}</div>`; return; }
  renderTrades();
}
function renderTrades() {
  const all = S.trades, now = all.filter(t => t.state !== "later"), later = all.length - now.length;
  $("#trAsOf").textContent = `valued ${dmy(S.dt)}`;
  const tot = now.reduce((a, t) => a + t.pnl, 0), open = now.filter(t => t.state === "open");
  $("#trSum").innerHTML = now.length ? `<span>total P&amp;L <b class="${pn(tot)}">${rs(tot)}</b></span><span>open ${open.length} · <span class="${pn(open.reduce((a, t) => a + t.pnl, 0))}">${rs(open.reduce((a, t) => a + t.pnl, 0))}</span></span>
    <span>closed ${now.length - open.length}</span>` : `<span class="muted">No trades on or before ${dmy(S.dt)}.</span>`;
  const into = $("#tkInto"), keepInto = into.value;
  into.innerHTML = `<option value="0">new trade</option>` + all.filter(t => t.state === "open" && t.sym === S.sym).map(t => `<option value="${t.id}">add to #${t.id} ${esc(t.name)}</option>`).join("");
  if ([...into.options].some(o => o.value === keepInto)) into.value = keepInto;
  $("#trList").innerHTML = now.map(t => `<div class="trade" data-t="${t.id}">
      <div class="trade-h"><span class="nm">#${t.id} ${esc(t.name)}</span><span class="st ${t.state}">${t.state}</span>
        <span class="muted small">${esc(t.sym)} · in ${dmy(t.entry_dt)} · ${t.days}d</span><span class="grow"></span>
        <span class="pl ${pn(t.pnl)}" title="realised ${rs(t.realised)} · open ${rs(t.unrealised)}">${rs(t.pnl)}</span></div>
      <div class="legs-wrap"><table class="legs"><tr><th class="l">leg</th><th>lots</th><th>entry</th><th>now</th><th>P&amp;L</th><th></th></tr>` +
      t.legs.filter(L => L.status !== "later").map(L => `<tr>
        <td class="l"><b class="${L.side === "buy" ? "pos" : "neg"}">${L.side === "buy" ? "B" : "S"}</b> ${esc(legLabel(L))}
          ${L.status === "closed" ? `<span class="st closed" title="closed on ${dmy(L.exit_dt)} at ${f2(L.exit_px)}">closed ${L.exit_dt.slice(8, 10)}-${MON[+L.exit_dt.slice(5, 7) - 1]}</span>` : L.status === "expired" ? `<span class="st expired">expired</span>` : ""}
          ${L.flag === "stale" ? `<span class="flag" title="no trade on this day - last price from ${dmy(L.px_dt)}">stale</span>` : ""}</td>
        <td>${L.lots}×${L.lot}</td><td title="entered ${dmy(L.entry_dt)}${L.entry_fill ? " at the " + (FILL[L.entry_fill] || L.entry_fill).toLowerCase() : ""}">${f2(L.entry_px)}${L.entry_fill && L.entry_fill !== "custom" ? `<span class="muted small"> ${L.entry_fill === "opn" ? "O" : "C"}</span>` : ""}</td><td>${f2(L.px)}</td><td class="${pn(L.pnl)}">${rs(L.pnl)}</td>
        <td>${L.status === "closed" ? `<button class="ghost tiny" data-reopen="${L.id}" title="undo the close">undo</button>` :
          `<button class="ghost tiny" data-closeleg="${L.id}" title="close this leg at ${dmy(S.dt)} prices">close</button>`}
          <button class="ghost tiny" data-delleg="${L.id}" title="delete this leg">✕</button></td></tr>`).join("") + `</table></div>
      <div class="trade-f">${t.state === "open" || t.state === "expired" ? `<button class="tiny" data-closetrade="${t.id}">close all at ${dmy(S.dt)}</button>` : ""}
        <button class="ghost tiny" data-path="${t.id}">P&amp;L by day</button><button class="ghost tiny" data-rename="${t.id}">rename</button>
        <span style="flex:1"></span><button class="tiny danger" data-deltrade="${t.id}">delete</button></div>
      <div class="path" id="path-${t.id}" hidden></div></div>`).join("") +
    (later ? `<div class="muted small" style="margin-top:8px">${later} trade(s) start after ${dmy(S.dt)} - step forward to see them.</div>` : "");
  const act = async (a, body, msg) => { try { await api(a, {}, body); if (msg) toast(msg); await loadTrades(); } catch (e) { toast(e.message, true); } };
  $$("[data-closeleg]").forEach(b => b.onclick = () => act("close_leg", { leg_id: +b.dataset.closeleg, dt: S.dt }, `leg closed at ${dmy(S.dt)} prices`));
  $$("[data-reopen]").forEach(b => b.onclick = () => act("reopen_leg", { leg_id: +b.dataset.reopen }, "leg open again"));
  $$("[data-closetrade]").forEach(b => b.onclick = () => act("close_trade", { trade_id: +b.dataset.closetrade, dt: S.dt }, `trade closed at ${dmy(S.dt)} prices`));
  $$("[data-delleg]").forEach(b => b.onclick = () => confirm("Delete this leg?") && act("delete_leg", { leg_id: +b.dataset.delleg }, "leg deleted"));
  $$("[data-deltrade]").forEach(b => b.onclick = () => confirm("Delete this trade and all its legs?") && act("delete_trade", { trade_id: +b.dataset.deltrade }, "trade deleted"));
  $$("[data-rename]").forEach(b => b.onclick = () => { const t = all.find(x => x.id === +b.dataset.rename); const n = prompt("Trade name", t.name); if (n) act("rename", { trade_id: t.id, name: n, note: t.note || "" }); });
  $$("[data-path]").forEach(b => b.onclick = () => togglePath(+b.dataset.path));
  Object.keys(S.paths).forEach(id => { if (S.paths[id] && $(`#path-${id}`)) showPath(+id); });
}
async function togglePath(id) {
  if (S.paths[id]) { S.paths[id] = false; $(`#path-${id}`).hidden = true; return; }
  S.paths[id] = true; showPath(id);
}
async function showPath(id) {
  const box = $(`#path-${id}`); box.hidden = false; box.innerHTML = `<span class="muted small">loading…</span>`;
  let d; try { d = await api("path", { trade: id, to: S.dt }); } catch (e) { box.innerHTML = `<span class="neg small">${esc(e.message)}</span>`; return; }
  const rows = d.rows; if (!rows.length) { box.innerHTML = `<span class="muted small">no days yet</span>`; return; }
  const v = rows.map(r => r.pnl), lo = Math.min(0, ...v), hi = Math.max(0, ...v), W = 400, H = 70, pad = 4;
  const x = i => pad + (W - 2 * pad) * (rows.length === 1 ? 0.5 : i / (rows.length - 1)), y = p => H - pad - (H - 2 * pad) * (p - lo) / ((hi - lo) || 1);
  const pts = v.map((p, i) => `${x(i).toFixed(1)},${y(p).toFixed(1)}`).join(" ");
  const last = v[v.length - 1];
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="P&L by day">
      <line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="currentColor" stroke-opacity=".25" stroke-dasharray="3 3"/>
      <polyline points="${pts}" fill="none" stroke="${last >= 0 ? "var(--buy)" : "var(--sell)"}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>
    <div class="days"><table>${rows.slice().reverse().map(r => `<tr><td>${dmy(r.dt)} ${wd(r.dt)}</td><td class="${pn(r.pnl)}">${rs(r.pnl)}</td></tr>`).join("")}</table></div>`;
}

// ------------------------------------------------------------------ controls
$("#dt").onchange = () => goDate($("#dt").value);
$("#jumpDt").onchange = () => $("#jumpDt").value && goDate($("#jumpDt").value);
$("#prevDt").onclick = () => { const i = S.dates.indexOf(S.dt); if (i > 0) goDate(S.dates[i - 1]); };
$("#nextDt").onclick = () => { const i = S.dates.indexOf(S.dt); if (i < S.dates.length - 1) goDate(S.dates[i + 1]); };
$("#latestDt").onclick = () => goDate(S.dates[S.dates.length - 1]);
$("#symIn").onchange = () => { const v = $("#symIn").value.trim().toUpperCase(); if (v && v !== S.sym) { S.sym = v; S.expOn = null; loadAll(); } };
$("#symIn").onkeydown = e => { if (e.key === "Enter") $("#symIn").blur(); };
$("#symIn").onfocus = () => $("#symIn").select();
$("#nStk").onchange = () => { S.n = +$("#nStk").value; store.set("n", S.n); renderChains(); };
$$("#viewSeg button").forEach(b => b.onclick = () => { S.view = b.dataset.v; store.set("view", S.view); syncSegs(); saveUrl(); renderChains(); });
$$("#basisSeg button").forEach(b => b.onclick = () => { S.basis = b.dataset.b; store.set("basis", S.basis); syncSegs(); loadAll(); });
$$("#trScope button").forEach(b => b.onclick = () => { S.scope = b.dataset.s; store.set("scope", S.scope); syncSegs(); loadTrades(); });
document.addEventListener("keydown", e => {
  if (/INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName || "")) return;
  if (e.key === "ArrowRight") { e.preventDefault(); $("#nextDt").click(); }
  if (e.key === "ArrowLeft") { e.preventDefault(); $("#prevDt").click(); }
});
boot();
</script>
</body>
</html>
