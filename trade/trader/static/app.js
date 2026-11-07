/* Trader - front end */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const S = { which: "active", trades: [], dealer: null, control: {}, lastEvent: 0, events: [], open: null, defDirty: false };

async function api(method, url, body) {
  const opt = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined) opt.body = JSON.stringify(body);
  let r, j;
  try { r = await fetch(url, opt); j = await r.json(); } catch (e) { throw new Error(`cannot reach the trader app (${e.message})`); }
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
function toast(msg, err = false, ms = 4000) {
  const t = document.createElement("div"); t.className = "toast" + (err ? " err" : ""); t.textContent = msg;
  $("#toasts").appendChild(t); setTimeout(() => t.remove(), err ? ms * 2 : ms);
}
async function busy(btn, fn) {
  if (btn) btn.classList.add("spin");
  try { return await fn(); } catch (e) { toast(e.message, true); } finally { if (btn) btn.classList.remove("spin"); }
}
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n, d = 0) => (n === null || n === undefined || isNaN(n)) ? "-" : Number(n).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
const pn = n => n > 0 ? "pos" : n < 0 ? "neg" : "";
function modal(title, html, yes = "OK") {
  return new Promise(res => {
    $("#modal-title").textContent = title; $("#modal-body").innerHTML = html; $("#modal-yes").textContent = yes; $("#modal").hidden = false;
    const close = v => { $("#modal").hidden = true; res(v); };
    $("#modal-yes").onclick = () => close(true); $("#modal-no").onclick = () => close(false);
  });
}

