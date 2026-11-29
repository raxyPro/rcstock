/* Breeze Terminal - front end (plain JS, talks to app.py's /api/* endpoints) */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const S = { status: null, stock: null, expiry: null, chain: null, positions: [], strategies: [],
            builders: {}, bcode: "" };          // one strategy draft per stock: builders[ICICI code]
const newDraft = code => ({ id: null, name: "", underlying: code || "", legs: [] });
function B() {                               // the draft of the stock currently in the builder
  if (!S.bcode) return newDraft("");
  return S.builders[S.bcode] || (S.builders[S.bcode] = newDraft(S.bcode));
}
const draftKey = () => "builders." + (S.status?.account || "");   // builder drafts are kept per account
function saveDrafts() {
  if (!S.status?.account) return;
  for (const k of Object.keys(S.builders)) if (!S.builders[k].legs.length && !S.builders[k].id) delete S.builders[k];
  store(draftKey(), S.builders);
}
function loadDrafts() {
  S.builders = store(draftKey()) || {};
  const first = Object.values(S.builders).find(x => x.legs.length);
  S.bcode = first ? first.underlying : "";
  renderBuilder();
}
/** The account changed (connected with another profile): everything on screen belongs to that account now. */
function accountChanged(prev) {
  loadDrafts();
  S.trades = null; S.strategies = null;
  for (const id of ["#tr-table", "#tr-summary", "#an-table", "#an-summary", "#pos-table", "#or-table"]) { const el = $(id); if (el) el.innerHTML = ""; }
  if ($("#sg-list")) $("#sg-list").innerHTML = "";
  if (typeof EV !== "undefined") EV.data = null;
  const tab = store("tab") || "positions";
  showTab(tab);
  if (prev) toast(`Now showing ${S.status.account}'s data - trades, tcodes, strategies, event bot and the DRY RUN switch are per account`, false, 6000);
}

// ------------------------------------------------------------------ helpers
async function api(method, url, body) {
  const opt = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined) opt.body = JSON.stringify(body);
  let r, j;
  try { r = await fetch(url, opt); j = await r.json(); }
  catch (e) { throw new Error(`cannot reach the app (${e.message}) - is app.py still running?`); }
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
function toast(msg, err = false, ms = 4500) {
  const t = document.createElement("div");
  t.className = "toast" + (err ? " err" : "");
  t.textContent = msg;
  $("#toasts").appendChild(t);
  setTimeout(() => t.remove(), err ? ms * 2 : ms);
}
async function busy(btn, fn) {
  if (btn) btn.classList.add("spin");
  try { return await fn(); }
  catch (e) { toast(e.message, true); }
  finally { if (btn) btn.classList.remove("spin"); }
}
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function fmt(n, d = 2) {
  if (n === null || n === undefined || n === "" || isNaN(n)) return "-";
  return Number(n).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
}
const fmt0 = n => fmt(n, 0);
const pn = n => (n > 0 ? "pos" : n < 0 ? "neg" : "");
const MON = ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"];
function parseDate(s) {
  if (!s) return null;
  s = String(s);
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return new Date(s.slice(0, 10) + "T00:00:00");
  const m = s.match(/^(\d{1,2})-([A-Za-z]{3})-(\d{4})/);
  if (m) return new Date(+m[3], MON.indexOf(m[2].toUpperCase()), +m[1]);
  return null;
}
function ddmon(s) { const d = parseDate(s); return d ? `${String(d.getDate()).padStart(2, "0")}${MON[d.getMonth()]}` : (s || ""); }
function isoDay(d) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }
function legLabel(l) {
  if (l.segment === "cash") return `${l.code} CASH`;
  if (l.segment === "future") return `${l.code} ${ddmon(l.expiry)} FUT`;
  return `${l.code} ${ddmon(l.expiry)} ${Math.round(l.strike)} ${l.right === "call" ? "CE" : "PE"}`;
}
function instr(r) {      // trades / orders rows from ICICI
  const right = String(r.right || "").toLowerCase();
  if (!r.expiry_date) return r.stock_code;
  if (right === "others" || !r.strike_price) return `${r.stock_code} ${ddmon(r.expiry_date)} FUT`;
  return `${r.stock_code} ${ddmon(r.expiry_date)} ${Math.round(r.strike_price)} ${right.startsWith("c") ? "CE" : "PE"}`;
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch {                                            // older browsers / no permission
    const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta);
    ta.select(); try { document.execCommand("copy"); } catch { /* ignore */ } ta.remove();
  }
  toast(`Copied ${text}`, false, 1200);
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-copy]");
  if (b) { e.preventDefault(); e.stopPropagation(); copyText(b.dataset.copy); }
});
function store(k, v) { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } }
function stClass(st) {
  st = String(st || "").toLowerCase();
  if (["executed", "complete", "completed", "filled"].includes(st)) return "done";
  if (["rejected", "cancelled", "canceled", "failed", "expired"].includes(st)) return "dead";
  if (st === "dry-run") return "dry";
  return st ? "open" : "";
}
const isOpen = st => stClass(st) === "open";

function modal(title, html, yes = "OK") {
  return new Promise(res => {
    $("#modal-title").textContent = title;
    $("#modal-body").innerHTML = html;
    $("#modal-yes").textContent = yes;
    $("#modal").hidden = false;
    const close = v => { $("#modal").hidden = true; $("#modal-yes").onclick = $("#modal-no").onclick = null; res(v); };
    $("#modal-yes").onclick = () => close(true);
    $("#modal-no").onclick = () => close(false);
  });
}
function modeBanner() {
  if (S.status?.demo) return `<div class="warn">DEMO market - nothing goes to ICICI.</div>`;
  return S.status?.dry_run ? `<div class="warn">DRY RUN is on - the orders are only logged, nothing is sent to ICICI.</div>`
                           : `<div class="live">LIVE - these are real orders on your ICICI account.</div>`;
}

// ------------------------------------------------------------------ connection
async function loadConfig(fromButton = false) {
  const c = await api("GET", "/api/config");
  S.profiles = c.profiles || [];
  if (c.error) { $("#profile-state").innerHTML = `<span class="neg">${esc(c.error)}</span>`; return; }
  const keep = $("#profile").value || c.selected;
  $("#profile").innerHTML = S.profiles.map(p => `<option value="${esc(p.profile)}">${esc(p.profile)}${p.name ? " · " + esc(p.name) : ""} · ${
    !p.ok ? "error" : p.logged_in ? "logged in " + esc((p.login_time || "").slice(0, 5)) : "not logged in today"}</option>`).join("");
  $("#profile").value = S.profiles.some(p => p.profile === keep) ? keep : c.selected;
  showProfile();
  if (fromButton) toast("Profiles and today's logins read again");
}
function showProfile() {
  const p = (S.profiles || []).find(x => x.profile === $("#profile").value);
  $("#login-box").hidden = true;
  if (!p) { $("#profile-state").textContent = ""; return; }
  const bits = [];
  if (!p.ok) bits.push(`<span class="neg">${esc(p.error)}</span>`);
  else {
    bits.push(p.logged_in ? `<span class="pos">logged in today ${esc((p.login_time || "").slice(0, 5))}</span> ${esc(p.client_code || "")} token ${esc(p.token || "")}`
                          : `<span class="neg">not logged in today</span>${p.last_login ? ` (last ${esc(p.last_login)})` : ""}`);
    if (!p.keys_ok) bits.push(`<span class="neg">key / secret missing in libs\\.env</span>`);
    if (!p.allow_trading) bits.push(`<span class="neg">trading off (dry run only)</span>`);
  }
  $("#profile-state").innerHTML = bits.join(" · ");
}
function askLogin(profile, url) {
  const p = (S.profiles || []).find(x => x.profile === profile) || {};
  $("#lb-profile").textContent = profile;
  $("#lb-cmd").textContent = `libs\\login.bat ${profile}`;
  const link = url || p.login_url || "";
  $("#lb-link").href = link || "#"; $("#lb-link").hidden = !link;
  $("#login-box").hidden = false; $("#conn-form").hidden = false;
  $("#lb-token").focus();
}
async function refreshStatus() {
  try { S.status = await api("GET", "/api/status"); } catch (e) { return; }
  renderStatus();
}
function renderStatus() {
  const s = S.status;
  const ap = $("#acct-pill");
  if (ap) { ap.textContent = `Account: ${s.account || "-"}`; ap.title = `Trades, tcodes, strategies, the event bot and the DRY RUN switch of ${s.account}\n${s.data_dir || ""}`; }
  if (s.account && s.account !== S.acct) { const prev = S.acct; S.acct = s.account; accountChanged(prev); }
  const pill = $("#conn-pill");
  const name = s.customer?.idirect_user_name || s.customer?.idirect_userid || "";
  pill.className = "pill " + (s.connected ? "on" : "off");
  pill.textContent = s.connected ? `Connected · ${s.profile || ""}${name ? " · " + name : ""}${s.allow_trading === false ? " · trading off" : ""}` : "Not connected";
  $("#dry-run").checked = s.dry_run;
  const lbl = $("#dry-label");
  lbl.textContent = s.demo ? (s.dry_run ? "DRY RUN" : "DEMO ORDERS") : (s.dry_run ? "DRY RUN" : "LIVE ORDERS");
  lbl.className = s.dry_run ? "dry" : "live";
  const lim = s.limiter || {};
  $("#api-count").textContent = lim.per_minute ? `API ${lim.last_minute}/${lim.per_minute} min · ${lim.today}/${lim.per_day} day`
                                               : (s.connected ? `${s.api_calls} calls` : "");
  $("#conn-toggle").textContent = s.connected ? "Details" : "Connect";
  if (s.connected) {
    $("#conn-form").hidden = true;
    renderCustomer();
  } else {
    $("#conn-info").hidden = true;
  }
}
function kvRows(obj) {
  const rows = [];
  for (const [k, v] of Object.entries(obj || {})) {
    const val = (v && typeof v === "object") ? Object.entries(v).map(([a, b]) => `${a}: ${b}`).join(" · ") : v;
    const n = Number(val);
    const shown = (val !== "" && !isNaN(n) && /balance|allocated|block|amount|margin|limit/i.test(k)) ? "₹ " + fmt(n) : val;
    rows.push(`<tr><td>${esc(k.replace(/_/g, " "))}</td><td>${esc(shown)}</td></tr>`);
  }
  return rows.join("") || `<tr><td colspan="2" class="muted">nothing returned</td></tr>`;
}
function renderCustomer() {
  const c = S.status.customer || {}, f = S.status.funds || {};
  const tiles = [["Name", c.idirect_user_name], ["User ID", c.idirect_userid], ["Last login", c.idirect_lastlogin_time],
                 ["Bank balance", f.total_bank_balance !== undefined ? "₹ " + fmt0(f.total_bank_balance) : null],
                 ["F&O allocated", f.allocated_fno !== undefined ? "₹ " + fmt0(f.allocated_fno) : null],
                 ["Connected at", S.status.connected_at]];
  $("#cust-tiles").innerHTML = tiles.filter(t => t[1]).map(([k, v]) => `<div class="tile"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`).join("");
  $("#cust-kv").innerHTML = kvRows(c);
  $("#funds-kv").innerHTML = kvRows(f);
}
$("#conn-toggle").onclick = () => {
  if (S.status?.connected) $("#conn-info").hidden = !$("#conn-info").hidden;
  else $("#conn-form").hidden = !$("#conn-form").hidden;
};
$("#profile").onchange = showProfile;
$("#btn-env").onclick = e => busy(e.target, () => loadConfig(true));
async function connectWith(url, payload) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  const j = await r.json();
  if (!j.ok && j.need_login) { askLogin(j.profile, j.login_url); throw new Error(j.error); }
  if (!j.ok) throw new Error(j.error);
  S.status = j.data;
  renderStatus();
  $("#login-box").hidden = true;
  $("#conn-info").hidden = false;
  toast(`Connected with ${S.status.profile}`);
  loadPositions();
}
$("#btn-connect").onclick = e => busy(e.target, () => connectWith("/api/connect", { profile: $("#profile").value }));
$("#btn-login").onclick = e => busy(e.target, async () => {
  toast("Checking the token with ICICI…");
  await connectWith("/api/login", { profile: $("#lb-profile").textContent, token: $("#lb-token").value });
  $("#lb-token").value = ""; loadConfig();
});
$("#lb-token").onkeydown = e => { if (e.key === "Enter") $("#btn-login").click(); };
$("#btn-disconnect").onclick = async () => {
  S.status = await api("POST", "/api/disconnect"); renderStatus(); $("#conn-form").hidden = false;
};
$("#btn-funds").onclick = e => busy(e.target, async () => { await api("POST", "/api/funds"); await refreshStatus(); $("#conn-info").hidden = false; });
$("#dry-run").onchange = async e => {
  const on = e.target.checked;
  if (!on && !S.status?.demo) {
    const yes = await modal("Turn on live orders?", `<div class="live">Orders from this app will be sent to ICICI for real.</div>`, "Yes, live orders");
    if (!yes) { e.target.checked = true; return; }
  }
  S.status = await api("POST", "/api/dry_run", { on }); renderStatus();
};

