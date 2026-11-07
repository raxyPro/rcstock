/* Breeze Terminal - risk / reward of the strategy in the builder (right panel).
 * Prices options with Black-Scholes using each option's implied volatility, backed out of its LTP (the chain from ICICI
 * has no IV). "At expiry" = the nearest expiry of the F&O legs; later legs are valued with Black-Scholes at that date.
 * Uses helpers from app.js ($, $$, esc, fmt, fmt0, pn, parseDate, S, B, api, busy, toast, currentLtp, renderBuilder).
 */
"use strict";

const RISK = { day: null, ivShift: 0, margin: {}, rate: 0.065 };     // day = days forward shown on the chart (null = today)
const R_MOVES = [-10, -5, -3, -2, -1, 0, 1, 2, 3, 5, 10];
const R_IV = [-10, -5, 0, 5, 10];

// ------------------------------------------------------------------ Black-Scholes
const nCdf = x => { const t = 1 / (1 + 0.2316419 * Math.abs(x)), d = 0.3989422804014327 * Math.exp(-x * x / 2);
  const p = d * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return x >= 0 ? 1 - p : p; };
const nPdf = x => Math.exp(-x * x / 2) / 2.5066282746310002;
function bsPrice(S0, K, T, v, call, r = RISK.rate) {
  if (T <= 1e-6 || v <= 1e-6) return Math.max(0, call ? S0 - K : K - S0);
  const sq = v * Math.sqrt(T), d1 = (Math.log(S0 / K) + (r + v * v / 2) * T) / sq, d2 = d1 - sq;
  return call ? S0 * nCdf(d1) - K * Math.exp(-r * T) * nCdf(d2) : K * Math.exp(-r * T) * nCdf(-d2) - S0 * nCdf(-d1);
}
function bsGreeks(S0, K, T, v, call, r = RISK.rate) {
  if (T <= 1e-6 || v <= 1e-6) return { delta: call ? (S0 > K ? 1 : 0) : (S0 < K ? -1 : 0), gamma: 0, theta: 0, vega: 0 };
  const sq = v * Math.sqrt(T), d1 = (Math.log(S0 / K) + (r + v * v / 2) * T) / sq, d2 = d1 - sq;
  const theta = -S0 * nPdf(d1) * v / (2 * Math.sqrt(T)) + (call ? -r * K * Math.exp(-r * T) * nCdf(d2) : r * K * Math.exp(-r * T) * nCdf(-d2));
  return { delta: call ? nCdf(d1) : nCdf(d1) - 1, gamma: nPdf(d1) / (S0 * sq), theta: theta / 365, vega: S0 * nPdf(d1) * Math.sqrt(T) / 100 };
}
function impliedVol(price, S0, K, T, call) {
  const intr = Math.max(0, call ? S0 - K * Math.exp(-RISK.rate * T) : K * Math.exp(-RISK.rate * T) - S0);
  if (!(price > 0) || T <= 1e-6 || price <= intr + 1e-9) return null;
  let lo = 0.005, hi = 4;
  if (bsPrice(S0, K, T, hi, call) < price) return null;
  for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (bsPrice(S0, K, T, m, call) > price) hi = m; else lo = m; }
  return (lo + hi) / 2;
}