// ------------------------------------------------------------------ dealer
async function refreshStatus() {
  let d;
  try { d = await api("GET", "/api/status"); } catch { return; }
  S.dealer = d.dealer; S.control = d.control || {};
  renderBreeze(d.breeze, d.dealer);
  const st = d.dealer, paused = S.control.pause === "1";
  const pill = $("#dealer-pill");
  if (st && st.running) {
    pill.className = "pill " + (paused ? "paused" : st.mode === "live" ? "live" : "on");
    pill.textContent = `Dealer ${paused ? "PAUSED" : "running"} · ${st.mode}${st.mode === "live" ? " (REAL ORDERS)" : ""} · beat ${st.beat_age}s ago`;
  } else {
    pill.className = "pill off";
    pill.textContent = st ? `Dealer stopped${st.beat_at ? " · last beat " + st.beat_at : ""}` : "Dealer never started";
  }
  const b = (st && st.brokers) || {};
  const tiles = st ? [["State", st.running ? (paused ? "paused" : "running") : "stopped"], ["Mode", st.mode], ["Phase", st.phase],
    ["Last beat", st.beat_at ? `${st.beat_at.slice(11)} (${st.beat_age}s)` : "-"], ["Cycle", fmt(st.cycle)], ["Every", `${st.interval_s || "-"}s`],
    ["ICICI", b.ic || "-"], ["Dhan", b.dhan || "-"], ["Process", st.pid ? `pid ${st.pid} on ${st.host}` : "-"]] : [["State", "never started"]];
  $("#d-tiles").innerHTML = tiles.map(([k, v]) => `<div class="tile"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`).join("");
  $("#d-msg").textContent = st ? `${st.message || ""}  ·  database ${d.db}` : `database ${d.db} - start the dealer to begin`;
  const running = !!(st && st.running);
  $("#d-start").disabled = running; $("#d-stop").disabled = !running;
  $("#d-pause").textContent = paused ? "Resume" : "Pause";
  if (running && document.activeElement !== $("#d-interval")) $("#d-interval").value = st.interval_s || 10;
}
function renderBreeze(bz, st) {
  if (!bz) return;
  const dealerSays = st && st.brokers ? st.brokers.ic : "";
  const ok = /^connected/.test(dealerSays || "");
  let html;
  if (!bz.ok) html = `<span class="bad">${esc(bz.error || "broker library not available")}</span>`;
  else {
    html = `<b>${esc(bz.profile)}</b>${bz.name ? ` <span class="muted">${esc(bz.name)}</span>` : ""} · ` +
      (bz.logged_in ? `<span class="good">logged in ${esc(bz.login_time.slice(0, 5))}</span> ${esc(bz.client_code)} token ${esc(bz.token)}`
        : `<span class="bad">not logged in today</span>${bz.last_login ? ` (last ${esc(bz.last_login)})` : ""}`) +
      (!bz.keys_ok ? ` · <span class="bad">api key / secret missing in libs\\.env</span>` : "") +
      (bz.allow_trading ? "" : ` · <span class="bad">trading off in broker.config</span>`);
  }
  $("#bz-now").innerHTML = html + (st && st.running ? ` · dealer: <span class="${ok ? "good" : "bad"}">${esc(dealerSays || "?")}</span>` : "");
  $("#bz-now").title = "rcstock\\libs: profile from broker.config (IC_PROFILE in trade\\.env), today's login from broker_session.json";
  const a = $("#bz-login"); a.hidden = !bz.login_url; a.href = bz.login_url || "#";
  // logged in today through libs (login.bat or here): no token needed - hide the box, keep a small "new token" link
  const ask = !bz.ok || !bz.logged_in || S.bzNew;
  $("#bz-box").hidden = !ask;
  $("#bz-new").hidden = ask;
}
$("#bz-new").onclick = e => { e.preventDefault(); S.bzNew = true; $("#bz-box").hidden = false; $("#bz-new").hidden = true; $("#bz-token").focus(); };
$("#bz-send").onclick = e => busy(e.target, async () => {
  toast("Checking the token with ICICI…");
  const bz = await api("POST", "/api/breeze_token", { token: $("#bz-token").value });
  $("#bz-token").value = "";
  S.bzNew = false;
  toast(`${bz.profile}: ${bz.message || "logged in"} - saved for today, the dealer picks it up in a few seconds`, false, 7000);
  refreshStatus();
});
$("#bz-token").onkeydown = e => { if (e.key === "Enter") $("#bz-send").click(); };
$("#d-start").onclick = e => startDealer(e.target, false);
$("#d-once").onclick = e => {
  if (S.dealer && S.dealer.running) return busy(e.target, async () => { await api("POST", "/api/dealer/wake"); toast("Dealer woken - it runs a cycle now"); });
  return startDealer(e.target, true);
};
async function startDealer(btn, once) {
  const mode = $("#d-mode").value, interval = +$("#d-interval").value || 10;
  let confirm = "";
  if (mode === "live") {
    const yes = await modal("Start a LIVE dealer?", `<div class="live">Commands will place REAL orders on ICICI / Dhan.</div>
      <p>Type <b>LIVE</b> to confirm:</p><input id="live-confirm" autocomplete="off">`, "Start live");
    if (!yes) return;
    confirm = ($("#live-confirm").value || "").trim();
  }
  await busy(btn, async () => {
    const r = await api("POST", "/api/dealer/start", { mode, interval, once, confirm });
    toast(`Dealer started (${r.mode}${once ? ", one cycle" : ""}, pid ${r.pid}) - it opens in its own window`);
    setTimeout(refreshStatus, 2500);
  });
}
$("#d-stop").onclick = e => busy(e.target, async () => { await api("POST", "/api/dealer/stop"); toast("Stop sent - the dealer finishes its cycle and stops"); });
$("#d-pause").onclick = e => busy(e.target, async () => {
  const on = S.control.pause !== "1";
  await api("POST", "/api/dealer/pause", { on }); toast(on ? "Paused: no new commands are picked up (exits still run)" : "Resumed"); refreshStatus();
});
$("#d-interval").onchange = e => busy(null, async () => { await api("POST", "/api/dealer/interval", { seconds: +e.target.value }); toast(`Interval ${e.target.value}s`); });