// ------------------------------------------------------------------ tabs
function showTab(name) {
  $$("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === name));
  $$(".tab").forEach(t => t.hidden = t.id !== "tab-" + name);
  store("tab", name);
  if (name === "strategies") loadStrategies();
  if (name === "analysis") loadAnalysis();
  if (name === "events") loadEvents();
  if (name === "trades" && !S.trades) loadTrades(null, "db");
  if (name === "orders" && !$("#or-table").innerHTML) loadOrders();
  if (name === "positions" && !$("#pos-table").innerHTML && S.status?.connected) loadPositions();
}
$$("#tabs button").forEach(b => b.onclick = () => showTab(b.dataset.tab));

function needConn() {
  if (!S.status?.connected) { toast("Connect first (top of the page)", true); $("#conn-form").hidden = false; return false; }
  return true;
}

// ------------------------------------------------------------------ positions
async function loadPositions(btn) {
  if (!needConn()) return;
  await busy(btn, async () => { S.positions = await api("GET", "/api/positions"); renderPositions(); });
}
function renderPositions() {
  const rows = S.positions;
  const t = $("#pos-table");
  if (!rows.length) { t.innerHTML = `<tr><td class="empty">No open positions</td></tr>`; $("#pos-total").textContent = ""; return; }
  const sum = list => list.reduce((a, p) => a + p.pnl, 0);
  const total = sum(rows);
  $("#pos-total").innerHTML = `P&amp;L <span class="${pn(total)}">₹ ${fmt(total)}</span>`;
  const row = p => `<tr data-id="${p.id}" data-grp="${esc(p.segment === "cash" ? "cash" : "fo")}|${esc(p.code)}">
      <td><input type="checkbox" class="pos-sel"></td><td><b>${esc(p.label)}</b></td><td class="muted">${esc(p.product)}</td>
      <td class="side-${p.side}">${p.side.toUpperCase()}</td><td class="n">${fmt0(p.qty)}</td><td class="n">${fmt(p.avg)}</td>
      <td class="n">${fmt(p.ltp)}</td><td class="n ${pn(p.pnl)}">${fmt(p.pnl)}</td>
      <td class="n"><input class="qty pos-qty" type="number" min="1" max="${p.qty}" value="${p.qty}"></td>
      <td><select class="pos-type"><option value="market">market</option><option value="limit">limit</option></select></td>
      <td class="n"><input class="num pos-price" type="number" step="0.05" value="${p.ltp}" disabled></td></tr>`;
  // Cash first, then F&O (options and futures); inside each, one group per stock
  const sections = [["cash", "Cash", rows.filter(p => p.segment === "cash")],
                    ["fo", "F&O", rows.filter(p => p.segment !== "cash")]].filter(x => x[2].length);
  let html = `<tr><th><input type="checkbox" id="pos-all"></th><th>Instrument</th><th>Product</th><th>Side</th><th class="n">Qty</th>
    <th class="n">Avg</th><th class="n">LTP</th><th class="n">P&amp;L</th><th class="n">Close qty</th><th>Order</th><th class="n">Limit price</th></tr>`;
  for (const [key, title, list] of sections) {
    const s = sum(list);
    html += `<tr class="pos-sec"><td colspan="7">${title} <span class="muted small">${list.length} position${list.length === 1 ? "" : "s"}</span></td>
      <td class="n ${pn(s)}">${fmt(s)}</td><td colspan="3"></td></tr>`;
    const byStock = {};
    list.forEach(p => (byStock[p.code] = byStock[p.code] || []).push(p));
    for (const code of Object.keys(byStock).sort()) {
      const g = byStock[code], gs = sum(g);
      // options before futures inside a stock, then by expiry and strike
      g.sort((x, y) => (x.segment === y.segment ? 0 : x.segment === "option" ? -1 : 1) || String(x.expiry).localeCompare(String(y.expiry)) || x.strike - y.strike);
      html += `<tr class="pos-grp"><td><input type="checkbox" class="grp-sel" data-grp="${key}|${esc(code)}" title="select all ${esc(code)}"></td>
        <td colspan="6"><b>${esc(code)}</b> <span class="muted small">${g.length} leg${g.length === 1 ? "" : "s"}${key === "fo" ? ` · ${g.filter(p => p.segment === "option").length} option, ${g.filter(p => p.segment === "future").length} future` : ""}</span></td>
        <td class="n ${pn(gs)}"><b>${fmt(gs)}</b></td><td colspan="3"></td></tr>` + g.map(row).join("");
    }
  }
  t.innerHTML = html;
  $("#pos-all").onchange = e => { $$(".pos-sel, .grp-sel").forEach(c => c.checked = e.target.checked); posSel(); };
  $$(".grp-sel").forEach(g => g.onchange = () => {
    $$(`#pos-table tr[data-grp="${CSS.escape(g.dataset.grp)}"] .pos-sel`).forEach(c => c.checked = g.checked); posSel(); });
  $$(".pos-sel").forEach(c => c.onchange = posSel);
  $$(".pos-type").forEach(s => s.onchange = () => { s.closest("tr").querySelector(".pos-price").disabled = s.value !== "limit"; });
  $("#pos-note").textContent = `Closing sends the opposite order (sell a long, buy back a short). Updated ${new Date().toLocaleTimeString()}.`;
  posSel();
}
function posSel() { $("#pos-close").disabled = !$$(".pos-sel").some(c => c.checked); }
$("#pos-refresh").onclick = e => loadPositions(e.target);
$("#pos-close").onclick = async () => {
  const items = $$(".pos-sel").filter(c => c.checked).map(c => {
    const tr = c.closest("tr");
    return { id: tr.dataset.id, qty: +tr.querySelector(".pos-qty").value, order_type: tr.querySelector(".pos-type").value,
             price: +tr.querySelector(".pos-price").value };
  });
  const byId = Object.fromEntries(S.positions.map(p => [p.id, p]));
  const list = items.map(i => { const p = byId[i.id];
    return `<tr><td class="side-${p.side === "buy" ? "sell" : "buy"}">${p.side === "buy" ? "SELL" : "BUY"}</td><td>${esc(p.label)}</td>
            <td class="n">${fmt0(i.qty)}</td><td>${i.order_type === "market" ? "market" : "limit " + fmt(i.price)}</td></tr>`; }).join("");
  if (!await modal(`Close ${items.length} position(s)?`, modeBanner() + `<table class="grid">${list}</table>`, "Close")) return;
  await busy($("#pos-close"), async () => {
    const res = await api("POST", "/api/positions/close", { items });
    res.forEach(r => toast(r.ok ? `${r.label}: order ${r.order_id}` : `${r.label || r.id}: ${r.error}`, !r.ok));
    setTimeout(() => loadPositions(), 1500);
  });
};

// ------------------------------------------------------------------ trades (saved to trade_analysis.db)
async function loadTrades(btn, source = "icici") {
  if (source === "icici" && !needConn()) return;
  await busy(btn, async () => {
    const q = new URLSearchParams({ from: $("#tr-from").value, to: $("#tr-to").value, exchange: $("#tr-exch").value,
                                    source, untagged: $("#tr-untagged").checked ? "1" : "" });
    const r = await api("GET", "/api/trades?" + q);
    S.trades = r.rows;
    const sv = r.saved;
    $("#tr-saved").textContent = sv
      ? `Fetched ${sv.fetched} from ICICI: ${sv.inserted} new saved, ${sv.updated} had brokerage/taxes filled in, ${sv.unchanged} already saved` +
        `${sv.tagged_from_import ? `, ${sv.tagged_from_import} tagged from an imported mapping` : ""}` +
        `${sv.remarks_from_import ? `, ${sv.remarks_from_import} remarks restored from an import` : ""}` +
        `${sv.moved ? `, ${Object.entries(sv.moved).map(([k, n]) => `${n} moved here from ${k}'s trades (ICICI says they are this account's)`).join(", ")}` : ""}. Showing ${S.status?.account || "this account"}'s saved trades.`
      : `Showing ${S.status?.account || "this account"}'s saved trades (no ICICI call).`;
    $("#an-dbpath").textContent = r.db;
    renderTrades();
    loadTcodeList();
  });
}
async function loadTcodeList() {
  try { S.tcodes = await api("GET", "/api/tcodes"); } catch { return; }
}
function renderTrades() {
  const f = $("#tr-filter").value.trim().toUpperCase();
  const rows = (S.trades || []).filter(t => !f || (t.instrument + " " + (t.tcode || "") + " " + (t.remark || "")).toUpperCase().includes(f));
  const buy = rows.filter(t => t.action === "buy").reduce((a, t) => a + t.value, 0);
  const sell = rows.filter(t => t.action === "sell").reduce((a, t) => a + t.value, 0);
  const costs = rows.reduce((a, t) => a + t.brokerage + t.taxes, 0);
  const untagged = rows.filter(t => !t.tcode).length;
  $("#tr-summary").innerHTML = [["Trades", fmt0(rows.length)], ["Without tcode", fmt0(untagged)], ["Bought", "₹ " + fmt0(buy)], ["Sold", "₹ " + fmt0(sell)],
    ["Sold − bought", `<span class="${pn(sell - buy)}">₹ ${fmt0(sell - buy)}</span>`], ["Brokerage + taxes", "₹ " + fmt0(costs)]]
    .map(([k, v]) => `<div class="tile"><div class="k">${k}</div><div class="v">${v}</div></div>`).join("");
  $("#tr-table").innerHTML = !rows.length ? `<tr><td class="empty">No saved trades in this range - use "Fetch from ICICI &amp; save"</td></tr>` :
    `<tr><th>Date</th><th>Instrument</th><th>Side</th><th class="n">Qty</th><th class="n">Price</th><th class="n">Value</th>
     <th class="n">Brokerage</th><th class="n">Taxes</th><th>Tcode</th><th>Remark</th><th>Product</th><th>Order id</th></tr>` +
    rows.map(t => `<tr data-seg="${t.segment}" data-oid="${esc(t.order_id)}">
      <td>${esc(t.trade_date)}</td><td><b>${esc(t.instrument)}</b></td><td class="side-${t.action}">${t.action.toUpperCase()}</td>
      <td class="n">${fmt0(t.quantity)}</td><td class="n">${fmt(t.price)}</td><td class="n">${fmt(t.value)}</td>
      <td class="n">${t.brokerage ? fmt(t.brokerage) : '<span class="muted">0</span>'}</td><td class="n">${t.taxes ? fmt(t.taxes) : '<span class="muted">0</span>'}</td>
      <td class="tc-cell"><input class="in tc-in" autocomplete="off" spellcheck="false" value="${esc(t.tcode || "")}" data-was="${esc(t.tcode || "")}" placeholder="tcode">
        <button class="tiny tc-save" hidden>Save</button>${t.tcode ? `<button class="copy" title="copy ${esc(t.tcode)}" data-copy="${esc(t.tcode)}">⧉</button><span class="tc-go" title="open in Analysis" data-open="${esc(t.tcode)}">↗</span>` : ""}</td>
      <td class="rm-cell"><input class="in rm-in" autocomplete="off" value="${esc(t.remark || "")}" data-was="${esc(t.remark || "")}"
        placeholder="remark (Enter saves)" title="${esc(t.remark || "")}"></td>
      <td class="muted">${esc(t.product_type)}</td><td class="muted small">${esc(t.order_id)}</td></tr>`).join("");
  $$("#tr-table tr[data-oid]").forEach(tr => {
    const inp = tr.querySelector(".tc-in"), btn = tr.querySelector(".tc-save");
    const dirty = () => { const d = inp.value.trim().toLowerCase() !== inp.dataset.was.toLowerCase(); btn.hidden = !d;
                          tr.classList.toggle("dirty", d); inp.classList.remove("bad"); inp.title = ""; };
    inp.oninput = dirty;
    inp.onkeydown = e => { if (e.key === "Enter") btn.click(); if (e.key === "Escape") { inp.value = inp.dataset.was; dirty(); } };
    btn.onclick = () => saveTradeTcode(tr, inp, btn);
    const rm = tr.querySelector(".rm-in");
    rm.oninput = () => tr.classList.toggle("dirty", rm.value.trim() !== rm.dataset.was || inp.value.trim().toLowerCase() !== inp.dataset.was.toLowerCase());
    rm.onkeydown = e => { if (e.key === "Enter") rm.blur(); if (e.key === "Escape") { rm.value = rm.dataset.was; rm.oninput(); rm.blur(); } };
    rm.onchange = () => saveTradeRemark(tr, rm);
    const go = tr.querySelector(".tc-go");
    if (go) go.onclick = () => { S.anOpen = go.dataset.open; showTab("analysis"); };
  });
}
async function saveTradeRemark(tr, rm) {
  const text = rm.value.trim();
  if (text === rm.dataset.was) { rm.oninput(); return; }
  try {
    const r = await api("POST", "/api/trades/remark", { segment: tr.dataset.seg, order_id: tr.dataset.oid, remark: text });
    const t = S.trades.find(x => x.order_id === tr.dataset.oid && x.segment === tr.dataset.seg);
    if (t) t.remark = r.remark;
    rm.value = rm.dataset.was = rm.title = r.remark || "";
    rm.oninput();
    toast(r.remark ? "remark saved" : "remark removed", false, 1200);
  } catch (e) {
    toast(e.message, true);
    rm.classList.add("bad");
  }
}
function findTcode(code) {
  const c = code.trim().toLowerCase();
  return (S.tcodes || []).find(x => x.code.toLowerCase() === c);
}
async function saveTradeTcode(tr, inp, btn) {
  const code = inp.value.trim();
  await busy(btn, async () => {
    let tc = code ? findTcode(code) : null;
    if (code && !tc) { await loadTcodeList(); tc = findTcode(code); }      // maybe created in another tab
    if (code && !tc) {
      inp.classList.add("bad");
      inp.title = `${code} is not a tcode - create it with + New tcode`;
      toast(`tcode "${code}" does not exist - create it first with + New tcode`, true);
      inp.focus(); inp.select();
      return;
    }
    await api("POST", "/api/trades/tcode", { items: [{ segment: tr.dataset.seg, order_id: tr.dataset.oid }], tcode: code });
    const t = S.trades.find(x => x.order_id === tr.dataset.oid && x.segment === tr.dataset.seg);
    if (t) t.tcode = tc ? tc.code : null;
    toast(tc ? `${t ? t.instrument : "trade"} → ${tc.code}${tc.status === "closed" ? " (note: this tcode is closed)" : ""}` : "tcode removed",
          false, tc && tc.status === "closed" ? 4000 : 1500);
    renderTrades();
  });
}
$("#tr-load").onclick = e => loadTrades(e.target, "icici");
$("#tr-db").onclick = e => loadTrades(e.target, "db");
$("#tr-untagged").onchange = () => loadTrades(null, "db");
$("#tr-filter").oninput = renderTrades;
$("#tr-newtc").onclick = () => newTcodeDialog();
$("#tr-export").onclick = () => {                 // the browser downloads the file (Content-Disposition)
  window.location.href = `/api/trades/export?format=${$("#tr-exp-fmt").value}`;
  toast("Export downloading - a copy is also kept automatically in the backups folder", false, 4000);
};
$("#tr-import").onclick = () => { $("#tr-import-file").value = ""; $("#tr-import-file").click(); };
$("#tr-import-file").onchange = async e => {
  const file = e.target.files[0];
  if (!file) return;
  const ok = await modal(`Import tcodes from ${esc(file.name)}?`, `
    <p>Each order id in the file gets its tcode. Missing tcodes are created. Trades that are not saved here yet are
      tagged automatically when you next fetch them from ICICI.</p>
    <label class="check"><input type="checkbox" id="imp-over"> Overwrite trades that already have a different tcode</label>
    <p class="muted small">A backup of the current mapping is written first.</p>`, "Import");
  if (!ok) return;
  const fd = new FormData();
  fd.append("file", file);
  fd.append("overwrite", $("#imp-over")?.checked ? "1" : "0");
  await busy($("#tr-import"), async () => {
    const r = await fetch("/api/trades/import", { method: "POST", body: fd });
    const j = await r.json();
    if (!j.ok) throw new Error(j.error);
    const d = j.data;
    const conf = d.conflict_list?.length ? `<p><b>${d.conflicts} trade(s) kept their current tcode</b> (tick Overwrite to replace):</p><ul>` +
      d.conflict_list.slice(0, 10).map(c => `<li>${esc(c.order_id)}: saved <b>${esc(c.saved)}</b>, file says <b>${esc(c.file)}</b></li>`).join("") + "</ul>" : "";
    await modal("Import done", `<table class="kv">
      <tr><td>Trades tagged</td><td>${d.tagged}</td></tr><tr><td>Already had that tcode</td><td>${d.same}</td></tr>
      <tr><td>Overwritten</td><td>${d.overwritten}</td></tr><tr><td>Kept (different tcode)</td><td>${d.conflicts}</td></tr>
      <tr><td>Not fetched yet - tagged on next fetch</td><td>${d.pending}</td></tr>
      <tr><td>Remarks filled in</td><td>${d.remarks ?? 0}</td></tr><tr><td>Kept (different remark)</td><td>${d.remark_conflicts ?? 0}</td></tr>
      <tr><td>Tcodes created</td><td>${d.tcodes_created}</td></tr><tr><td>Rows skipped (no order id / tcode / remark)</td><td>${d.bad_rows}</td></tr></table>${conf}`, "OK");
    await loadTcodeList();
    if (S.trades) await loadTrades(null, "db");
  });
};

// ------------------------------------------------------------------ new tcode (Trades and Analysis tabs)
async function newTcodeDialog() {
  if (!S.params) { try { S.params = await api("GET", "/api/params"); } catch (e) { toast(e.message, true); return; } }
  const p = S.params;
  const ok = await modal("New tcode", `
    <div class="grid3" style="grid-template-columns: 1fr 1fr">
      <label>Code <input id="nt-code" placeholder="e.g. nifty-straddle (blank = t001, t002 …)"></label>
      <label>Type <select id="nt-type">${opts(p.tcode_type, "", "-")}</select></label>
      <label>Status <select id="nt-status">${opts(p.tcode_status, "active", "-")}</select></label>
      <label>Notes <input id="nt-notes"></label>
    </div>
    <p class="muted small">Saved in lower case. If the code is already taken, a serial is added (nifty-straddle-2, -3 …). Spaces become dashes.</p>`, "Create");
  if (!ok) return;
  await busy(null, async () => {
    const r = await api("POST", "/api/tcodes/create", { code: $("#nt-code").value, type: $("#nt-type").value || null,
      status: $("#nt-status").value || "active", notes: $("#nt-notes").value || null });
    toast(r.changed ? `Created ${r.code} (${r.asked || "blank"} ${r.asked ? "was taken" : "→ next serial"})` : `Created ${r.code}`, false, 7000);
    try { await navigator.clipboard.writeText(r.code); } catch { /* not allowed - the copy icon is there */ }
    await loadTcodeList();
    if (!$("#tab-analysis").hidden) await loadAnalysis();
  });
}

// ------------------------------------------------------------------ orders
async function loadOrders(btn) {
  if (!S.status?.connected) return;
  await busy(btn, async () => {
    const q = new URLSearchParams({ from: $("#or-from").value, to: $("#or-to").value, exchange: $("#or-exch").value });
    S.orders = await api("GET", "/api/orders?" + q);
    renderOrders();
  });
}
function renderOrders() {
  const rows = (S.orders || []).filter(o => !$("#or-open").checked || o.open);
  $("#or-table").innerHTML = !rows.length ? `<tr><td class="empty">No orders</td></tr>` :
    `<tr><th>Time</th><th>Instrument</th><th>Side</th><th>Type</th><th class="n">Qty</th><th class="n">Price</th><th class="n">Avg fill</th>
     <th class="n">Pending</th><th>Status</th><th>Order id</th><th>Change</th></tr>` +
    rows.map(o => `<tr data-id="${esc(o.order_id)}" data-ex="${esc(o.exchange_code)}">
      <td class="small">${esc(o.order_datetime)}</td><td><b>${esc(instr(o))}</b></td>
      <td class="side-${/^b/i.test(o.action) ? "buy" : "sell"}">${esc(String(o.action).toUpperCase())}</td><td>${esc(o.order_type)}</td>
      <td class="n">${fmt0(o.quantity)}</td><td class="n">${fmt(o.price)}</td><td class="n">${o.average_price ? fmt(o.average_price) : "-"}</td>
      <td class="n">${fmt0(o.pending_quantity)}</td><td><span class="st ${stClass(o.status)}">${esc(o.status)}</span></td>
      <td class="muted small">${esc(o.order_id)}</td>
      <td>${o.open ? `<span class="leg-actions"><select class="o-type"><option value="limit">limit</option><option value="market">market</option></select>
        <input class="num o-price" type="number" step="0.05" value="${o.price || ""}"><button class="tiny o-mod">Modify</button>
        <button class="tiny ghost danger o-can">Cancel</button></span>` : ""}</td></tr>`).join("");
  $$(".o-type").forEach(s => s.onchange = () => { s.parentElement.querySelector(".o-price").disabled = s.value === "market"; });
  $$(".o-mod").forEach(b => b.onclick = () => { const tr = b.closest("tr");
    busy(b, async () => { await api("POST", "/api/orders/modify", { exchange: tr.dataset.ex, order_id: tr.dataset.id,
      order_type: tr.querySelector(".o-type").value, price: tr.querySelector(".o-price").value }); toast("Modify sent"); loadOrders(); }); });
  $$(".o-can").forEach(b => b.onclick = () => { const tr = b.closest("tr");
    busy(b, async () => { await api("POST", "/api/orders/cancel", { exchange: tr.dataset.ex, order_id: tr.dataset.id }); toast("Cancel sent"); loadOrders(); }); });
}
$("#or-load").onclick = e => { if (needConn()) loadOrders(e.target); };
$("#or-open").onchange = renderOrders;

// ------------------------------------------------------------------ stock
$("#st-lookup").onclick = e => { if (!needConn()) return; busy(e.target, async () => {
  const r = await api("GET", "/api/resolve?symbol=" + encodeURIComponent($("#st-symbol").value));
  $("#st-code").value = r.code; $("#st-name").textContent = r.name || "";
}); };
$("#st-symbol").onkeydown = e => { if (e.key === "Enter") $("#st-lookup").click(); };
$("#st-code").onkeydown = e => { if (e.key === "Enter") $("#st-load").click(); };
$("#st-load").onclick = e => loadStock(e.target, "");
async function loadStock(btn, refresh) {
  if (!needConn()) return;
  const code = $("#st-code").value.trim().toUpperCase();
  if (!code) { toast("Type the ICICI code, or use Find ICICI code", true); return; }
  await busy(btn, async () => {
    const q = new URLSearchParams({ symbol: $("#st-symbol").value.trim(), refresh });
    const d = await api("GET", `/api/stock/${encodeURIComponent(code)}?${q}`);
    if (S.stock?.code !== d.code) { S.expiry = null; S.chain = null; }
    S.stock = d;
    remember(d);
    S.bcode = d.code;
    renderStock();
    renderBuilder();
    if (!S.expiry && d.expiries?.length) await loadChain(d.expiries[0], false);
    else if (S.expiry && refresh === "all") await loadChain(S.expiry, true);
  });
}
function remember(d) {
  const r = (store("recent") || []).filter(x => x.code !== d.code);
  r.unshift({ code: d.code, symbol: d.symbol || "" });
  store("recent", r.slice(0, 6));
  renderRecent();
}
function renderRecent() {
  $("#st-recent").innerHTML = (store("recent") || []).map(x => `<button class="ghost" data-code="${esc(x.code)}" data-sym="${esc(x.symbol)}">${esc(x.symbol || x.code)}</button>`).join("");
  $$("#st-recent button").forEach(b => b.onclick = () => { $("#st-code").value = b.dataset.code; $("#st-symbol").value = b.dataset.sym; loadStock(b, ""); });
}
function bsButtons(kind, extra) {
  const data = esc(JSON.stringify(extra));
  return `<button class="b" data-add="${kind}" data-act="buy" data-x="${data}">B</button> <button class="s" data-add="${kind}" data-act="sell" data-x="${data}">S</button>`;
}
function wireAdd(root) {
  $$("[data-add]", root).forEach(b => b.onclick = () => addLeg(b.dataset.add, b.dataset.act, JSON.parse(b.dataset.x)));
}
function renderStock() {
  const d = S.stock, c = d.cash || {};
  $("#st-body").hidden = false;
  $("#st-lot").value = d.lot || "";
  updateStratLink();
  $("#st-cash").innerHTML = `<div><div class="muted small">${esc(d.symbol || "")} · ${esc(d.code)} · NSE cash</div>
      <div class="ltp">${fmt(c.ltp)} <span class="small ${pn(c.change_pct)}">${c.change_pct > 0 ? "+" : ""}${fmt(c.change_pct)}%</span></div></div>
    <div class="meta"><span>O ${fmt(c.open)}</span><span>H ${fmt(c.high)}</span><span>L ${fmt(c.low)}</span><span>PC ${fmt(c.prev_close)}</span>
      <span>Bid ${fmt(c.bid)} / Ask ${fmt(c.ask)}</span><span>Vol ${fmt0(c.volume)}</span></div>
    <div>${bsButtons("cash", { ltp: c.ltp })}</div>
    <div class="muted small">as of ${esc(c.time || "")} <button class="ghost tiny" data-refresh="cash">refresh</button></div>`;
  const fut = d.futures || [];
  $("#st-fut-time").textContent = fut.length ? "as of " + fut[0].time : "";
  $("#st-futures").innerHTML = !fut.length ? `<tr><td class="empty">No futures for ${esc(d.code)} (not an F&amp;O stock?)</td></tr>` :
    `<tr><th>Expiry</th><th class="n">LTP</th><th class="n">Chg %</th><th class="n">Bid</th><th class="n">Ask</th><th class="n">OI</th>
     <th class="n">Chg OI</th><th class="n">Volume</th><th class="n">Basis</th><th class="c">Trade</th></tr>` +
    fut.map(f => `<tr><td><b>${ddmon(f.expiry)}</b> <span class="muted small">${f.expiry}</span></td><td class="n">${fmt(f.ltp)}</td>
      <td class="n ${pn(f.change_pct)}">${fmt(f.change_pct)}</td><td class="n">${fmt(f.bid)}</td><td class="n">${fmt(f.ask)}</td>
      <td class="n">${fmt0(f.oi)}</td><td class="n ${pn(f.chg_oi)}">${fmt0(f.chg_oi)}</td><td class="n">${fmt0(f.volume)}</td>
      <td class="n">${fmt(f.ltp - (c.ltp || 0))}</td><td class="c">${bsButtons("future", { expiry: f.expiry, ltp: f.ltp })}</td></tr>`).join("");
  renderExpiries();
  wireAdd($("#tab-stock"));
  $$("[data-refresh]").forEach(b => b.onclick = () => loadStock(b, b.dataset.refresh));
}
function renderExpiries() {
  const d = S.stock, monthly = new Set((d.futures || []).map(f => f.expiry));
  const today = new Date(); today.setHours(0, 0, 0, 0);
  $("#st-expiries").innerHTML = (d.expiries || []).map(x => {
    const dd = parseDate(x), days = Math.round((dd - today) / 864e5);
    return `<button data-exp="${x}" class="${x === S.expiry ? "on" : ""}" title="${x}">${ddmon(x)}${monthly.has(x) ? " M" : ""}
      <span class="small muted">${days}d</span>${d.chains?.[x] ? '<span class="dot" title="cached"></span>' : ""}</button>`;
  }).join("") || `<span class="muted small">No option expiries found</span>`;
  $$("#st-expiries button").forEach(b => b.onclick = () => loadChain(b.dataset.exp, false, b));
}
async function loadChain(expiry, refresh, btn) {
  await busy(btn, async () => {
    const q = refresh ? "?refresh=1" : "";
    S.chain = await api("GET", `/api/stock/${encodeURIComponent(S.stock.code)}/chain/${expiry}${q}`);
    S.expiry = expiry;
    S.stock.chains = S.stock.chains || {};
    S.stock.chains[expiry] = { time: S.chain.time };
    renderExpiries();
    renderChain(true);
  });
}
function renderChain(scroll) {
  const ch = S.chain;
  if (!ch) return;
  $("#st-chain-time").textContent = `${S.stock.code} ${ddmon(ch.expiry)} · spot ${fmt(ch.spot)} · as of ${ch.time}`;
  $("#st-chain-refresh").hidden = false;
  const spot = ch.spot || S.stock.cash?.ltp || 0;
  const rows = ch.rows || [];
  if (!rows.length) { $("#st-chain").innerHTML = `<tr><td class="empty">Empty chain</td></tr>`; return; }
  let atm = 0;
  rows.forEach((r, i) => { if (Math.abs(r.strike - spot) < Math.abs(rows[atm].strike - spot)) atm = i; });
  const w = +$("#st-window").value;
  const shown = rows.slice(Math.max(0, atm - w), atm + w + 1);
  const cell = (o, k, cls = "") => `<td class="${cls}">${o ? (k === "oi" || k === "chg_oi" ? fmt0(o[k]) : fmt(o[k])) : "-"}</td>`;
  $("#st-chain").innerHTML = `<tr><th class="ce-h">CE OI</th><th class="ce-h">Chg OI</th><th class="ce-h">Bid / Ask</th><th class="ce-h">CE LTP</th><th></th>
      <th class="strike">Strike</th><th></th><th class="pe-h">PE LTP</th><th class="pe-h">Bid / Ask</th><th class="pe-h">Chg OI</th><th class="pe-h">PE OI</th></tr>` +
    shown.map(r => {
      const ce = r.ce, pe = r.pe, ceItm = r.strike < spot ? "itm" : "", peItm = r.strike > spot ? "itm" : "";
      const isAtm = r === rows[atm];
      return `<tr class="${isAtm ? "atm" : ""}">
        ${cell(ce, "oi", ceItm)}${cell(ce, "chg_oi", ceItm + " " + pn(ce?.chg_oi))}
        <td class="${ceItm} small muted">${ce ? fmt(ce.bid) + " / " + fmt(ce.ask) : ""}</td>${cell(ce, "ltp", ceItm)}
        <td class="act">${ce ? bsButtons("option", { expiry: ch.expiry, strike: r.strike, right: "call", ltp: ce.ltp }) : ""}</td>
        <td class="strike">${fmt(r.strike, r.strike % 1 ? 1 : 0)}</td>
        <td class="act">${pe ? bsButtons("option", { expiry: ch.expiry, strike: r.strike, right: "put", ltp: pe.ltp }) : ""}</td>
        ${cell(pe, "ltp", peItm)}<td class="${peItm} small muted">${pe ? fmt(pe.bid) + " / " + fmt(pe.ask) : ""}</td>
        ${cell(pe, "chg_oi", peItm + " " + pn(pe?.chg_oi))}${cell(pe, "oi", peItm)}</tr>`;
    }).join("");
  wireAdd($("#st-chain"));
  if (scroll) { const a = $("#st-chain tr.atm"); if (a) { const wrap = $(".chain-wrap"); wrap.scrollTop = a.offsetTop - wrap.clientHeight / 2; } }
}
$("#st-window").onchange = () => renderChain(true);
$("#st-chain-refresh").onclick = e => loadChain(S.expiry, true, e.target);
$("#st-refresh-all").onclick = e => loadStock(e.target, "all");
$("#st-lot-save").onclick = e => busy(e.target, async () => {
  S.stock = await api("POST", `/api/stock/${S.stock.code}/lot`, { lot: +$("#st-lot").value || null }); toast("Lot size saved"); renderStock();
});

// ------------------------------------------------------------------ strategy builder
function addLeg(seg, action, x) {
  const d = S.stock;
  const lot = +$("#st-lot").value || d.lot || 0;
  if (seg !== "cash" && !lot) toast("Lot size unknown - type it next to the cash price, quantity set to 1 for now", true);
  const qty = seg === "cash" ? 1 : (lot || 1);
  const leg = { segment: seg, code: d.code, action, qty, order_type: "limit", price: x.ltp || 0, ref_ltp: x.ltp || 0,
                product: seg === "cash" ? "margin" : "", expiry: x.expiry || "", strike: x.strike || 0, right: x.right || (seg === "future" ? "others" : ""),
                lot: seg === "cash" ? 1 : lot };
  leg.label = legLabel(leg);
  S.bcode = d.code;
  const b = B();
  if (b.id && b.placed) { b.id = null; }
  const same = b.legs.find(l => l.label === leg.label && l.action === action);
  if (same) same.qty += qty; else b.legs.push(leg);
  b.underlying = d.code;
  if (!b.name) b.name = `${d.symbol || d.code} ${new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}`;
  renderBuilder(true);
  toast(`${action.toUpperCase()} ${leg.label} added`, false, 1500);
}
// net premium paid / received: options and cash stock; futures cost nothing upfront (margin only), so they are left out
function netOf(legs) { return legs.reduce((a, l) => l.segment === "future" ? a : a + (l.action === "sell" ? 1 : -1) * (+l.price || 0) * (+l.qty || 0), 0); }
function renderBuilder(open) {
  const b = B(), el = $("#builder");
  const others = Object.values(S.builders).filter(x => x.underlying !== S.bcode && x.legs.length);
  el.hidden = !b.legs.length && !others.length;
  if (open) setBuilderMin(false);
  $("#bd-stock").textContent = S.bcode || "-";
  $("#bd-others").innerHTML = others.length ? "other stocks: " + others.map(x =>
    `<button class="ghost tiny" data-draft="${esc(x.underlying)}" title="switch the builder to ${esc(x.underlying)}">${esc(x.underlying)} (${x.legs.length})</button>`).join(" ") : "";
  $$("#bd-others [data-draft]").forEach(btn => btn.onclick = () => switchDraft(btn.dataset.draft));
  $("#bd-name").value = b.name;
  $("#bd-editing").textContent = b.id ? `editing saved strategy ${b.id}` : "new";
  const net = netOf(b.legs);
  $("#bd-net").innerHTML = b.legs.length ? `${net >= 0 ? "Net credit" : "Net debit"} <span class="${pn(net)}">₹ ${fmt(Math.abs(net))}</span>` : "";
  $("#bd-legs").innerHTML = !b.legs.length ? `<p class="muted small">No legs for ${esc(S.bcode)} yet - press B or S on the Stock tab.</p>` :
    b.legs.map((l, i) => `<div class="bl" data-i="${i}">
      <div class="bl-1"><button class="${l.action === "buy" ? "b" : "s"} bd-side" title="switch buy / sell">${l.action === "buy" ? "BUY" : "SELL"}</button>
        <b>${esc(l.label)}</b><span class="grow"></span><button class="ghost tiny bd-del" title="remove this leg">✕</button></div>
      <div class="bl-2">
        ${l.segment !== "cash" && l.lot > 1
          ? `<label>Lots <input class="qty bd-lots" type="number" min="1" step="1" value="${+(l.qty / l.lot).toFixed(2)}"></label>
             <span class="muted small">× ${l.lot} = ${fmt0(l.qty)} qty</span>`
          : `<label>Qty <input class="qty bd-qty" type="number" min="1" step="1" value="${l.qty}"></label>`}
        <select class="bd-type"><option value="limit" ${l.order_type === "limit" ? "selected" : ""}>limit</option><option value="market" ${l.order_type === "market" ? "selected" : ""}>market</option></select>
        <input class="num bd-price" type="number" step="0.05" value="${l.price}" title="limit price" ${l.order_type === "market" ? "disabled" : ""}>
        ${l.segment === "cash" ? `<select class="bd-prod"><option value="margin" ${l.product === "margin" ? "selected" : ""}>intraday</option><option value="cash" ${l.product === "cash" ? "selected" : ""}>delivery</option></select>` : ""}
      </div>
      <div class="bl-3"><span>LTP when added ${fmt(l.ref_ltp)}</span><span>value ₹ ${fmt((+l.price || 0) * l.qty)}</span><span data-iv="${i}"></span></div>
    </div>`).join("");
  $$("#bd-legs .bl").forEach(tr => {
    const l = b.legs[+tr.dataset.i];
    tr.querySelector(".bd-side").onclick = () => { l.action = l.action === "buy" ? "sell" : "buy"; renderBuilder(); };
    const q = tr.querySelector(".bd-qty"); if (q) q.onchange = e => { l.qty = Math.max(1, Math.round(+e.target.value || 1)); renderBuilder(); };
    const lt = tr.querySelector(".bd-lots"); if (lt) lt.onchange = e => { l.qty = Math.max(1, Math.round(+e.target.value || 1)) * l.lot; renderBuilder(); };
    tr.querySelector(".bd-type").onchange = e => { l.order_type = e.target.value; renderBuilder(); };
    tr.querySelector(".bd-price").onchange = e => { l.price = +e.target.value || 0; renderBuilder(); };
    const p = tr.querySelector(".bd-prod"); if (p) p.onchange = e => { l.product = e.target.value; };
    tr.querySelector(".bd-del").onclick = () => { b.legs.splice(+tr.dataset.i, 1); renderBuilder(); };
  });
  $("#bd-strip-n").textContent = b.legs.length ? `(${b.legs.length})` : "";
  document.body.classList.toggle("has-bd", !el.hidden);
  document.body.classList.toggle("bd-min", el.classList.contains("min"));
  try { renderRisk(b); } catch (e) { $("#bd-risk").innerHTML = `<p class="small neg">Risk view: ${esc(e.message)}</p>`; }
  saveDrafts();
}
function switchDraft(code) {
  S.bcode = code;
  renderBuilder(true);
  if (S.stock?.code !== code && !$("#tab-stock").hidden) { $("#st-code").value = code; $("#st-symbol").value = ""; loadStock(null, ""); }
}
$("#bd-name").oninput = e => { B().name = e.target.value; saveDrafts(); };
function setBuilderMin(min) {
  $("#builder").classList.toggle("min", min);
  document.body.classList.toggle("bd-min", min);
  store("bdMin", min);
}
$("#bd-min").onclick = () => setBuilderMin(true);
$("#bd-strip").onclick = () => { setBuilderMin(false); renderBuilder(); };
$("#bd-clear").onclick = async () => {
  const b = B();
  if (!b.legs.length) return;
  if (!await modal("Clear all legs?", `Remove all ${b.legs.length} leg${b.legs.length === 1 ? "" : "s"} of the <b>${esc(S.bcode)}</b> strategy from the builder.
    ${b.id ? "The saved strategy itself is not deleted." : "The draft is not saved anywhere."} Other stocks' drafts are kept.`, "Clear all legs")) return;
  S.builders[S.bcode] = newDraft(S.bcode); renderBuilder(); toast(`${S.bcode} builder cleared`);
};
$("#bd-ltp").onclick = () => {
  B().legs.forEach(l => { const p = currentLtp(l); if (p) { l.price = p; l.ref_ltp = p; } });
  renderBuilder(); toast("Prices set from the latest loaded data (refresh the chain for fresher prices)");
};
function currentLtp(l) {
  if (!S.stock || S.stock.code !== l.code) return 0;
  if (l.segment === "cash") return S.stock.cash?.ltp || 0;
  if (l.segment === "future") return (S.stock.futures || []).find(f => f.expiry === l.expiry)?.ltp || 0;
  if (S.chain && S.chain.expiry === l.expiry) {
    const r = S.chain.rows.find(r => r.strike === l.strike);
    return r?.[l.right === "call" ? "ce" : "pe"]?.ltp || 0;
  }
  return 0;
}
async function saveBuilder() {
  const b = B();
  if (!b.legs.length) throw new Error("no legs");
  b.underlying = S.bcode;
  const s = await api("POST", "/api/strategies", { id: b.id, name: b.name, underlying: b.underlying, legs: b.legs });
  b.id = s.id; renderBuilder();
  return s;
}
$("#bd-save").onclick = e => busy(e.target, async () => { const s = await saveBuilder(); toast(`Saved "${s.name}"`); loadStrategies(); });
$("#bd-place").onclick = e => busy(e.target, async () => {
  const s = await saveBuilder();
  if (await placeStrategy(s)) { S.builders[S.bcode] = newDraft(S.bcode); renderBuilder(); }
});
async function placeStrategy(s) {
  const rows = [...s.legs].sort((a, b) => (a.action === "buy" ? 0 : 1) - (b.action === "buy" ? 0 : 1)).map(l =>
    `<tr><td class="side-${l.action}">${l.action.toUpperCase()}</td><td>${esc(l.label)}</td><td class="n">${fmt0(l.qty)}</td>
     <td>${l.order_type === "market" ? "market" : "limit " + fmt(l.price)}</td></tr>`).join("");
  const net = netOf(s.legs);
  const ok = await modal(`Place "${s.name}"?`, modeBanner() + `<table class="grid">${rows}</table>
    <p>${net >= 0 ? "Net credit" : "Net debit"} at these prices: <b>₹ ${fmt(Math.abs(net))}</b>. Buy legs are sent first.</p>`, "Place orders");
  if (!ok) return false;
  const r = await api("POST", `/api/strategies/${s.id}/place`);
  const failed = r.legs.filter(l => l.status === "failed");
  toast(failed.length ? `${failed.length} leg(s) failed - see Strategies` : "Orders sent", !!failed.length);
  showTab("strategies");
  return true;
}

// ------------------------------------------------------------------ strategies tab
async function loadStrategies(btn) {
  await busy(btn, async () => { S.strategies = await api("GET", "/api/strategies"); renderStrategies(); });
}
const stockOf = s => s.underlying || s.legs?.[0]?.code || "?";
function updateStratLink() {
  if (!S.stock) return;
  const code = S.stock.code, n = (S.strategies || []).filter(x => stockOf(x) === code).length;
  $("#st-strats").textContent = n ? `${n} strateg${n === 1 ? "y" : "ies"} for ${code} →` : `no strategies for ${code} yet`;
}
function renderStrategies() {
  const all = S.strategies;
  const live = all.filter(s => s.placed && s.legs.some(l => isOpen(l.status))).length;
  $("#strat-count").hidden = !live; $("#strat-count").textContent = live;
  updateStratLink();
  // stock filter
  const stocks = [...new Set(all.map(stockOf))].sort();
  const sel = $("#sg-stock"), want = S.sgStock ?? sel.value;
  sel.innerHTML = `<option value="">all stocks (${all.length})</option>` + stocks.map(c =>
    `<option value="${esc(c)}" ${c === want ? "selected" : ""}>${esc(c)} (${all.filter(s => stockOf(s) === c).length})</option>`).join("");
  S.sgStock = undefined;
  const list = all.filter(s => !sel.value || stockOf(s) === sel.value);
  if (!list.length) { $("#sg-list").innerHTML = `<div class="empty">No strategies yet. Open the Stock tab, load a symbol and press B or S next to cash, a future or an option.</div>`; return; }
  const groups = {};
  list.forEach(s => (groups[stockOf(s)] = groups[stockOf(s)] || []).push(s));
  $("#sg-list").innerHTML = Object.keys(groups).sort().map(code => {
    const g = groups[code];
    const openLegs = g.reduce((a, s) => a + (s.placed ? s.legs.filter(l => isOpen(l.status)).length : 0), 0);
    return `<div class="sg-group"><div class="sg-ghead"><b>${esc(code)}</b>
      <span class="muted small">${g.length} strateg${g.length === 1 ? "y" : "ies"} · ${g.filter(s => s.placed).length} placed${openLegs ? ` · <span class="st open">${openLegs} open order(s)</span>` : ""}</span>
      <span class="grow"></span><button class="tiny ghost sg-goto" data-code="${esc(code)}">open ${esc(code)} on Stock tab</button></div>` +
      g.map(s => strategyCard(s)).join("") + `</div>`;
  }).join("");
  $$(".sg-goto").forEach(b => b.onclick = () => { $("#st-code").value = b.dataset.code; $("#st-symbol").value = ""; showTab("stock"); loadStock(b, ""); });
  wireStrategyCards(list);
}
function strategyCard(s) {
  {
    const placed = !!s.placed;
    const fills = s.legs.filter(l => l.avg_price);
    const netFill = fills.length === s.legs.length ? s.legs.reduce((a, l) => a + (l.action === "sell" ? 1 : -1) * l.avg_price * l.qty, 0) : null;
    const net = netOf(s.legs);
    return `<div class="strat" data-id="${s.id}">
      <div class="strat-head"><b>${esc(s.name)}</b><span class="muted small">${esc(s.id)} · created ${esc(s.created)}</span>
        ${placed ? `<span class="st ${s.dry_run ? "dry" : "open"}">${s.dry_run ? "dry run" : "placed"} ${esc(s.placed)}</span>` : `<span class="st">not placed</span>`}
        <span class="grow"></span>
        <span class="small">${netFill !== null ? `filled net ${netFill >= 0 ? "credit" : "debit"} <b>₹ ${fmt(Math.abs(netFill))}</b>` : `${net >= 0 ? "credit" : "debit"} ₹ ${fmt(Math.abs(net))} at order prices`}</span>
        ${placed ? `<button class="tiny sg-status">Check status</button>` : `<button class="tiny sg-edit">Edit</button><button class="tiny primary sg-place">Place</button>`}
        <button class="tiny ghost sg-copy">Copy</button><button class="tiny ghost danger sg-del">Delete</button></div>
      <div class="scroll"><table class="grid"><tr><th>Side</th><th>Instrument</th><th class="n">Qty</th><th>Order</th><th class="n">Price</th>
        ${placed ? `<th>Status</th><th class="n">Filled</th><th class="n">Avg</th><th>Order id</th><th>Change</th>` : ""}</tr>
        ${s.legs.map((l, i) => `<tr data-n="${i}"><td class="side-${l.action}">${l.action.toUpperCase()}</td><td><b>${esc(l.label)}</b></td>
          <td class="n">${fmt0(l.qty)}</td><td>${esc(l.order_type)}</td><td class="n">${l.order_type === "market" ? "-" : fmt(l.price)}</td>
          ${placed ? `<td><span class="st ${stClass(l.status)}">${esc(l.status || "-")}</span>${l.error || l.reason ? `<div class="small neg">${esc(l.error || l.reason)}</div>` : ""}</td>
            <td class="n">${l.filled !== undefined ? fmt0(l.filled) : "-"}</td><td class="n">${l.avg_price ? fmt(l.avg_price) : "-"}</td>
            <td class="muted small">${esc(l.order_id || "")}</td><td>${legActions(l)}</td>` : ""}</tr>`).join("")}
      </table></div>${s.checked ? `<div class="muted small">status checked ${esc(s.checked)}</div>` : ""}</div>`;
  }
}
function wireStrategyCards(list) {
  $$(".strat").forEach(card => {
    const id = card.dataset.id, s = list.find(x => x.id === id);
    const on = (sel, fn) => { const b = card.querySelector(sel); if (b) b.onclick = () => busy(b, fn); };
    on(".sg-status", async () => { await api("GET", `/api/strategies/${id}/status`); loadStrategies(); });
    on(".sg-place", async () => { await placeStrategy(s); loadStrategies(); });
    on(".sg-edit", async () => {
      const code = stockOf(s);
      S.builders[code] = { id: s.id, name: s.name, underlying: code, legs: s.legs.map(l => ({ ...l, lot: l.lot || 1 })) };
      S.bcode = code; renderBuilder(true); toast(`Loaded into the ${code} builder - change it and Save`);
    });
    on(".sg-copy", async () => { await api("POST", `/api/strategies/${id}/copy`); loadStrategies(); });
    on(".sg-del", async () => { if (await modal("Delete strategy?", `<p>${esc(s.name)} - this only removes it from this app, it does not cancel or close anything at ICICI.</p>`, "Delete")) { await api("DELETE", `/api/strategies/${id}`); loadStrategies(); } });
    $$("tr[data-n]", card).forEach(tr => {
      const n = +tr.dataset.n;
      const get = () => ({ order_type: tr.querySelector(".l-type")?.value, price: tr.querySelector(".l-price")?.value });
      const t = tr.querySelector(".l-type"); if (t) t.onchange = () => { tr.querySelector(".l-price").disabled = t.value === "market"; };
      const act = (sel, path, msg) => { const b = tr.querySelector(sel); if (b) b.onclick = () => busy(b, async () => {
        await api("POST", `/api/strategies/${id}/legs/${n}/${path}`, get()); toast(msg); loadStrategies(); }); };
      act(".l-mod", "modify", "Modify sent");
      act(".l-can", "cancel", "Cancel sent");
      act(".l-retry", "retry", "Leg sent again");
    });
  });
}
function legActions(l) {
  const cls = stClass(l.status);
  if (cls !== "open" && cls !== "dead") return "";
  const sel = `<select class="l-type"><option value="limit" ${l.order_type === "limit" ? "selected" : ""}>limit</option><option value="market" ${l.order_type === "market" ? "selected" : ""}>market</option></select>
    <input class="num l-price" type="number" step="0.05" value="${l.price || ""}" ${l.order_type === "market" ? "disabled" : ""}>`;
  return cls === "open" ? `<span class="leg-actions">${sel}<button class="tiny l-mod">Modify</button><button class="tiny ghost danger l-can">Cancel</button></span>`
                        : `<span class="leg-actions">${sel}<button class="tiny l-retry">Re-send</button></span>`;
}
$("#sg-refresh").onclick = e => loadStrategies(e.target);
$("#sg-stock").onchange = () => renderStrategies();
$("#st-strats").onclick = () => { S.sgStock = S.stock?.code || ""; showTab("strategies"); };

// ------------------------------------------------------------------ analysis (tcodes)
async function loadAnalysis(btn) {
  await busy(btn, async () => {
    const [codes, params] = await Promise.all([api("GET", "/api/tcodes"), api("GET", "/api/params")]);
    S.tcodes = codes; S.params = params;
    fillParamSelects();
    renderAnalysis();
    if (S.anOpen) { const code = S.anOpen; S.anOpen = null; await toggleDetail(code, true); }
  });
}
function opts(list, cur, blank = "-") {
  const vals = [...list];
  if (cur && !vals.includes(cur)) vals.push(cur);
  return `<option value="">${blank}</option>` + vals.map(v => `<option ${v === cur ? "selected" : ""}>${esc(v)}</option>`).join("");
}
function fillParamSelects() {
  const p = S.params;
  const keepS = $("#an-status").value, keepT = $("#an-type").value;
  $("#an-status").innerHTML = opts(p.tcode_status, keepS, "all");
  $("#an-type").innerHTML = opts(p.tcode_type, keepT, "all");
  const chips = (kind, el) => $(el).innerHTML = p[kind].map(v =>
    `<span class="chip">${esc(v)}<button title="remove" data-delparam="${kind}" data-v="${esc(v)}">×</button></span>`).join("");
  chips("tcode_type", "#pm-type"); chips("tcode_status", "#pm-status");
  $$("[data-delparam]").forEach(b => b.onclick = () => busy(b, async () => {
    S.params = await api("POST", "/api/params/delete", { kind: b.dataset.delparam, value: b.dataset.v }); fillParamSelects(); renderAnalysis(); }));
}
$$("[data-addparam]").forEach(b => b.onclick = () => busy(b, async () => {
  const inp = b.dataset.addparam === "tcode_type" ? $("#pm-type-new") : $("#pm-status-new");
  if (!inp.value.trim()) return;
  S.params = await api("POST", "/api/params", { kind: b.dataset.addparam, value: inp.value }); inp.value = ""; fillParamSelects(); renderAnalysis();
}));
function renderAnalysis() {
  const st = $("#an-status").value, ty = $("#an-type").value, f = $("#an-filter").value.trim().toUpperCase();
  const rows = (S.tcodes || []).filter(t => (!st || t.status === st) && (!ty || t.type === ty)
    && (!f || `${t.code} ${t.symbols} ${t.notes || ""} ${t.type || ""}`.toUpperCase().includes(f)));
  // sorting: click a header; click again to reverse. Empty values go last either way.
  const so = S.anSort || (S.anSort = store("anSort") || { key: "last", dir: -1 });
  const NUM = new Set(["trades", "open_legs", "buy_value", "sell_value", "realised", "unrealised", "charges", "net"]);
  rows.sort((a, b) => {
    const x = a[so.key], y = b[so.key];
    const ex = x === null || x === undefined || x === "", ey = y === null || y === undefined || y === "";
    if (ex || ey) return ex === ey ? 0 : ex ? 1 : -1;
    const c = NUM.has(so.key) ? x - y : String(x).localeCompare(String(y));
    return (c || String(a.code).localeCompare(String(b.code))) * so.dir;
  });
  const th = (key, label, cls = "") => `<th class="sortable ${cls} ${so.key === key ? "sorted" : ""}" data-sort="${key}"
      title="sort by ${label.replace(/&amp;/g, "&")}">${label}${so.key === key ? (so.dir > 0 ? " ▲" : " ▼") : ""}</th>`;
  const sum = k => rows.reduce((a, t) => a + (t[k] || 0), 0);
  $("#an-summary").innerHTML = [["Tcodes", fmt0(rows.length)], ["Realised", sum("realised")], ["Open P&L", sum("unrealised")],
    ["Charges", -sum("charges")], ["Net", sum("net")]].map(([k, v], i) =>
    `<div class="tile"><div class="k">${k}</div><div class="v ${i ? pn(v) : ""}">${i ? "₹ " + fmt0(v) : v}</div></div>`).join("");
  const p = S.params || { tcode_type: [], tcode_status: [] };
  $("#an-table").innerHTML = !rows.length ? `<tr><td class="empty">No tcodes yet. On the Trades tab, tick trades and press Assign tcode.</td></tr>` :
    `<tr>${th("code", "Tcode")}${th("type", "Type")}${th("status", "Status")}${th("symbols", "Symbols")}${th("trades", "Trades", "n")}
     ${th("open_legs", "Open legs", "n")}${th("first", "Start date")}${th("last", "End date")}
     ${th("buy_value", "Bought", "n")}${th("sell_value", "Sold", "n")}${th("realised", "Realised", "n")}${th("unrealised", "Open P&amp;L", "n")}
     ${th("charges", "Charges", "n")}${th("net", "Net", "n")}<th>Notes</th></tr>` +
    rows.map(t => `<tr data-code="${esc(t.code)}" class="${S.anExpanded === t.code ? "open-row" : ""}">
      <td class="tc-cell"><span class="tc an-open">${esc(t.code)}</span><button class="copy" title="copy ${esc(t.code)}" data-copy="${esc(t.code)}">⧉</button></td>
      <td><select class="in an-type">${opts(p.tcode_type, t.type)}</select></td>
      <td><select class="in an-st">${opts(p.tcode_status, t.status)}</select></td>
      <td>${esc(t.symbols)}</td><td class="n">${t.trades}</td>
      <td class="n">${t.open_legs || ""}${t.no_ltp ? '<span class="flag" title="an open leg has no price yet - refresh Open positions or fetch trades">no LTP</span>' : ""}</td>
      <td class="small nowrap" title="first trade in ${esc(t.code)}">${esc(t.first || "-")}</td>
      <td class="small nowrap" title="last trade in ${esc(t.code)}">${esc(t.last || "-")}</td>
      <td class="n">${fmt0(t.buy_value)}</td><td class="n">${fmt0(t.sell_value)}</td>
      <td class="n ${pn(t.realised)}">${fmt0(t.realised)}</td><td class="n ${pn(t.unrealised)}">${t.open_legs ? fmt0(t.unrealised) : "-"}</td>
      <td class="n">${fmt0(t.charges)}</td><td class="n ${pn(t.net)}"><b>${fmt0(t.net)}</b></td>
      <td><input class="in notes an-notes" value="${esc(t.notes || "")}" placeholder="notes (Enter saves)"></td></tr>
      ${S.anExpanded === t.code ? `<tr class="detail"><td colspan="15"><div id="an-detail">loading…</div></td></tr>` : ""}`).join("") +
    `<tr class="total"><td colspan="8">Total (${rows.length})</td><td class="n">${fmt0(sum("buy_value"))}</td><td class="n">${fmt0(sum("sell_value"))}</td>
      <td class="n ${pn(sum("realised"))}">${fmt0(sum("realised"))}</td><td class="n ${pn(sum("unrealised"))}">${fmt0(sum("unrealised"))}</td>
      <td class="n">${fmt0(sum("charges"))}</td><td class="n ${pn(sum("net"))}">${fmt0(sum("net"))}</td><td></td></tr>`;
  $$("#an-table th[data-sort]").forEach(h => h.onclick = () => {
    const k = h.dataset.sort;
    // first click: text A→Z, dates newest first, numbers biggest first; next click reverses
    S.anSort = { key: k, dir: so.key === k ? -so.dir : (["code", "type", "status", "symbols"].includes(k) ? 1 : -1) };
    store("anSort", S.anSort);
    renderAnalysis();
  });
  $$("#an-table tr[data-code]").forEach(tr => {
    const code = tr.dataset.code;
    const save = b => busy(b, async () => {
      await api("POST", "/api/tcodes", { code, type: tr.querySelector(".an-type").value, status: tr.querySelector(".an-st").value,
                                         notes: tr.querySelector(".an-notes").value });
      toast(`${code} saved`); await loadAnalysis();
    });
    tr.querySelector(".an-open").onclick = () => toggleDetail(code);
    tr.querySelector(".an-type").onchange = () => save(null);
    tr.querySelector(".an-st").onchange = () => save(null);
    const notes = tr.querySelector(".an-notes");
    notes.onchange = () => save(null);
    notes.onkeydown = e => { if (e.key === "Enter") notes.blur(); };
  });
  if (S.anExpanded && $("#an-detail")) renderDetail(S.anExpanded);
}
function wireDetailActions(code) {
  {
    const tr = $("#an-detail");
    tr.querySelector(".an-ren").onclick = async () => {
      if (!await modal(`Rename ${code}`, `<label>New code <input id="ren-to" value="${esc(code)}" class="w200"></label>`, "Rename")) return;
      const to = $("#ren-to")?.value || "";
      busy(null, async () => { await api("POST", "/api/tcodes", { code, new_code: to }); if (S.anExpanded === code) S.anExpanded = to; await loadAnalysis(); });
    };
    tr.querySelector(".an-del").onclick = async () => {
      if (!await modal(`Delete ${code}?`, `<p>The ${esc(code)} tag is removed from its trades. The trades themselves stay saved.</p>`, "Delete")) return;
      busy(null, async () => { await api("DELETE", `/api/tcodes/${encodeURIComponent(code)}`); S.anExpanded = null; await loadAnalysis(); });
    };
  }
}
async function toggleDetail(code, forceOpen = false) {
  S.anExpanded = (S.anExpanded === code && !forceOpen) ? null : code;
  renderAnalysis();
  const row = $(`#an-table tr[data-code="${CSS.escape(code)}"]`);
  if (row) row.scrollIntoView({ block: "nearest" });
}
async function renderDetail(code) {
  let d;
  try { d = await api("GET", `/api/tcodes/${encodeURIComponent(code)}`); }
  catch (e) { $("#an-detail").textContent = e.message; return; }
  if (S.anExpanded !== code || !$("#an-detail")) return;
  const legs = d.legs, tr = d.trades;
  $("#an-detail").innerHTML = `<div class="row gap" style="margin-top:0"><h3 style="margin:0">${esc(code)} - by instrument</h3>
      <span class="muted small">${esc(d.tcode.type || "no type")} · ${esc(d.tcode.status || "")}${d.tcode.created_at ? " · created " + esc(d.tcode.created_at) : ""}</span>
      <span class="grow"></span><button class="tiny ghost an-ren">Rename</button><button class="tiny ghost danger an-del">Delete tcode</button></div>
    <div class="scroll"><table class="grid"><tr><th>Instrument</th><th class="n">Bought</th><th class="n">Avg buy</th><th class="n">Sold</th><th class="n">Avg sell</th>
      <th class="n">Open qty</th><th class="n">LTP</th><th class="n">Realised</th><th class="n">Open P&amp;L</th><th class="n">Charges</th><th class="n">Net</th></tr>
      ${legs.map(l => `<tr><td><b>${esc(l.instrument)}</b>${l.expired && l.open_qty ? '<span class="flag">expired, still open</span>' : ""}</td>
        <td class="n">${fmt0(l.buy_qty)}</td><td class="n">${l.buy_qty ? fmt(l.avg_buy) : "-"}</td><td class="n">${fmt0(l.sell_qty)}</td><td class="n">${l.sell_qty ? fmt(l.avg_sell) : "-"}</td>
        <td class="n ${pn(l.open_qty)}">${l.open_qty ? fmt0(l.open_qty) : "-"}</td>
        <td class="n" title="${esc(l.ltp_at || "")}">${l.ltp !== null && l.ltp !== undefined ? fmt(l.ltp) : (l.open_qty ? '<span class="flag">none</span>' : "-")}</td>
        <td class="n ${pn(l.realised)}">${fmt(l.realised)}</td><td class="n ${pn(l.unrealised)}">${l.open_qty ? fmt(l.unrealised) : "-"}</td>
        <td class="n">${fmt(l.charges)}</td><td class="n ${pn(l.net)}"><b>${fmt(l.net)}</b></td></tr>`).join("")}
    </table></div>
    <h3 style="margin-top:12px">Trades (${tr.length})</h3>
    <div class="scroll"><table class="grid"><tr><th>Date</th><th>Instrument</th><th>Side</th><th class="n">Qty</th><th class="n">Price</th><th class="n">Value</th>
      <th class="n">Brokerage</th><th class="n">Taxes</th><th>Remark</th><th>Order id</th><th></th></tr>
      ${tr.map(t => `<tr><td>${esc(t.trade_date)}</td><td>${esc(t.instrument)}</td><td class="side-${t.action}">${t.action.toUpperCase()}</td>
        <td class="n">${fmt0(t.quantity)}</td><td class="n">${fmt(t.price)}</td><td class="n">${fmt(t.value)}</td><td class="n">${fmt(t.brokerage)}</td>
        <td class="n">${fmt(t.taxes)}</td><td class="rm-text">${esc(t.remark || "")}</td><td class="muted small">${esc(t.order_id)}</td>
        <td><button class="tiny ghost an-untag" data-seg="${t.segment}" data-oid="${esc(t.order_id)}">remove from tcode</button></td></tr>`).join("")}
    </table></div>`;
  wireDetailActions(code);
  $$("#an-detail .an-untag").forEach(b => b.onclick = () => busy(b, async () => {
    await api("POST", "/api/trades/tcode", { items: [{ segment: b.dataset.seg, order_id: b.dataset.oid }], tcode: "" }); await loadAnalysis(); }));
}
$("#an-refresh").onclick = e => loadAnalysis(e.target);
$("#an-status").onchange = renderAnalysis;
$("#an-type").onchange = renderAnalysis;
$("#an-filter").oninput = renderAnalysis;
$("#an-new").onclick = () => newTcodeDialog();
$("#an-lower").onclick = async e => {
  const upper = (S.tcodes || []).filter(t => t.code !== t.code.toLowerCase());
  if (!upper.length) { toast("All tcodes are already lower case"); return; }
  const list = upper.slice(0, 12).map(t => `<li>${esc(t.code)} → <b>${esc(t.code.toLowerCase())}</b></li>`).join("");
  if (!await modal(`Lower-case ${upper.length} tcode(s)?`, `<ul>${list}</ul>${upper.length > 12 ? `<p class="muted">… and ${upper.length - 12} more</p>` : ""}
      <p class="muted small">The trades tagged with them are updated too. Codes that differ only in capitals are merged into one.</p>`, "Convert")) return;
  await busy(e.target, async () => {
    const r = await api("POST", "/api/tcodes/lowercase");
    toast(`${r.renamed.length} renamed, ${r.merged.length} merged, ${r.trades_updated} trade tags updated`, false, 6000);
    await loadAnalysis(); await loadTcodeList();
    if (S.trades) await loadTrades(null, "db");
  });
};
$("#an-params-btn").onclick = () => { $("#an-params").hidden = !$("#an-params").hidden; };

// ------------------------------------------------------------------ timers
let tick = 0;
setInterval(async () => {
  tick += 5;
  if (!S.status?.connected) return;
  if ($("#sg-auto").checked && !$("#tab-strategies").hidden) {
    const open = S.strategies.filter(s => s.placed && s.legs.some(l => isOpen(l.status) && !String(l.order_id || "").startsWith("DRY")));
    if (open.length) { try { for (const s of open) await api("GET", `/api/strategies/${s.id}/status`); await loadStrategies(); } catch (e) { /* shown on next manual refresh */ } }
  }
  if (tick % 15 === 0 && $("#pos-auto").checked && !$("#tab-positions").hidden) loadPositions();
  if (tick % 10 === 0 && $("#or-auto").checked && !$("#tab-orders").hidden) loadOrders();
  if (tick % 30 === 0) refreshStatus();
}, 5000);

// ------------------------------------------------------------------ start
(async function init() {
  const today = new Date(), wk = new Date(Date.now() - 7 * 864e5);
  $("#tr-from").value = isoDay(wk); $("#tr-to").value = isoDay(today);
  $("#or-from").value = isoDay(today); $("#or-to").value = isoDay(today);
  renderRecent();
  const legacy = store("builders");                               // drafts saved before accounts existed -> ic-rax
  if (legacy && !store("builders.ic-rax")) store("builders.ic-rax", legacy);
  if (legacy) localStorage.removeItem("builders");
  const old = store("builder");                                   // earlier single draft
  if (old?.legs?.length) { const d = store("builders.ic-rax") || {}, c = old.underlying || old.legs[0].code; if (!d[c]) d[c] = { ...old, underlying: c }; store("builders.ic-rax", d); store("builder", null); }
  setBuilderMin(!!store("bdMin"));
  await loadConfig().catch(e => toast(e.message, true));
  await refreshStatus();                                          // opens the account's data (drafts, tab) via accountChanged
  if (!S.status?.connected) $("#conn-form").hidden = false;
  showTab(store("tab") || "positions");
  loadStrategies();
})();