// ------------------------------------------------------------------ the position
const MS_DAY = 864e5;
function expiryTime(e) { const d = parseDate(e); if (!d) return null; d.setHours(15, 30, 0, 0); return d.getTime(); }
function riskSpot(b) {
  if (S.stock && S.stock.code === b.underlying) {
    const s = S.stock.cash?.ltp || (S.chain && S.chain.spot) || 0;
    if (s) b.spot = s;
  }
  return +b.spot || 0;
}
/** Legs with everything the maths needs: sign, entry, years to expiry, IV. */
function riskLegs(b, S0, now) {
  const legs = b.legs.map(l => {
    const ltp = currentLtp(l) || +l.ref_ltp || +l.price || 0;
    const entry = l.order_type === "market" ? ltp : (+l.price || ltp);
    const x = { l, sign: l.action === "buy" ? 1 : -1, qty: +l.qty || 0, entry, ltp, seg: l.segment, call: l.right === "call", K: +l.strike || 0,
                exp: l.segment === "cash" ? null : expiryTime(l.expiry), iv: null };
    x.T = x.exp ? Math.max(0, (x.exp - now) / (365 * MS_DAY)) : 0;
    if (x.seg === "option") x.iv = impliedVol(ltp, S0, x.K, x.T, x.call);
    return x;
  });
  const ivs = legs.filter(x => x.iv).map(x => x.iv);
  const fallback = ivs.length ? ivs.reduce((a, v) => a + v, 0) / ivs.length : 0.2;
  legs.forEach(x => { if (x.seg === "option" && !x.iv) { x.iv = fallback; x.ivGuess = true; } });
  return legs;
}
/** P&L of the whole position if spot = s, `days` after now, IV shifted by dv (absolute, e.g. 0.05). */
function pnlAt(legs, s, days, dv, now) {
  const at = now + days * MS_DAY;
  let p = 0;
  for (const x of legs) {
    let v;
    if (x.seg === "cash") v = s;
    else {
      const T = x.exp ? Math.max(0, (x.exp - at) / (365 * MS_DAY)) : 0;
      if (x.seg === "future") v = T > 0 ? s * Math.exp(RISK.rate * T) : s;
      else v = bsPrice(s, x.K, T, Math.max(0.005, x.iv + dv), x.call);
    }
    p += x.sign * (v - x.entry) * x.qty;
  }
  return p;
}

function analyse(b) {
  const now = Date.now(), S0 = riskSpot(b);
  if (!S0 || !b.legs.length) return null;
  const legs = riskLegs(b, S0, now);
  const exps = legs.filter(x => x.exp).map(x => x.exp);
  const hExp = exps.length ? Math.min(...exps) : null;
  const H = hExp ? Math.max(0, (hExp - now) / MS_DAY) : 0;                    // days to the nearest expiry
  const opts = legs.filter(x => x.seg === "option");
  const atm = opts.length ? opts.reduce((a, x) => Math.abs(x.K - S0) < Math.abs(a.K - S0) ? x : a) : null;
  const sig = atm ? atm.iv : 0.15;                                            // IV used for ranges and probabilities
  const Ty = Math.max(H, 0.5) / 365;
  const sd = S0 * sig * Math.sqrt(Ty);
  // expiry curve on a wide grid: max profit / loss, breakevens, profit zone
  const hi = S0 * 3, grid = new Set();
  for (let i = 0; i <= 600; i++) grid.add(hi * i / 600);                         // whole range, coarse
  for (let i = 0; i <= 2000; i++) grid.add(S0 * (0.5 + i / 2000));               // ±50% around spot, fine
  legs.forEach(x => { if (x.K) grid.add(x.K); });                                 // exact strikes (kinks of the payoff)
  const xs = [...grid].filter(v => v >= 0 && v <= hi).sort((a, b) => a - b), N = xs.length - 1;
  const ys = xs.map(s => pnlAt(legs, s, H, 0, now));
  const far = pnlAt(legs, S0 * 4, H, 0, now), slope = far - ys[N];
  let maxP = Math.max(...ys), maxL = Math.min(...ys);
  const unlP = slope > Math.abs(ys[N]) * 1e-3 + 1, unlL = slope < -(Math.abs(ys[N]) * 1e-3 + 1);
  const be = [];
  for (let i = 1; i <= N; i++) if ((ys[i - 1] < 0) !== (ys[i] < 0)) be.push(xs[i - 1] + (xs[i] - xs[i - 1]) * (0 - ys[i - 1]) / (ys[i] - ys[i - 1]));
  // probabilities at the nearest expiry (log-normal around spot with the ATM IV)
  const z = s => s <= 0 ? -Infinity : (Math.log(s / S0) - (RISK.rate - sig * sig / 2) * Ty) / (sig * Math.sqrt(Ty));
  let pProfit = 0, pMaxLoss = 0;
  for (let i = 1; i <= N; i++) {
    const pr = nCdf(z(xs[i])) - nCdf(z(xs[i - 1])), mid = (ys[i] + ys[i - 1]) / 2;
    if (mid > 0) pProfit += pr;
    if (!unlL && mid <= maxL + Math.max(1, Math.abs(maxL) * 0.01)) pMaxLoss += pr;
  }
  const tail = 1 - nCdf(z(hi));                                               // beyond 3x spot
  if (far > 0) pProfit += tail;
  // greeks (per position, in rupees)
  const g = { delta: 0, gamma: 0, theta: 0, vega: 0 };
  for (const x of legs) {
    if (x.seg === "option") { const k = bsGreeks(S0, x.K, x.T, x.iv, x.call); for (const n in g) g[n] += x.sign * x.qty * k[n]; }
    else g.delta += x.sign * x.qty;
  }
  const net = legs.reduce((a, x) => x.seg === "future" ? a : a - x.sign * x.entry * x.qty, 0);   // + credit / - debit (futures: no premium)
  return { now, S0, legs, H, hExp, sig, sd, xs, ys, maxP, maxL, unlP, unlL, be, pProfit, pMaxLoss, g, net, atm };
}