// ------------------------------------------------------------------ new trades
// ------------------------------------------------------------------ help
const EXAMPLES = [
  ["Cash, by amount, at market, on Dhan", "tcs1 - buy-tcs cash amt-50000 price-0 ac-dhan"],
  ["Cash, fixed quantity, limit price, intraday (squared off 15:15)", "infy1 - buy-infy cash qty-20 price-1450 close-eod ac-ic"],
  ["Future with a stop-loss and target in rupees", "nf1 - buy-nifty 29-dec-26 fut lot-1 price-0 sl-5000 tgt-8000 ac-ic"],
  ["Stock option straddle (buy call + put)", "tcs2 - buy-tcs 23-Nov-26-2400-call price-0 and buy-tcs 23-Nov-26-2400-put price-0 ac-ic"],
  ["Index option straddle, 'at price-0' style", "nifty1 - buy-nifty 29-dec-26 21000-put at price-0 and buy-nifty 29-dec-26 21000-call at price-0 ac-ic"],
  ["Iron fly, stop-loss and target as % of entry value", "fly1 - sell-nifty 29-dec-26 25000ce and sell-nifty 29-dec-26 25000pe and buy-nifty 29-dec-26 25400ce and buy-nifty 29-dec-26 24600pe sl-40% tgt-30% ac-ic"],
  ["Monthly expiry by month only, 2 lots, intraday", "bn1 - sell-banknifty dec-26 52000-put lot-2 @0 close-eod ac-ic"],
  ["Option sized by rupees (whole lots worked out at verify)", "rel1 - buy-reliance 29-dec-26 1500-call amt-20000 price-0 ac-ic"],
];
function openHelp(tab = "write") {
  $("#helpdrawer").hidden = false;
  $$("#help-tabs button").forEach(b => b.classList.toggle("on", b.dataset.ht === tab));
  $$("#helpdrawer [data-hp]").forEach(sec => { sec.hidden = sec.dataset.hp !== tab; });
  $("#helpdrawer .drawer-body").scrollTop = 0;
}
function closeHelp() { $("#helpdrawer").hidden = true; }
$("#ex-table").innerHTML = `<tr><th>What it is</th><th>Line</th><th></th></tr>` + EXAMPLES.map(([what, line], i) =>
  `<tr><td class="small">${esc(what)}</td><td><code>${esc(line)}</code></td><td><button class="tiny primary" data-ex="${i}">Use</button></td></tr>`).join("");
$$("#ex-table [data-ex]").forEach(b => b.onclick = () => {
  const ta = $("#new-text"), line = EXAMPLES[+b.dataset.ex][1];
  ta.value = (ta.value.trim() ? ta.value.replace(/\s+$/, "") + "\n" : "") + line;
  closeHelp(); ta.focus(); ta.scrollIntoView({ block: "center" });
  $("#new-preview").click();
  toast("Example added - change the tcode / numbers, then Create");
});
$$("[data-help]").forEach(b => b.onclick = () => openHelp(b.dataset.help));
$$("#help-tabs button").forEach(b => b.onclick = () => openHelp(b.dataset.ht));
$("#help-close").onclick = closeHelp;
document.addEventListener("keydown", e => {
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "");
  if (e.key === "?" && !typing) { openHelp(); e.preventDefault(); }
  if (e.key === "Escape" && !$("#helpdrawer").hidden) closeHelp();
});
$("#new-preview").onclick = e => busy(e.target, async () => renderPreview(await api("POST", "/api/parse", { text: $("#new-text").value })));
$("#new-create").onclick = e => busy(e.target, async () => {
  const pre = await api("POST", "/api/parse", { text: $("#new-text").value });
  renderPreview(pre);
  const good = pre.filter(x => !x.error && !x.exists);
  if (!good.length) { toast("Nothing to create - fix the lines in red", true); return; }
  const res = await api("POST", "/api/trades", { text: good.map(x => x.text).join("\n") });
  const made = res.filter(x => x.ok);
  toast(`Created ${made.map(x => x.tcode).join(", ")}`);
  const keep = pre.filter(x => x.error || x.exists).map(x => x.text);   // leave only the lines that were not created
  $("#new-text").value = keep.join("\n");
  renderPreview(pre.filter(x => x.error || x.exists));
  if (!keep.length) $("#new-result").innerHTML = "";
  loadTrades();
});
function renderPreview(items) {
  if (!items.length) { $("#new-result").innerHTML = `<p class="muted">Type one trade per line.</p>`; return; }
  $("#new-result").innerHTML = `<div class="prev"><table class="grid"><tr><th>Line</th><th>Tcode</th><th>What the dealer will do</th><th></th></tr>` +
    items.map(x => `<tr><td>${x.line}</td><td><b>${esc(x.tcode || "?")}</b></td><td>
      ${x.error ? `<div class="err">${esc(x.error)}</div>` : x.exists ? `<div class="err">${esc(x.tcode)} already exists - edit its JSON instead</div>` : esc(x.summary)}
      ${(x.definition?.warnings || []).map(w => `<div class="warn">⚠ ${esc(w)}</div>`).join("")}
      ${x.definition ? `<details><summary>JSON</summary><pre>${esc(JSON.stringify(x.definition, null, 2))}</pre></details>` : ""}</td>
      <td>${x.error || x.exists ? "✗" : "✓"}</td></tr>`).join("") + `</table></div>`;
}

