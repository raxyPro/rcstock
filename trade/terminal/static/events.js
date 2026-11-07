/* Breeze Terminal - Events tab: the event bot (trade\eventbot). Rules = symbol -> condition -> trade, with SL / target.
 * The bot runs as its own process; this tab edits its settings and rules and starts / stops it (shared eventbot.db).
 * Uses helpers from app.js: $, $$, api, busy, toast, esc, fmt, fmt0, pn, modal.
 */
"use strict";

const EV = { data: null, timer: null };
const OPS = { cross_above: "crosses above", cross_below: "crosses below", above: "is above", below: "is below" };

async function loadEvents(quiet) {
  let d;
  try { d = await api("GET", "/api/bot"); } catch (e) { if (!quiet) toast(e.message, true); return; }
  EV.data = d;
  renderEvents();
}

function renderEvents() {
  const d = EV.data; if (!d) return;
  const st = d.status, set = d.settings, killed = st.killed_day === isoDay(new Date()) || /KILLED/.test(st.message || "");
  const pill = $("#ev-pill");
  pill.className = "pill " + (st.alive ? (st.mode === "live" ? "live-pill" : "on") : "off");
  pill.textContent = st.alive ? `Bot running · ${st.mode === "live" ? "LIVE (real orders)" : "paper"}${st.demo === "1" ? " · demo" : ""} · ${st.message || ""}`
                              : `Bot stopped${st.stopped_at ? " · " + st.stopped_at.slice(11, 16) : ""}${st.message && st.message !== "stopped" ? " · " + st.message : ""}`;
  $("#ev-start").disabled = !!st.alive; $("#ev-stop").disabled = !st.alive; $("#ev-wake").disabled = !st.alive;
  $("#ev-unkill").hidden = !killed;
  const tot = (d.day.real || 0) + (d.day.open || 0);
  $("#ev-pl").innerHTML = `Day P&L <b class="${pn(tot)}">₹ ${fmt(tot)}</b> <span class="muted small">booked ₹ ${fmt(d.day.real)} · open ₹ ${fmt(d.day.open)}</span>`;
  for (const k of ["check_min", "sltp_sec", "max_long", "max_short", "kill_profit", "kill_loss", "eod_time"]) {
    const el = $(`#ev-set [name=${k}]`); if (el && document.activeElement !== el && !el.dataset.dirty) el.value = set[k] ?? "";
  }
  // rules
  $("#ev-rules").innerHTML = !d.rules.length ? `<tr><td class="empty">No rules yet - press “+ Add rule”.</td></tr>` :
    `<tr><th>#</th><th>On</th><th>Symbol</th><th>Condition</th><th>Trade</th><th>SL / Target</th><th>Exit</th><th>State</th><th>Last check</th><th></th></tr>` +
    d.rules.map(r => {
      const u = (v, unit) => v ? `${v}${unit === "pct" ? "%" : " pts"}` : "-";
      const state = !r.enabled ? `<span class="st">off</span>` : r.state === "fired" ? `<span class="st fired">fired ${esc((r.fired_at || "").slice(11, 16))}</span>` : `<span class="st armed">armed</span>`;
      return `<tr data-id="${r.id}"><td>${r.id}</td>
        <td><input type="checkbox" class="ev-on" ${r.enabled ? "checked" : ""} title="rule on / off"></td>
        <td><b>${esc(r.sym)}</b>${r.note ? `<div class="muted small">${esc(r.note)}</div>` : ""}</td><td>${esc(r.cond_text)}</td><td>${esc(r.trade_text)}</td>
        <td class="small">SL ${u(r.sl, r.sl_unit)} · T ${u(r.tgt, r.tgt_unit)}<div class="muted">on ${r.sltp_on === "underlying" ? "underlying" : "the traded price"}</div></td>
        <td class="small">${r.carry === "carry" ? "carry" : "intraday"}</td><td>${state}</td>
        <td class="small muted" title="${esc(r.last_info || "")}">${esc((r.last_check || "").slice(11, 16))} ${esc((r.last_info || "").slice(0, 40))}</td>
        <td class="nowrap">${r.state === "fired" ? `<button class="tiny ev-arm" title="watch again">re-arm</button> ` : ""}<button class="ghost tiny ev-edit">edit</button> <button class="ghost tiny danger ev-del">✕</button></td></tr>`;
    }).join("");
  $$("#ev-rules tr[data-id]").forEach(tr => {
    const id = +tr.dataset.id, r = d.rules.find(x => x.id === id);
    tr.querySelector(".ev-on").onchange = e => busy(null, async () => { await api("POST", `/api/bot/rule/${id}/${e.target.checked ? "on" : "off"}`); loadEvents(); });
    tr.querySelector(".ev-edit").onclick = () => ruleDialog(r);
    tr.querySelector(".ev-del").onclick = () => busy(null, async () => {
      if (!await modal("Delete rule?", `Rule ${id}: <b>${esc(r.sym)}</b> ${esc(r.cond_text)} → ${esc(r.trade_text)}`, "Delete")) return;
      await api("POST", `/api/bot/rule/${id}/delete`); loadEvents();
    });
    const a = tr.querySelector(".ev-arm"); if (a) a.onclick = () => busy(a, async () => { await api("POST", `/api/bot/rule/${id}/arm`); toast(`Rule ${id} armed again`); loadEvents(); });
  });
  // trades
  $("#ev-trades").innerHTML = !d.trades.length ? `<tr><td class="empty">No bot trades today.</td></tr>` :
    `<tr><th>Opened</th><th>Rule</th><th>Instrument</th><th>Side</th><th class="n">Qty</th><th class="n">Entry</th><th class="n">Last</th><th class="n">SL</th><th class="n">Target</th><th class="n">P&amp;L</th><th>Status</th><th></th></tr>` +
    d.trades.map(t => `<tr><td class="small">${esc((t.opened_at || "").slice(11, 16))}${t.mode === "live" ? "" : ` <span class="st">paper</span>`}</td><td>${t.rule_id ?? ""}</td>
      <td><b>${esc(t.label)}</b></td><td><span class="${t.side === "buy" ? "pos" : "neg"}">${t.side.toUpperCase()}</span> <span class="muted small">${t.direction}</span></td>
      <td class="n">${fmt0(t.qty)}</td><td class="n">${fmt(t.entry_px)}</td><td class="n">${fmt(t.status === "open" ? t.last_px : t.exit_px)}</td>
      <td class="n small">${t.sl_px == null ? "-" : fmt(t.sl_px)}${t.sltp_on === "underlying" ? "<div class='muted'>spot</div>" : ""}</td>
      <td class="n small">${t.tgt_px == null ? "-" : fmt(t.tgt_px)}</td>
      <td class="n"><b class="${pn(t.pl)}">${fmt(t.pl)}</b></td>
      <td class="small">${t.status === "open" ? `<span class="st armed">open</span>` : `closed ${esc((t.exit_at || "").slice(11, 16))}<div class="muted">${esc(t.exit_reason || "")}</div>`}</td>
      <td>${t.status === "open" ? `<button class="tiny danger" data-close="${t.id}">close</button>` : ""}</td></tr>`).join("");
  $$("#ev-trades [data-close]").forEach(b => b.onclick = () => busy(b, async () => {
    if (!d.status.alive) return toast("Start the bot first - it places the closing order", true);
    await api("POST", `/api/bot/close-${b.dataset.close}`); toast("Asked the bot to close it - a few seconds");
  }));
  // activity
  $("#ev-log").innerHTML = d.events.slice(-80).reverse().map(e => `<div class="ev-${e.level}"><span class="muted">${esc(e.at.slice(5, 16))}</span> ${esc(e.msg)}</div>`).join("") || `<div class="muted">Nothing yet.</div>`;
}