// ------------------------------------------------------------------ rendering
const rs = v => v === null || v === undefined || isNaN(v) ? "-" : (v < 0 ? "−" : "") + "₹" + fmt0(Math.abs(v));
const rsS = v => v === null || v === undefined || isNaN(v) ? "-" : (v > 0 ? "+" : v < 0 ? "−" : "") + "₹" + fmt0(Math.abs(v));
const pct = v => (v * 100).toFixed(v >= 0.995 || v < 0.005 ? 0 : 1) + "%";
const heat = (v, m) => { if (!m || !v) return ""; const a = Math.min(1, Math.abs(v) / m) * 0.55;
  return `style="background:color-mix(in srgb, var(${v > 0 ? "--buy" : "--sell"}) ${Math.round(a * 100)}%, transparent)"`; };
function dayLabel(d, H) { return d <= 0.01 ? "Today" : d >= H - 0.01 ? "Expiry" : `+${Math.round(d)}d`; }

function renderRisk(b) {
  const el = $("#bd-risk"); if (!el) return;
  if (!b.legs.length) { el.innerHTML = ""; return; }
  const A = analyse(b);
  if (!A) { el.innerHTML = `<p class="muted small">Load ${esc(b.underlying)} on the Stock tab to see the risk / reward (spot price needed).</p>`; return; }
  RISK.last = A;
  const day = RISK.day === null ? 0 : Math.min(RISK.day, A.H);
  const ivd = RISK.ivShift / 100;
  // per-leg IV shown in the legs table
  A.legs.forEach((x, i) => { const c = $(`#bd-legs [data-iv="${i}"]`); if (c) c.innerHTML = x.seg === "option" ? `IV ${(x.iv * 100).toFixed(1)}%${x.ivGuess ? "*" : ""}` : ""; });

  const rr = !A.unlL && !A.unlP && A.maxL < 0 ? A.maxP / -A.maxL : null;
  const zone = A.be.length ? A.be.map(v => `${fmt0(v)} <span class="muted">(${((v / A.S0 - 1) * 100).toFixed(1)}%)</span>`).join(" · ") : "none";
  const expTxt = A.hExp ? new Date(A.hExp).toLocaleDateString("en-IN", { day: "2-digit", month: "short" }) + ` · ${A.H.toFixed(1)} days` : "no expiry (cash)";
  const mixed = new Set(A.legs.filter(x => x.exp).map(x => x.exp)).size > 1;

  // days for the scenario grid: today, a few in between, expiry
  const dset = [0];
  if (A.H > 0.5) { const steps = Math.min(4, Math.floor(A.H)); for (let i = 1; i < steps; i++) dset.push(Math.round(A.H * i / steps)); dset.push(A.H); }
  const grid = R_MOVES.map(m => { const s = A.S0 * (1 + m / 100); return { m, s, v: dset.map(d => pnlAt(A.legs, s, d, ivd, A.now)) }; });
  const gmax = Math.max(1, ...grid.flatMap(r => r.v.map(Math.abs)));
  const ivMoves = [-3, -1, 0, 1, 3];
  const ivGrid = R_IV.map(dv => ({ dv, v: ivMoves.map(m => pnlAt(A.legs, A.S0 * (1 + m / 100), day, dv / 100, A.now)) }));
  const imax = Math.max(1, ...ivGrid.flatMap(r => r.v.map(Math.abs)));
  const mg = RISK.margin[marginKey(b)];

  el.innerHTML = `
  <div class="rk-tiles">
    <div><span>${A.net >= 0 ? "Net credit" : "Net debit"}</span><b class="${pn(A.net)}">${rs(Math.abs(A.net))}</b></div>
    <div><span>Max profit</span><b class="pos">${A.unlP ? "Unlimited" : rsS(A.maxP)}</b></div>
    <div><span>Max loss</span><b class="neg">${A.unlL ? "Unlimited" : rsS(A.maxL)}</b></div>
    <div><span>Reward : risk</span><b>${rr === null ? "-" : rr.toFixed(2) + " : 1"}</b></div>
    <div><span>Chance of profit</span><b>${pct(A.pProfit)}</b></div>
    <div><span>Spot</span><b>${fmt(A.S0)}</b></div>
  </div>
  <div class="small rk-line"><b>Breakevens</b> ${zone}</div>
  <div class="small rk-line muted">At expiry = ${mixed ? "the nearest expiry, " : ""}${expTxt}${mixed ? " (later legs valued with Black-Scholes)" : ""}</div>

  <div class="rk-sec"><div class="rk-h">Payoff <span class="muted small">— expiry · <span class="rk-k today"></span>today${day > 0.01 && day < A.H - 0.01 ? ` · <span class="rk-k day"></span>+${Math.round(day)}d` : ""}${RISK.ivShift ? ` · IV ${RISK.ivShift > 0 ? "+" : ""}${RISK.ivShift}` : ""}</span></div>
    <div class="rk-chart" id="rk-chart"></div>
    <div class="rk-ctl">
      <label>Days forward <input type="range" id="rk-day" min="0" max="${Math.max(0, A.H).toFixed(2)}" step="${A.H > 10 ? 1 : 0.25}" value="${day}"> <b id="rk-dayv">${dayLabel(day, A.H)}</b></label>
      <label>IV change <select id="rk-iv">${[-10, -5, -2, 0, 2, 5, 10].map(v => `<option value="${v}" ${v === RISK.ivShift ? "selected" : ""}>${v > 0 ? "+" : ""}${v} pts</option>`).join("")}</select></label>
    </div></div>

  <details class="rk-sec" open><summary class="rk-h">Scenarios — spot move × days${RISK.ivShift ? ` (IV ${RISK.ivShift > 0 ? "+" : ""}${RISK.ivShift})` : ""}</summary>
    <table class="grid rk-t"><tr><th>Move</th><th class="n">Spot</th>${dset.map(d => `<th class="n">${dayLabel(d, A.H)}</th>`).join("")}</tr>
    ${grid.map(r => `<tr class="${r.m === 0 ? "rk-0" : ""}"><td>${r.m > 0 ? "+" : ""}${r.m}%</td><td class="n muted">${fmt0(r.s)}</td>${r.v.map(v => `<td class="n ${pn(v)}" ${heat(v, gmax)}>${rsS(v)}</td>`).join("")}</tr>`).join("")}</table></details>

  <details class="rk-sec" open><summary class="rk-h">IV change — ${dayLabel(day, A.H).toLowerCase()}${day >= A.H - 0.01 && A.H > 0 ? " <span class='muted small'>(no effect at expiry - move the slider back)</span>" : ""}</summary>
    <table class="grid rk-t"><tr><th>IV</th>${ivMoves.map(m => `<th class="n">${m > 0 ? "+" : ""}${m}%</th>`).join("")}</tr>
    ${ivGrid.map(r => `<tr class="${r.dv === 0 ? "rk-0" : ""}"><td>${r.dv > 0 ? "+" : ""}${r.dv} pts</td>${r.v.map(v => `<td class="n ${pn(v)}" ${heat(v, imax)}>${rsS(v)}</td>`).join("")}</tr>`).join("")}</table></details>

  <details class="rk-sec" open><summary class="rk-h">Probability at expiry</summary>
    <table class="kv rk-kv">
      <tr><td>Chance of profit</td><td class="n"><b>${pct(A.pProfit)}</b></td></tr>
      <tr><td>Chance of max loss</td><td class="n">${A.unlL ? "- (unlimited loss)" : pct(A.pMaxLoss)}</td></tr>
      <tr><td>1σ range (68%)</td><td class="n">${fmt0(A.S0 - A.sd)} – ${fmt0(A.S0 + A.sd)} <span class="muted">±${fmt0(A.sd)}</span></td></tr>
      <tr><td>2σ range (95%)</td><td class="n">${fmt0(Math.max(0, A.S0 - 2 * A.sd))} – ${fmt0(A.S0 + 2 * A.sd)}</td></tr>
      <tr><td>IV used</td><td class="n">${(A.sig * 100).toFixed(1)}% <span class="muted">${A.atm ? `(${esc(A.atm.l.label)})` : "(no options - 15%)"}</span></td></tr>
    </table></details>

  <details class="rk-sec" open><summary class="rk-h">Greeks — whole position</summary>
    <table class="kv rk-kv">
      <tr><td>Delta</td><td class="n">${fmt(A.g.delta, 1)} <span class="muted">shares · ${rsS(A.g.delta * A.S0 / 100)} per 1% move</span></td></tr>
      <tr><td>Gamma</td><td class="n">${fmt(A.g.gamma, 3)} <span class="muted">delta change per ₹1</span></td></tr>
      <tr><td>Theta</td><td class="n ${pn(A.g.theta)}">${rsS(A.g.theta)} <span class="muted">per day</span></td></tr>
      <tr><td>Vega</td><td class="n ${pn(A.g.vega)}">${rsS(A.g.vega)} <span class="muted">per 1 IV point</span></td></tr>
    </table></details>

  <details class="rk-sec" open><summary class="rk-h">Margin (ICICI) <button class="ghost tiny" id="rk-mg">${mg ? "refresh" : "get margin"}</button></summary>
    ${mg ? marginHtml(mg, A) : `<p class="muted small">One ICICI call for the F&amp;O legs of this basket.</p>`}</details>
  <p class="muted small">IV backed out of each option's LTP (Black-Scholes, rate ${(RISK.rate * 100).toFixed(1)}%)${A.legs.some(x => x.ivGuess) ? "; * = no usable price, average IV used" : ""}. Brokerage and taxes not included.</p>`;

  drawPayoff($("#rk-chart"), A, day, ivd);
  $("#rk-day").oninput = e => { RISK.day = +e.target.value; renderRisk(B()); };
  $("#rk-iv").onchange = e => { RISK.ivShift = +e.target.value; renderRisk(B()); };
  $("#rk-mg").onclick = e => { e.preventDefault(); busy(e.target, async () => {
    const d = await api("POST", "/api/margin", { legs: B().legs });
    RISK.margin[marginKey(B())] = d; renderRisk(B());
  }); };
}
function marginKey(b) { return b.legs.map(l => `${l.action}${l.label}x${l.qty}@${l.price}`).join("|"); }
function marginHtml(m, A) {
  const f = m.fields || {};
  const total = f.order_margin || f.trade_margin || ((f.span_margin_required || 0) + (f.non_span_margin_required || 0)) || null;
  const names = { span_margin_required: "SPAN", non_span_margin_required: "Exposure (non-SPAN)", order_value: "Premium / order value",
                  trade_margin: "Trade margin", order_margin: "Order margin", block_trade_margin: "Blocked" };
  const keys = Object.keys(f);
  const ret = total && !A.unlP ? A.maxP / total : null;
  return `<table class="kv rk-kv">${keys.map(k => `<tr><td>${esc(names[k] || k.replace(/_/g, " "))}</td><td class="n">${rs(f[k])}</td></tr>`).join("")}
    ${total ? `<tr><td><b>Return on margin</b></td><td class="n"><b>${ret === null ? "-" : pct(ret)}</b> <span class="muted">max profit ÷ ${rs(total)}</span></td></tr>` : ""}
    ${total && A.net > 0 ? `<tr><td>Credit ÷ margin</td><td class="n">${pct(A.net / total)}</td></tr>` : ""}</table>
    <div class="muted small">${m.legs} F&amp;O leg${m.legs === 1 ? "" : "s"} · ${esc(m.time)}${B().legs.some(l => l.segment === "cash") ? " · cash legs not included" : ""}${keys.length ? "" : " · ICICI returned no numbers"}</div>`;
}