// ------------------------------------------------------------------ trades table
$$("#which button").forEach(b => b.onclick = () => { S.which = b.dataset.w; $$("#which button").forEach(x => x.classList.toggle("on", x === b)); loadTrades(); });
async function loadTrades() {
  try { S.trades = await api("GET", `/api/trades?which=${S.which}`); } catch { return; }
  renderTrades();
}
const CMD_LABEL = { verify: "Verify", enter: "Enter", stop: "Stop", exit: "Exit", new: "Cancel" };
const CMD_TIP = { new: "cancel the pending command",
  stop: "stop the entry: cancel the orders still working, keep what has filled (nothing filled: back to verified)",
  exit: "close every open leg" };
function actionButtons(t) {
  // "new" (= do nothing) is only offered to cancel a command the dealer has not picked up yet
  return t.allowed.filter(c => c !== "new" || t.command_status === "pending").map(c => `<button class="tiny cmd-${c}" data-cmd="${c}" data-code="${esc(t.tcode)}"
      title="${CMD_TIP[c] || c}">${c === "exit" && t.state === "entering" ? "Stop &amp; close" : CMD_LABEL[c]}</button>`).join("");
}
function renderTrades() {
  const rows = S.trades;
  $("#tr-table").innerHTML = !rows.length ? `<tr><td class="muted">No ${S.which === "all" ? "" : S.which} trades.</td></tr>` :
    `<tr><th>Tcode</th><th>Trade</th><th>Ac</th><th>State</th><th>Command</th><th class="n">P&amp;L</th><th>Dealer says</th><th>Updated</th><th>Actions</th></tr>` +
    rows.map(t => `<tr>
      <td class="nw"><span class="code" data-open="${esc(t.tcode)}">${esc(t.tcode)}</span></td>
      <td><div class="sumtxt">${esc(t.summary)}</div><div class="muted small">${esc(t.description)}</div></td>
      <td>${esc(t.account)}</td>
      <td><span class="st ${t.state}">${t.state.replace("_", " ")}</span>${t.mode ? ` <span class="src">${t.mode}</span>` : ""}</td>
      <td class="nw">${esc(t.command)} <span class="st ${t.command_status}">${t.command_status}</span></td>
      <td class="n ${pn(t.pnl)}">${t.pnl === null ? "-" : "₹ " + fmt(t.pnl)}</td>
      <td class="msg">${esc(t.message || "")}</td>
      <td class="small nw">${esc((t.updated_at || "").slice(5, 16))}</td>
      <td><div class="acts">${actionButtons(t)}<button class="tiny ghost" data-open="${esc(t.tcode)}">JSON</button>
        ${t.deletable ? `<button class="tiny ghost danger" data-del="${esc(t.tcode)}">Delete</button>` : ""}</div></td></tr>`).join("");
  wireActions($("#tr-table"));
}
function wireActions(root) {
  $$("[data-cmd]", root).forEach(b => b.onclick = () => sendCommand(b, b.dataset.code, b.dataset.cmd));
  $$("[data-open]", root).forEach(b => b.onclick = () => openTrade(b.dataset.open));
  $$("[data-del]", root).forEach(b => b.onclick = async () => {
    if (!await modal(`Delete ${b.dataset.del}?`, "<p>The trade, its JSON and command are removed. Its events stay in the activity log.</p>", "Delete")) return;
    busy(b, async () => { await api("DELETE", `/api/trades/${encodeURIComponent(b.dataset.del)}`); toast(`${b.dataset.del} deleted`); closeDrawer(); loadTrades(); });
  });
}
async function sendCommand(btn, code, cmd) {
  const t = S.trades.find(x => x.tcode === code) || S.open;
  const d = S.dealer, live = d && d.running && d.mode === "live";
  if (cmd === "enter" || cmd === "exit" || cmd === "stop") {
    const what = cmd === "enter" ? `place the orders for <b>${esc(code)}</b>`
      : cmd === "stop" ? `cancel the orders of <b>${esc(code)}</b> that are still working. Legs already filled are kept: the trade
          is then <i>in position</i> with just those, and Exit closes them. If nothing filled it goes back to verified`
      : t && t.state === "entering" ? `stop the entry of <b>${esc(code)}</b> and close whatever has filled already`
      : `close every open leg of <b>${esc(code)}</b>`;
    const dealerNote = !d || !d.running ? `<p class="muted">The dealer is not running - the command waits until you start it.</p>`
      : live ? `<div class="live">The dealer is LIVE - these are real orders.</div>` : `<p class="muted">The dealer runs in ${esc(d.mode)} mode - no real orders.</p>`;
    if (!await modal(`${CMD_LABEL[cmd]} ${code}?`, `<p>The dealer will ${what}.</p>${t ? `<p class="small">${esc(t.summary || "")}</p>` : ""}${dealerNote}`, CMD_LABEL[cmd])) return;
  }
  await busy(btn, async () => {
    await api("POST", `/api/trades/${encodeURIComponent(code)}/command`, { command: cmd });
    toast(cmd === "new" ? `${code}: pending command cancelled` : `${code}: ${cmd} sent to the dealer`);
    if (cmd !== "new") api("POST", "/api/dealer/wake").catch(() => {});
    await loadTrades();
    if (S.open && S.open.tcode === code) openTrade(code, true);
  });
}