function ruleDialog(r) {
  r = r || { enabled: 1, sym: (S.stock && S.stock.code) || "NIFTY", cond_type: "sma", cond_op: "cross_above", tf: "15m", period: 50, level: "",
             inst: "option", side: "buy", opt_right: "CE", opt_expiry: "week", strike_ofs: 0, fut_expiry: "month", lots: 1, qty: 1, product: "margin",
             sltp_on: "instrument", sl: 30, sl_unit: "pct", tgt: 60, tgt_unit: "pct", carry: "intraday", note: "" };
  const o = (v, cur, txt) => `<option value="${v}" ${String(v) === String(cur) ? "selected" : ""}>${txt}</option>`;
  const html = `<div class="ev-form">
    <h4>1 · Symbol</h4>
    <div class="row gap"><label>ICICI code <input name="sym" value="${esc(r.sym)}" class="w120" placeholder="NIFTY / STABAN"></label>
      <span class="muted small">as on the Stock tab (NIFTY, CNXBAN, STABAN …)</span></div>
    <h4>2 · Condition</h4>
    <div class="row gap"><select name="cond_type">${o("sma", r.cond_type, "Close vs SMA")}${o("price", r.cond_type, "Price crosses a level")}</select>
      <span class="ev-sma row gap"><select name="tf">${["5m", "15m", "30m", "1d"].map(x => o(x, r.tf, x === "1d" ? "daily" : x.replace("m", " min"))).join("")}</select>
        close <select name="cond_op_sma">${["cross_above", "cross_below", "above", "below"].map(x => o(x, r.cond_op, OPS[x])).join("")}</select>
        <input name="period" type="number" min="2" value="${r.period ?? 50}" class="w60"> SMA</span>
      <span class="ev-price row gap">LTP <select name="cond_op_price">${["cross_above", "cross_below"].map(x => o(x, r.cond_op, OPS[x])).join("")}</select>
        <input name="level" type="number" step="0.05" value="${r.level ?? ""}" class="w100" placeholder="price"></span></div>
    <div class="muted small ev-help">“crosses” fires only on a fresh cross (the last closed candle crossed); “is above / below” fires on any check where it is true.
      A rule fires once and then switches itself off - re-arm it to watch again.</div>
    <h4>3 · Trade</h4>
    <div class="row gap"><select name="side">${o("buy", r.side, "BUY")}${o("sell", r.side, "SELL")}</select>
      <select name="inst">${o("option", r.inst, "Option")}${o("future", r.inst, "Future")}${o("cash", r.inst, "Cash")}</select>
      <span class="ev-opt row gap"><select name="opt_expiry">${o("week", r.opt_expiry, "current week")}${o("next_week", r.opt_expiry, "next week")}${o("month", r.opt_expiry, "current month")}</select>
        <select name="strike_ofs">${[-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5].map(k => o(k, r.strike_ofs ?? 0, k ? `ATM ${k > 0 ? "+" : ""}${k}` : "ATM")).join("")}</select>
        <select name="opt_right">${o("CE", r.opt_right, "Call (CE)")}${o("PE", r.opt_right, "Put (PE)")}</select></span>
      <span class="ev-fut row gap"><select name="fut_expiry">${o("month", r.fut_expiry, "current month")}${o("next_month", r.fut_expiry, "next month")}</select></span>
      <span class="ev-lots row gap"><input name="lots" type="number" min="1" value="${r.lots ?? 1}" class="w60"> lot(s)</span>
      <span class="ev-cash row gap"><input name="qty" type="number" min="1" value="${r.qty ?? 1}" class="w80"> shares
        <select name="product">${o("margin", r.product, "intraday")}${o("cash", r.product, "delivery")}</select></span></div>
    <div class="muted small ev-help">ATM +1 = one strike higher, −1 = one lower. Market orders. Lot size from the Stock tab.</div>
    <h4>4 · Stop loss and target</h4>
    <div class="row gap"><label>SL <input name="sl" type="number" step="0.05" min="0" value="${r.sl ?? ""}" class="w80"></label>
      <select name="sl_unit">${o("pct", r.sl_unit, "%")}${o("pts", r.sl_unit, "points")}</select>
      <label>Target <input name="tgt" type="number" step="0.05" min="0" value="${r.tgt ?? ""}" class="w80"></label>
      <select name="tgt_unit">${o("pct", r.tgt_unit, "%")}${o("pts", r.tgt_unit, "points")}</select>
      on <select name="sltp_on">${o("instrument", r.sltp_on, "the traded price (premium / future / share)")}${o("underlying", r.sltp_on, "the underlying (spot)")}</select></div>
    <div class="row gap"><label>Exit <select name="carry">${o("intraday", r.carry, "intraday - closed at the exit time")}${o("carry", r.carry, "carry - stays open overnight")}</select></label>
      <label class="grow">Note <input name="note" value="${esc(r.note || "")}" class="grow"></label></div>
    <div class="muted small ev-help">Leave SL or target empty for none. On the underlying, SL / target follow the trade's direction
      (long: SL below spot, target above).</div>
    ${r.id && r.state === "fired" ? `<label class="check"><input type="checkbox" name="rearm" checked> re-arm after saving</label>` : ""}
  </div>`;
  const show = () => {
    const f = $("#modal-body"), v = n => f.querySelector(`[name=${n}]`).value;
    f.querySelector(".ev-sma").hidden = v("cond_type") !== "sma"; f.querySelector(".ev-price").hidden = v("cond_type") !== "price";
    const inst = v("inst");
    f.querySelector(".ev-opt").hidden = inst !== "option"; f.querySelector(".ev-fut").hidden = inst !== "future";
    f.querySelector(".ev-lots").hidden = inst === "cash"; f.querySelector(".ev-cash").hidden = inst !== "cash";
  };
  const ask = modal(r.id ? `Edit rule ${r.id}` : "New rule", html, r.id ? "Save rule" : "Add rule");
  $$("#modal-body select").forEach(s => s.addEventListener("change", show)); show();
  ask.then(async yes => {
    if (!yes) return;
    const f = $("#modal-body"), v = n => { const el = f.querySelector(`[name=${n}]`); return el ? (el.type === "checkbox" ? el.checked : el.value) : undefined; };
    const ct = v("cond_type");
    const d = { id: r.id || 0, enabled: r.id ? r.enabled : 1, sym: v("sym"), cond_type: ct, cond_op: ct === "sma" ? v("cond_op_sma") : v("cond_op_price"),
      tf: v("tf"), period: +v("period") || 50, level: ct === "price" ? (+v("level") || null) : null, inst: v("inst"), side: v("side"),
      opt_right: v("opt_right"), opt_expiry: v("opt_expiry"), strike_ofs: +v("strike_ofs") || 0, fut_expiry: v("fut_expiry"),
      lots: Math.max(1, +v("lots") || 1), qty: Math.max(1, +v("qty") || 1), product: v("product"),
      sltp_on: v("sltp_on"), sl: v("sl") === "" ? null : +v("sl"), sl_unit: v("sl_unit"), tgt: v("tgt") === "" ? null : +v("tgt"),
      tgt_unit: v("tgt_unit"), carry: v("carry"), note: v("note"), rearm: !!v("rearm") };
    try { await api("POST", "/api/bot/rule", d); toast(r.id ? `Rule ${r.id} saved` : "Rule added"); loadEvents(); }
    catch (e) { toast(e.message, true); ruleDialog({ ...r, ...d }); }
  });
}