function drawPayoff(el, A, day, ivd) {
  const W = el.clientWidth || 440, Hh = 230, P = { l: 56, r: 10, t: 10, b: 24 };
  const kMax = Math.max(0, ...A.legs.filter(x => x.K).map(x => Math.abs(x.K - A.S0)), ...A.be.map(v => Math.abs(v - A.S0)));
  const span = Math.max(A.S0 * 0.02, A.sd * 2.2, kMax * 1.6), x0 = Math.max(0, A.S0 - span), x1 = A.S0 + span;
  const n = 160, xs = [...Array(n + 1)].map((_, i) => x0 + (x1 - x0) * i / n);
  const series = [{ c: "exp", y: xs.map(s => pnlAt(A.legs, s, A.H, 0, A.now)) }, { c: "today", y: xs.map(s => pnlAt(A.legs, s, 0, ivd, A.now)) }];
  if (day > 0.01 && day < A.H - 0.01) series.push({ c: "day", y: xs.map(s => pnlAt(A.legs, s, day, ivd, A.now)) });
  let y0 = Math.min(0, ...series.flatMap(s => s.y)), y1 = Math.max(0, ...series.flatMap(s => s.y));
  const pad = (y1 - y0) * 0.08 || 100; y0 -= pad; y1 += pad;
  const X = s => P.l + (s - x0) / (x1 - x0) * (W - P.l - P.r), Y = v => P.t + (y1 - v) / (y1 - y0) * (Hh - P.t - P.b);
  const path = y => y.map((v, i) => `${i ? "L" : "M"}${X(xs[i]).toFixed(1)},${Y(v).toFixed(1)}`).join("");
  const exp = series[0].y;
  // profit / loss fill under the expiry line
  const fill = (pos) => `M${X(xs[0])},${Y(0)}` + exp.map((v, i) => `L${X(xs[i]).toFixed(1)},${Y(pos ? Math.max(0, v) : Math.min(0, v)).toFixed(1)}`).join("") + `L${X(xs[n])},${Y(0)}Z`;
  const raw = (y1 - y0) / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(k => k >= raw);
  const yt = []; for (let v = Math.ceil(y0 / step) * step; v <= y1; v += step) yt.push(Math.abs(v) < step / 1e6 ? 0 : v);
  const xt = [-2, -1, 0, 1, 2].map(k => A.S0 + k * A.sd).filter(v => v > x0 && v < x1);
  el.innerHTML = `<svg width="${W}" height="${Hh}" class="rk-svg">
    <rect x="${X(A.S0 - A.sd)}" y="${P.t}" width="${X(A.S0 + A.sd) - X(A.S0 - A.sd)}" height="${Hh - P.t - P.b}" class="rk-band"/>
    ${yt.map(v => `<line x1="${P.l}" x2="${W - P.r}" y1="${Y(v)}" y2="${Y(v)}" class="rk-grid"/><text x="${P.l - 6}" y="${Y(v) + 4}" text-anchor="end">${rsS(v)}</text>`).join("")}
    ${xt.map(v => `<text x="${X(v)}" y="${Hh - 6}" text-anchor="middle">${fmt0(v)}</text>`).join("")}
    <path d="${fill(true)}" class="rk-fp"/><path d="${fill(false)}" class="rk-fl"/>
    <line x1="${P.l}" x2="${W - P.r}" y1="${Y(0)}" y2="${Y(0)}" class="rk-zero"/>
    <line x1="${X(A.S0)}" x2="${X(A.S0)}" y1="${P.t}" y2="${Hh - P.b}" class="rk-spot"/>
    ${A.be.filter(v => v > x0 && v < x1).map(v => `<circle cx="${X(v)}" cy="${Y(0)}" r="3.5" class="rk-be"/>`).join("")}
    ${series.map(s => `<path d="${path(s.y)}" class="rk-l ${s.c}"/>`).join("")}
    <line class="rk-cur" y1="${P.t}" y2="${Hh - P.b}" visibility="hidden"/>
  </svg><div class="rk-tip" hidden></div>`;
  const svg = el.querySelector("svg"), tip = el.querySelector(".rk-tip"), cur = el.querySelector(".rk-cur");
  svg.onmousemove = e => {
    const r = svg.getBoundingClientRect(), px = e.clientX - r.left;
    if (px < P.l || px > W - P.r) { tip.hidden = true; cur.setAttribute("visibility", "hidden"); return; }
    const i = Math.round((px - P.l) / (W - P.l - P.r) * n), s = xs[i];
    cur.setAttribute("x1", X(s)); cur.setAttribute("x2", X(s)); cur.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.innerHTML = `<b>${fmt0(s)}</b> <span class="muted">(${((s / A.S0 - 1) * 100).toFixed(1)}%)</span><br>` +
      series.map(sr => `<span class="rk-k ${sr.c}"></span>${sr.c === "exp" ? "Expiry" : sr.c === "today" ? "Today" : `+${Math.round(day)}d`} <b class="${pn(sr.y[i])}">${rsS(sr.y[i])}</b>`).join("<br>");
    tip.style.left = Math.min(px + 12, W - 150) + "px"; tip.style.top = "8px";
  };
  svg.onmouseleave = () => { tip.hidden = true; cur.setAttribute("visibility", "hidden"); };
}