// ------------------------------------------------------------------ trade drawer
async function openTrade(code, keepEdit = false) {
  let t;
  try { t = await api("GET", `/api/trades/${encodeURIComponent(code)}`); } catch (e) { toast(e.message, true); return; }
  const fresh = !S.open || S.open.tcode !== code;
  S.open = t;
  $("#drawer").hidden = false;
  $("#dr-code").textContent = t.tcode;
  $("#dr-state").innerHTML = `<span class="st ${t.state}">${t.state.replace("_", " ")}</span> <span class="muted small">command ${esc(t.command)}</span>
    <span class="st ${t.command_status}">${t.command_status}</span>${t.mode ? ` <span class="src">${t.mode}</span>` : ""}`;
  $("#dr-actions").innerHTML = actionButtons(t) + (t.deletable ? `<button class="tiny ghost danger" data-del="${esc(t.tcode)}">Delete</button>` : "");
  wireActions($("#dr-actions"));
  $("#dr-desc").textContent = `You typed: ${t.description}`;
  $("#dr-msg").innerHTML = `<b>Dealer:</b> ${esc(t.message || "-")}${t.pnl !== null ? ` · P&amp;L <span class="${pn(t.pnl)}">₹ ${fmt(t.pnl)}</span>` : ""}`;
  $("#dr-rev").textContent = `revision ${t.def_rev}`;
  const ta = $("#dr-def");
  if (fresh || !S.defDirty) {                      // never overwrite what you are typing
    ta.value = JSON.stringify(t.definition, null, 2);
    S.defDirty = false;
  }
  ta.disabled = !t.editable;
  $("#dr-save").disabled = !t.editable;
  $("#dr-def-note").textContent = t.editable ? "Edit and Save - the trade goes back to draft and must be verified again."
    : t.state === "in_position" || t.state === "entering" || t.state === "exiting" ? "Locked: the trade is in the market - only Exit is possible."
    : t.command_status === "pending" || t.command_status === "working" ? "Locked while the dealer works on a command."
    : "Locked.";
  $("#dr-exec").textContent = t.execution ? JSON.stringify(t.execution, null, 2) : "(nothing yet - the dealer writes here after Verify / Enter / Exit)";
  $("#dr-events").innerHTML = `<tr><th>Time</th><th>From</th><th>Kind</th><th>What happened</th></tr>` + t.events.map(e =>
    `<tr class="k-${e.kind}"><td class="small nw">${esc(e.at.slice(5, 19))}</td><td><span class="src ${e.source}">${e.source}</span></td>
     <td class="small">${esc(e.kind)}</td><td class="small">${esc(e.message)}</td></tr>`).join("");
}
function closeDrawer() { $("#drawer").hidden = true; S.open = null; S.defDirty = false; }
$("#dr-close").onclick = closeDrawer;
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("#drawer").hidden && $("#modal").hidden) closeDrawer(); });
$("#dr-def").oninput = () => { S.defDirty = true; };
$("#dr-format").onclick = () => { try { $("#dr-def").value = JSON.stringify(JSON.parse($("#dr-def").value), null, 2); } catch (e) { toast("Not valid JSON: " + e.message, true); } };
$("#dr-save").onclick = e => busy(e.target, async () => {
  const t = S.open;
  const r = await api("POST", `/api/trades/${encodeURIComponent(t.tcode)}/definition`, { definition: $("#dr-def").value, rev: t.def_rev });
  S.defDirty = false;
  toast(`${t.tcode}: JSON saved (revision ${r.def_rev}) - verify again`);
  await openTrade(t.tcode); loadTrades();
});

