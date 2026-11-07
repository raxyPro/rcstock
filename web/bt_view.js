/* Result view for the backtest pages (bt.php and every bt-*.php).
 *   BTV.render(el, run)      one saved run: KPIs, equity curve, by exit reason / expiry / weekday, every trade (click for its days), CSV
 *   BTV.compare(el, runs)    several runs side by side: metrics table + equity curves on one chart
 * A run is what bt_load_run() returns: {id, name, type_name, sym, params:{desc, skipped...}, summary:{...}, trades:[...]}
 */
(function () {
  const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"], WD = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
  const dmy = d => d ? `${d.slice(8, 10)}-${MON[+d.slice(5, 7) - 1]}-${d.slice(2, 4)}` : "-";
  const wd = d => WD[new Date(d + "T00:00:00").getDay()];
  const num = (v, dp) => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  const f0 = v => num(v, 0), f2 = v => num(v, 2);
  const rs = v => v === null || v === undefined || isNaN(v) ? "-" : (v < 0 ? "-₹" : "₹") + f0(Math.abs(v));
  const pn = v => v > 0 ? "pos" : v < 0 ? "neg" : "";
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)"];
  const days = t => Math.round((new Date(t.exit_dt || t.entry_dt) - new Date(t.entry_dt)) / 864e5);
  const byExit = trades => [...trades].sort((a, b) => ((a.exit_dt || a.entry_dt) + a.entry_dt).localeCompare((b.exit_dt || b.entry_dt) + b.entry_dt));

  function kpis(s) {
    const k = (label, v, cls = "", tip = "") => `<div class="kpi" ${tip ? `title="${esc(tip)}"` : ""}><div class="k">${label}</div><div class="v ${cls}">${v}</div></div>`;
    return k("Trades", f0(s.trades)) + k("Win rate", s.win_rate === null ? "-" : s.win_rate + "%") + k("Total P&L", rs(s.total), pn(s.total))
      + k("Avg / trade", rs(s.avg), pn(s.avg)) + k("Avg win", rs(s.avg_win), "pos") + k("Avg loss", rs(s.avg_loss), "neg")
      + k("Profit factor", s.profit_factor ?? "-", "", "gross wins ÷ gross losses") + k("Max drawdown", rs(s.max_dd), "neg", "deepest fall of the running total, trades in exit order")
      + k("Best", rs(s.best), "pos") + k("Worst", rs(s.worst), "neg") + k("Streaks", `${s.max_win_streak ?? 0}W / ${s.max_loss_streak ?? 0}L`, "", "longest run of wins / losses")
      + k("Avg days held", s.avg_days ?? "-") + (s.skipped ? k("Skipped", f0(s.skipped), "", "entries that could not be placed - see the list below") : "");
  }

  // equity curves: series = [{name, color, pts: [[date, cum]]}] on a shared date axis
  function curve(series, h = 240) {
    const W = 900, H = h, pl = 6, pr = 6, pt = 10, pb = 18;
    const dates = [...new Set(series.flatMap(s => s.pts.map(p => p[0])))].sort();
    if (!dates.length) return `<div class="muted small">no trades</div>`;
    const xi = Object.fromEntries(dates.map((d, i) => [d, i]));
    const vals = series.flatMap(s => s.pts.map(p => p[1])).concat([0]);
    let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * .06 || 1; lo -= pad; hi += pad;
    const X = d => pl + (dates.length < 2 ? (W - pl - pr) / 2 : xi[d] * (W - pl - pr) / (dates.length - 1)), Y = v => pt + (hi - v) * (H - pt - pb) / (hi - lo);
    const grid = [0, .25, .5, .75, 1].map(t => { const v = lo + (hi - lo) * t;
      return `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${W - pr}" y="${Y(v) - 2}" text-anchor="end" font-size="10" fill="var(--muted)">${rs(v)}</text>`; }).join("");
    const step = Math.max(1, Math.ceil(dates.length / 8));
    const xl = dates.map((d, i) => i % step === 0 || i === dates.length - 1 ? `<text x="${X(d)}" y="${H - 4}" text-anchor="middle" font-size="10" fill="var(--muted)">${dmy(d).slice(0, 6)}</text>` : "").join("");
    const lines = series.map(s => `<polyline points="${s.pts.map(p => `${X(p[0])},${Y(p[1])}`).join(" ")}" fill="none" stroke="${s.color}" stroke-width="2" vector-effect="non-scaling-stroke"/>`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="cumulative P&L">${grid}
      <line x1="${pl}" x2="${W - pr}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--muted)" stroke-dasharray="3 3"/>${xl}${lines}</svg>`;
  }
  function cumPts(trades) {
    let c = 0; const m = new Map();
    byExit(trades).forEach(t => { c += t.pnl; m.set(t.exit_dt || t.entry_dt, c); });
    return [...m.entries()];
  }
  function group(trades, key) {
    const g = new Map();
    trades.forEach(t => { const k = key(t); const x = g.get(k) || { n: 0, w: 0, pnl: 0, worst: null }; x.n++; if (t.pnl > 0) x.w++; x.pnl += t.pnl;
      x.worst = x.worst === null ? t.pnl : Math.min(x.worst, t.pnl); g.set(k, x); });
    return g;
  }
  const groupTable = (title, g, keyFmt = k => esc(k)) => `<table class="t"><thead><tr><th class="l">${title}</th><th>Trades</th><th>Win %</th><th>P&amp;L</th><th>Worst</th></tr></thead><tbody>` +
    [...g.entries()].map(([k, x]) => `<tr><td class="l">${keyFmt(k)}</td><td>${x.n}</td><td>${(100 * x.w / x.n).toFixed(0)}%</td><td class="${pn(x.pnl)}">${rs(x.pnl)}</td><td class="${pn(x.worst)}">${rs(x.worst)}</td></tr>`).join("") + `</tbody></table>`;

  function tradeDetail(t) {
    const d = t.detail || {};
    const legs = (d.legs || []).map(L => `<span class="chip">${L.side === "sell" ? "S" : "B"} ${esc(L.opt)} ${f2(L.stk).replace(/\.00$/, "")} @ ${f2(L.entry)} → ${f2(L.exit)}</span>`).join(" ");
    const head = `<div class="chips" style="margin-bottom:6px">${legs}
      <span class="chip">ATM ${f2(d.atm).replace(/\.00$/, "")} (${d.atm_by === "open" ? "nearest open " + f2(d.spot_open) : d.atm_by === "parity" ? "call ≈ put at open" : "previous close"})</span>
      <span class="chip">spot prev ${f2(d.spot_prev)}</span><span class="chip">qty ${f0(d.qty)}</span>
      ${d.sl_level !== null && d.sl_level !== undefined ? `<span class="chip">SL at value ${f2(d.sl_level)}</span>` : ""}
      ${d.pt_level !== null && d.pt_level !== undefined ? `<span class="chip">PT at value ${f2(d.pt_level)}</span>` : ""}
      ${d.charges ? `<span class="chip">charges ₹${f0(d.charges)}</span>` : ""}</div>`;
    const rows = (d.path || []).map(p => `<tr><td class="l">${dmy(p[0])} <span class="muted small">${wd(p[0])}</span></td><td>${f2(p[1])}</td><td>${f2(p[2])}</td><td>${f2(p[3])}</td><td class="${pn(p[4])}">${rs(p[4])}</td></tr>`).join("");
    return head + (rows ? `<table class="t" style="width:auto"><thead><tr><th class="l">Day</th><th>Spot</th><th title="sold − bought at the close, per unit">Value close</th>
      <th title="the SL check value: underlying at its day high or low (whichever is worse), or every sold leg at its high with the extreme setting">Value worst</th><th>P&amp;L</th></tr></thead><tbody>${rows}</tbody></table>` : "");
  }

  function csv(run) {
    const rows = [["seq", "expiry", "entry", "exit", "days", "legs", "credit", "exit_value", "reason", "pnl", "atm", "spot_prev", "qty"]];
    run.trades.forEach(t => rows.push([t.seq, t.expdt, t.entry_dt, t.exit_dt, days(t), t.label, t.credit, t.exit_value, t.exit_reason, t.pnl,
      t.detail && t.detail.atm, t.detail && t.detail.spot_prev, t.detail && t.detail.qty]));
    const text = rows.map(r => r.map(v => v === null || v === undefined ? "" : /[",]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v)).join(",")).join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
    a.download = `bt_${run.id}_${run.sym}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function render(el, run) {
    const s = run.summary || {}, T = run.trades || [], P = run.params || {};
    const reasons = group(T, t => t.exit_reason || "-");
    const exps = group([...T].sort((a, b) => (a.expdt || "").localeCompare(b.expdt || "")), t => t.expdt || "-");
    const wdays = group([...T].sort((a, b) => new Date(a.entry_dt).getDay() - new Date(b.entry_dt).getDay()), t => wd(t.entry_dt));
    let cum = 0;
    const order = byExit(T), cumOf = new Map(order.map(t => [t.seq, (cum += t.pnl)]));
    const skipped = P.skipped || [];
    el.innerHTML = `
      <section class="card">
        <div class="card-h"><h2>#${run.id} · ${esc(run.name)}</h2><span class="muted small">${esc(run.type_name || "")} · saved ${esc(String(run.created_at || "").slice(0, 16))}</span>
          <span class="grow"></span><button class="tiny" data-act="csv">download CSV</button></div>
        <div class="card-b"><div class="chips" style="margin-bottom:8px"><span class="chip">${esc(P.desc || "")}</span>
          ${run.from ? `<span class="chip">${dmy(run.from)} → ${dmy(run.to)}</span>` : ""}${P.lots ? `<span class="chip">${P.lots} lot${P.lots > 1 ? "s" : ""}</span>` : ""}
          ${P.cost ? `<span class="chip">₹${P.cost} per leg</span>` : ""}${run.note ? `<span class="chip">${esc(run.note)}</span>` : ""}</div>
          <div class="kpis">${kpis(s)}</div></div>
      </section>
      <div class="two">
        <section class="card"><div class="card-h"><h2>Equity curve</h2><span class="muted small">running total by exit day</span></div>
          <div class="card-b chart">${curve([{ color: "var(--s1)", pts: cumPts(T) }])}</div></section>
        <section class="card"><div class="card-h"><h2>By exit reason</h2></div><div class="scroll">${groupTable("Reason", reasons, k => `<span class="reason ${esc(k)}">${esc(k)}</span>`)}</div>
          <div class="card-h" style="border-top:1px solid var(--line)"><h2>By entry weekday</h2></div><div class="scroll">${groupTable("Day", wdays)}</div></section>
      </div>
      <section class="card"><div class="card-h"><h2>By expiry</h2></div><div class="scroll">${groupTable("Expiry", exps, k => dmy(k))}</div></section>
      <section class="card"><div class="card-h"><h2>Trades</h2><span class="muted small">click a trade for its legs and day-by-day value</span></div>
        <div class="scroll" style="max-height:640px;overflow:auto"><table class="t click"><thead><tr><th>#</th><th class="l">Expiry</th><th class="l">Entry</th><th class="l">Exit</th><th>Days</th>
          <th class="l">Legs</th><th title="net premium per unit at entry">Credit</th><th title="net premium per unit at exit">Exit</th><th class="l">Reason</th><th>P&amp;L</th><th>Running</th></tr></thead>
          <tbody>${T.map(t => `<tr data-seq="${t.seq}"><td>${t.seq}</td><td class="l">${dmy(t.expdt)}</td><td class="l">${dmy(t.entry_dt)} <span class="muted small">${wd(t.entry_dt)}</span></td>
            <td class="l">${dmy(t.exit_dt)}</td><td>${days(t)}</td><td class="l">${esc(t.label)}</td><td>${f2(t.credit)}</td><td>${f2(t.exit_value)}</td>
            <td class="l"><span class="reason ${esc(t.exit_reason)}">${esc(t.exit_reason)}</span></td><td class="${pn(t.pnl)}">${rs(t.pnl)}</td><td class="${pn(cumOf.get(t.seq))}">${rs(cumOf.get(t.seq))}</td></tr>`).join("")}</tbody></table></div></section>
      ${skipped.length ? `<section class="card"><details><summary class="card-h" style="cursor:pointer"><h2 style="display:inline">Skipped (${s.skipped ?? skipped.length})</h2></summary>
        <div class="scroll"><table class="t"><thead><tr><th class="l">Day</th><th class="l">Expiry</th><th class="l">Why</th></tr></thead><tbody>${skipped.map(x =>
          `<tr><td class="l">${dmy(x[0])}</td><td class="l">${dmy(x[1])}</td><td class="l">${esc(x[2])}</td></tr>`).join("")}</tbody></table></div></details></section>` : ""}`;
    el.querySelector('[data-act="csv"]').onclick = () => csv(run);
    el.querySelectorAll("tr[data-seq]").forEach(tr => tr.onclick = () => {
      const nx = tr.nextElementSibling;
      if (nx && nx.classList.contains("sub")) { nx.remove(); tr.classList.remove("sel"); return; }
      const t = T.find(x => x.seq === +tr.dataset.seq);
      tr.classList.add("sel");
      tr.insertAdjacentHTML("afterend", `<tr class="sub"><td colspan="11" style="text-align:left">${tradeDetail(t)}</td></tr>`);
    });
  }

  function compare(el, runs) {
    const M = [["Trades", s => f0(s.trades)], ["Win rate", s => s.win_rate === null ? "-" : s.win_rate + "%"], ["Total P&L", s => rs(s.total), s => s.total],
      ["Avg / trade", s => rs(s.avg), s => s.avg], ["Avg win", s => rs(s.avg_win)], ["Avg loss", s => rs(s.avg_loss)], ["Profit factor", s => s.profit_factor ?? "-"],
      ["Max drawdown", s => rs(s.max_dd)], ["Best", s => rs(s.best)], ["Worst", s => rs(s.worst)], ["Avg days held", s => s.avg_days ?? "-"],
      ["Exits", s => Object.entries(s.by_reason || {}).map(([k, x]) => `${k} ${x.n}`).join(" · ")]];
    const color = i => COLORS[i % COLORS.length];
    el.innerHTML = `<section class="card"><div class="card-h"><h2>Compare ${runs.length} runs</h2></div>
      <div class="scroll"><table class="t"><thead><tr><th class="l">Metric</th>${runs.map((r, i) => `<th style="white-space:normal;min-width:150px">
        <span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${color(i)}"></span> #${r.id}<br><span style="text-transform:none;font-weight:400">${esc(r.name)}</span></th>`).join("")}</tr></thead>
      <tbody>${M.map(([lbl, f, v]) => `<tr><td class="l">${lbl}</td>${runs.map(r => `<td class="${v ? pn(v(r.summary || {})) : ""}">${f(r.summary || {})}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      <div class="card-b chart">${curve(runs.map((r, i) => ({ color: color(i), pts: cumPts(r.trades || []) })), 280)}
        <div class="legend">${runs.map((r, i) => `<span><i style="background:${color(i)}"></i>#${r.id} ${esc(r.name.slice(0, 60))}</span>`).join("")}</div></div></section>`;
  }

  window.BTV = { render, compare, dmy, wd, esc, f0, f2, rs, pn };
})();