// ------------------------------------------------------------------ wiring
$("#ev-add").onclick = () => ruleDialog(null);
$("#ev-refresh").onclick = e => busy(e.target, () => loadEvents());
$$("#ev-set input").forEach(el => el.addEventListener("input", () => { el.dataset.dirty = "1"; }));
$("#ev-save").onclick = e => busy(e.target, async () => {
  const d = {}; $$("#ev-set [name]").forEach(el => { d[el.name] = el.value; delete el.dataset.dirty; });
  await api("POST", "/api/bot/settings", d); toast("Bot settings saved - used from its next loop"); loadEvents();
});
$("#ev-start").onclick = e => busy(e.target, async () => {
  const mode = $("#ev-mode").value;
  let confirm = "";
  if (mode === "live") {
    if (!await modal("Start the bot LIVE?", `<div class="live">The bot will place REAL market orders on ICICI when a rule fires, and close them at SL / target.</div>
      <p>Type <b>LIVE</b> to confirm:</p><input id="ev-live" class="w120" autocomplete="off">`, "Start LIVE")) return;
    confirm = $("#ev-live").value.trim();
  }
  const r = await api("POST", "/api/bot/start", { mode, confirm });
  toast(`Event bot started (${r.mode}, pid ${r.pid}) - its own window shows what it does`);
  setTimeout(() => loadEvents(true), 2500);
});
$("#ev-stop").onclick = e => busy(e.target, async () => { await api("POST", "/api/bot/stop"); toast("Asked the bot to stop (open trades stay open)"); setTimeout(() => loadEvents(true), 6000); });
$("#ev-wake").onclick = e => busy(e.target, async () => { await api("POST", "/api/bot/wake"); toast("The bot checks the rules within 5 seconds"); });
$("#ev-kill").onclick = e => busy(e.target, async () => {
  if (!await modal("Kill all?", `Close <b>every open bot trade</b> at market now and stop new entries for today.`, "Kill all")) return;
  if (!EV.data?.status?.alive) return toast("The bot is not running - start it first (it places the closing orders)", true);
  await api("POST", "/api/bot/kill"); toast("Kill all sent");
});
$("#ev-unkill").onclick = e => busy(e.target, async () => { await api("POST", "/api/bot/unkill"); toast("Kill switch reset - new entries allowed"); });
setInterval(() => { if (!$("#tab-events").hidden) loadEvents(true); }, 5000);