// ------------------------------------------------------------------ activity
async function loadEvents() {
  let ev;
  try { ev = await api("GET", `/api/events?after=${S.lastEvent}`); } catch { return; }
  if (ev.length) {
    S.lastEvent = Math.max(S.lastEvent, ...ev.map(e => e.id));
    S.events = [...ev, ...S.events].slice(0, 300);
  }
  const rows = S.events.filter(e => !$("#act-dealer").checked || e.source === "dealer");
  $("#act-table").innerHTML = `<tr><th>Time</th><th>From</th><th>Tcode</th><th>Kind</th><th>What happened</th></tr>` + rows.map(e =>
    `<tr class="k-${e.kind}"><td class="small nw">${esc(e.at.slice(5, 19))}</td><td><span class="src ${e.source}">${e.source}</span></td>
     <td>${e.tcode ? `<span class="code" data-open="${esc(e.tcode)}">${esc(e.tcode)}</span>` : ""}</td><td class="small">${esc(e.kind)}</td>
     <td class="small">${esc(e.message)}</td></tr>`).join("");
  $$("#act-table [data-open]").forEach(b => b.onclick = () => openTrade(b.dataset.open));
}
$("#act-dealer").onchange = loadEvents;

// ------------------------------------------------------------------ broker positions
S.pos = null;
async function loadPositions() {
  try { S.pos = await api("GET", "/api/positions"); } catch { return; }
  renderPositions();
}
const posAge = snap => (snap && snap.age_s !== undefined && snap.age_s < 1e8) ? snap.age_s : null;
function renderPositions() {
  const P = S.pos; if (!P) return;
  const live = P.dealer && P.dealer.running && P.dealer.mode === "live";
  $("#pos-note").innerHTML = live ? `<span class="live-tag">LIVE dealer - Close places real orders</span>`
    : `<span class="muted">Close needs a LIVE dealer (now: ${P.dealer && P.dealer.running ? esc(P.dealer.mode) : "stopped"}). The list is read by any paper or live dealer.</span>`;
  const block = (name, snap) => {
    const age = posAge(snap);
    const head = `<div class="sub-head"><h3>${name}</h3><span class="muted small">${!snap ? "not read yet - start a dealer"
      : `read ${snap.at.slice(11)}${age !== null ? ` (${age < 90 ? age + "s" : Math.round(age / 60) + " min"} ago)` : ""}`}</span>
      ${snap && !snap.ok ? `<span class="bad small">${esc(snap.error)}</span>` : ""}</div>`;
    const rows = (snap && snap.rows) || [];
    if (!rows.length) return head + (snap && snap.ok ? `<p class="muted small">No open positions or holdings.</p>` : "");
    const tot = rows.reduce((a, r) => a + (r.pnl || 0), 0);
    return head + `<table class="grid"><tr><th>Instrument</th><th>Type</th><th>Side</th><th class="n">Qty</th><th class="n">Avg</th>
      <th class="n">LTP</th><th class="n">P&amp;L</th><th></th></tr>` + rows.map(r => {
        const c = P.closing[r.id];
        const act = c ? `<span class="st working">closing</span> <span class="code" data-open="${esc(c.tcode)}">${esc(c.tcode)}</span>`
          : `<button class="tiny cmd-exit" data-close="${esc(r.id)}" ${live ? "" : "disabled title='start a LIVE dealer to close'"}>Close</button>`;
        return `<tr><td class="nw"><b>${esc(r.label)}</b></td><td class="small">${esc(r.kind)} · ${esc(r.product || "")}</td>
          <td class="${r.side === "long" ? "pos" : "neg"}">${r.side}</td><td class="n">${fmt(r.qty)}</td><td class="n">${fmt(r.avg, 2)}</td>
          <td class="n">${r.ltp ? fmt(r.ltp, 2) : "-"}</td><td class="n ${pn(r.pnl)}">${r.pnl === null || r.pnl === undefined ? "-" : "₹ " + fmt(r.pnl)}</td>
          <td class="nw">${act}</td></tr>`;
      }).join("") + `<tr><td colspan="6" class="muted small">${rows.length} line(s)</td><td class="n ${pn(tot)}"><b>₹ ${fmt(tot)}</b></td><td></td></tr></table>`;
  };
  $("#pos-body").innerHTML = block("ICICI Direct", P.icici) + block("Dhan", P.dhan);
  $$("#pos-body [data-open]").forEach(b => b.onclick = () => openTrade(b.dataset.open));
  $$("#pos-body [data-close]").forEach(b => b.onclick = () => closePosition(b, b.dataset.close));
}
async function closePosition(btn, id) {
  const P = S.pos, snap = id.startsWith("ic|") ? P.icici : P.dhan;
  const r = ((snap && snap.rows) || []).find(x => x.id === id); if (!r) return;
  const side = r.side === "long" ? "SELL" : "BUY", broker = id.startsWith("ic|") ? "ICICI Direct" : "Dhan";
  const yes = await modal(`Close ${r.label}?`, `<div class="live">REAL order on ${broker}: ${side} ${fmt(r.qty)} ${esc(r.label)} (${esc(r.product)})</div>
    <p>Sent at market: a limit ${"0.5%"} through the LTP, re-priced every 30 s if not filled (up to 4 tries). It shows up in Trades as a
    closing trade and ends <i>closed</i>.</p>
    <label class="inline">Quantity to close <input id="close-qty" type="number" min="1" max="${r.qty}" value="${r.qty}" class="w60" style="width:90px"></label>
    <span class="muted small"> of ${fmt(r.qty)}</span>`, `${side} ${r.qty}`);
  if (!yes) return;
  const qty = +($("#close-qty").value || r.qty);
  await busy(btn, async () => {
    const res = await api("POST", "/api/positions/close", { id, qty });
    toast(`${res.tcode}: ${res.description} - sent to the dealer`, false, 6000);
    await Promise.all([loadPositions(), loadTrades()]);
  });
}
$("#pos-refresh").onclick = e => busy(e.target, async () => {
  await api("POST", "/api/positions/refresh");
  toast("Asked the dealer to read the positions now");
  setTimeout(loadPositions, 4000);
});

// ------------------------------------------------------------------ loop
let tickN = 0;
async function tick() {
  tickN++;
  await Promise.all([refreshStatus(), loadTrades(), loadEvents(), tickN % 2 === 1 ? loadPositions() : null]);
  if (S.open) openTrade(S.open.tcode, true);
}
tick();
setInterval(tick, 3000);
