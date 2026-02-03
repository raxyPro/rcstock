async function parseJsonResponse(r) {
  const contentType = r.headers.get("content-type") || "";
  const text = await r.text();
  if (!contentType.includes("application/json")) {
    const preview = text ? text.slice(0, 200) : "";
    const status = `HTTP ${r.status}`;
    throw new Error(`Expected JSON but got ${contentType || "unknown"} (${status}). ${preview}`.trim());
  }
  let j;
  try {
    j = text ? JSON.parse(text) : {};
  } catch (err) {
    throw new Error(`Invalid JSON response (HTTP ${r.status}).`);
  }
  return j;
}

async function fetchJSON(url) {
  const r = await fetch(url);
  const j = await parseJsonResponse(r);
  if (!j.ok) throw new Error(j.error || "API error");
  return j;
}

function renderCandle(sym, rows) {
  const dt = rows.map(x => x.dt);
  const opn = rows.map(x => x.opn);
  const hgh = rows.map(x => x.hgh);
  const low = rows.map(x => x.low);
  const cls = rows.map(x => x.cls);

  const trace = {
    type: "candlestick",
    x: dt,
    open: opn,
    high: hgh,
    low: low,
    close: cls,
    name: sym
  };

  const layout = {
    margin: {l: 40, r: 20, t: 20, b: 40},
    xaxis: {rangeslider: {visible: false}},
    yaxis: {fixedrange: false},
  };

  Plotly.newPlot("chart", [trace], layout, {responsive: true});
}

let lastCash = null;
let lastOcRequest = null;
let lastChainRows = [];

function num(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function fmt2(v) {
  const n = num(v);
  if (n == null) return "-";
  return n.toFixed(2);
}

function fmtPrice(v) {
  const n = num(v);
  if (n == null) return "-";
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  }).format(n);
}

function fmtInt(v) {
  const n = num(v);
  if (n == null) return "-";
  return new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 0
  }).format(n);
}

function fmtOI(v) {
  const n = num(v);
  if (n == null) return "-";
  return `${Math.round(n / 1000)}k`;
}

function fmtPct(v) {
  const n = num(v);
  if (n == null) return "-";
  return `${n.toFixed(2)}%`;
}

function pickNearestDateIndex(dates) {
  if (!Array.isArray(dates) || dates.length === 0) return -1;
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  let bestFutureIdx = -1;
  let bestFutureDiff = Infinity;
  let bestPastIdx = -1;
  let bestPastDiff = Infinity;

  for (let i = 0; i < dates.length; i++) {
    const t = Date.parse(dates[i]);
    if (Number.isNaN(t)) continue;
    const diff = t - today.getTime();
    if (diff >= 0 && diff < bestFutureDiff) {
      bestFutureDiff = diff;
      bestFutureIdx = i;
    } else if (diff < 0 && Math.abs(diff) < bestPastDiff) {
      bestPastDiff = Math.abs(diff);
      bestPastIdx = i;
    }
  }

  return bestFutureIdx !== -1 ? bestFutureIdx : bestPastIdx;
}

function populateExpirySelect(expSel, dates) {
  expSel.innerHTML = `<option value="">-- select --</option>`;
  for (const d of dates || []) {
    const opt = document.createElement("option");
    opt.value = d;
    opt.textContent = d;
    expSel.appendChild(opt);
  }
  const idx = pickNearestDateIndex(dates || []);
  if (idx !== -1) {
    expSel.selectedIndex = idx + 1; // +1 for placeholder
  }
}

function setChainTable(rows, atm_strike) {
  const tbody = document.querySelector("#chainTable tbody");
  tbody.innerHTML = "";
  lastChainRows = rows || [];

  if (!rows || rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="17" class="text-muted">No option chain data found for selection.</td></tr>`;
    return;
  }

  const maxOiFor = (key) => {
    let best = null;
    for (const r of rows) {
      const v = num(r[key]);
      if (v == null) continue;
      if (best == null || v > best) best = v;
    }
    return best;
  };
  const maxCeOi = maxOiFor("CE_oi");
  const maxPeOi = maxOiFor("PE_oi");

  for (const r of rows) {
    const ce_opn = r.CE_opn ?? "";
    const ce_hgh = r.CE_hgh ?? "";
    const ce_low = r.CE_low ?? "";
    const ce_cls = r.CE_cls ?? "";
    const ce_oi  = r.CE_oi ?? "";
    const ce_chg = r.CE_chg_oi ?? "";
    const ce_nt  = r.CE_notrn ?? "";
    const stk    = r.stk ?? "";
    const pe_nt  = r.PE_notrn ?? "";
    const pe_chg = r.PE_chg_oi ?? "";
    const pe_oi  = r.PE_oi ?? "";
    const pe_cls = r.PE_cls ?? "";
    const pe_low = r.PE_low ?? "";
    const pe_hgh = r.PE_hgh ?? "";
    const pe_opn = r.PE_opn ?? "";

    const ceOiClass = num(ce_oi) != null && num(ce_oi) === maxCeOi ? "oi-top" : "";
    const peOiClass = num(pe_oi) != null && num(pe_oi) === maxPeOi ? "oi-top" : "";

    const tr = document.createElement("tr");

    // ✅ highlight ATM strike row
    if (atm_strike !== null && atm_strike !== undefined && Number(stk) === Number(atm_strike)) {
      tr.classList.add("table-warning", "atm-row"); // bootstrap highlight + bold
    }

    tr.innerHTML = `
      <td class="text-end num ${ceOiClass}">${fmtOI(ce_oi)}</td>
      <td class="text-end num">${fmtInt(ce_chg)}</td>
      <td class="text-end num">${fmtInt(ce_nt)}</td>
      <td class="text-end num">${fmtPrice(ce_opn)}</td>
      <td class="text-end num">${fmtPrice(ce_hgh)}</td>
      <td class="text-end num">${fmtPrice(ce_low)}</td>
      <td class="text-end num">${fmtPrice(ce_cls)}</td>
      <td class="text-center">
        <div class="btn-group" role="group">
          <button type="button" class="btn btn-sm btn-outline-success oc-trade-btn" data-side="BUY" data-opt="CE" data-stk="${stk}" title="Buy Open">+</button>
          <button type="button" class="btn btn-sm btn-outline-danger oc-trade-btn" data-side="SELL" data-opt="CE" data-stk="${stk}" title="Sell Open">-</button>
        </div>
      </td>
      <td class="text-end fw-semibold num">${fmtPrice(stk)}</td>
      <td class="text-end num">${fmtPrice(pe_cls)}</td>
      <td class="text-end num">${fmtPrice(pe_low)}</td>
      <td class="text-end num">${fmtPrice(pe_hgh)}</td>
      <td class="text-end num">${fmtPrice(pe_opn)}</td>
      <td class="text-end num">${fmtInt(pe_nt)}</td>
      <td class="text-end num">${fmtInt(pe_chg)}</td>
      <td class="text-end num ${peOiClass}">${fmtOI(pe_oi)}</td>
      <td class="text-center">
        <div class="btn-group" role="group">
          <button type="button" class="btn btn-sm btn-outline-success oc-trade-btn" data-side="BUY" data-opt="PE" data-stk="${stk}" title="Buy Open">+</button>
          <button type="button" class="btn btn-sm btn-outline-danger oc-trade-btn" data-side="SELL" data-opt="PE" data-stk="${stk}" title="Sell Open">-</button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  }
}

function fmtDow(d) {
  if (!d) return "";
  const t = Date.parse(d);
  if (Number.isNaN(t)) return "";
  return new Date(t).toLocaleDateString("en-IN", { weekday: "short" });
}

function setOcHeader(expdt, dt) {
  const h = document.getElementById("ocHeader");
  if (!h) return;
  if (!expdt && !dt) {
    h.textContent = "Option Chain";
    return;
  }
  const expLabel = expdt ? `Expiry: ${expdt} (${fmtDow(expdt)})` : "Expiry: -";
  const dtLabel = dt ? `Date: ${dt} (${fmtDow(dt)})` : "Date: -";
  h.textContent = `Option Chain | ${expLabel} | ${dtLabel}`;
}

async function loadOcDates(sym, expdt) {
  const sel = document.getElementById("ocDt");
  sel.innerHTML = `<option value="">-- select --</option>`;
  if (!sym || !expdt) return;
  const j = await fetchJSON(
    `/api/oc_dates?sym=${encodeURIComponent(sym)}&expdt=${encodeURIComponent(expdt)}`
  );
  for (const d of j.dates) {
    const opt = document.createElement("option");
    opt.value = d;
    opt.textContent = d;
    sel.appendChild(opt);
  }
}

async function loadExpiries(sym) {
  const expSel = document.getElementById("expdt");
  const j = await fetchJSON(`/api/expiries?sym=${encodeURIComponent(sym)}`);
  populateExpirySelect(expSel, j.expiries || []);
}

async function loadChart(sym) {
  document.getElementById("chartCard").classList.remove("d-none");
  document.getElementById("chartTitle").textContent = `Daily Chart - ${sym}`;
  const j = await fetchJSON(`/api/eod?sym=${encodeURIComponent(sym)}`);
  renderCandle(sym, j.data);

  const meta = document.getElementById("meta");
  meta.textContent = `Bars: ${j.data.length}`;
}

async function loadOptionChain(sym, expdt, dt, count, minPrice) {
  const url =
    `/api/optionchain?sym=${encodeURIComponent(sym)}` +
    `&expdt=${encodeURIComponent(expdt)}` +
    `&dt=${encodeURIComponent(dt)}` +
    `&count=${encodeURIComponent(count)}` +
    `&min_price=${encodeURIComponent(minPrice)}`;

  const j = await fetchJSON(url);

  // ✅ pass ATM strike to highlight
  setChainTable(j.rows, j.atm_strike);
  await loadIntradayTrades(sym, expdt, dt);

  document.getElementById("chainMeta").textContent =
    `Sym: ${sym} | Expiry: ${expdt} | Date: ${dt} | Cash Open: ${j.cash_open ?? ""} | ATM: ${j.atm_strike ?? ""} | Rows: ${j.rows.length}`;
}

async function createIntradayTrade(payload) {
  const r = await fetch("/api/trades/intraday/create", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload)
  });
  const j = await parseJsonResponse(r);
  if (!j.ok) throw new Error(j.error || "API error");
  return j;
}

async function deleteIntradayTrade(id) {
  const r = await fetch("/api/trades/intraday/delete", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({ id })
  });
  const j = await parseJsonResponse(r);
  if (!j.ok) throw new Error(j.error || "API error");
  return j;
}

async function clearIntradayTrades(payload) {
  const r = await fetch("/api/trades/intraday/clear", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload)
  });
  const j = await parseJsonResponse(r);
  if (!j.ok) throw new Error(j.error || "API error");
  return j;
}

async function loadIntradayTrades(sym, expdt, dt) {
  const tbody = document.querySelector("#tradesTable tbody");
  const totalEl = document.getElementById("tradesTotal");
  if (!sym || !expdt || !dt) {
    tbody.innerHTML = `<tr><td colspan="11" class="text-muted">Select stock + expiry + date and click Option Chain.</td></tr>`;
    totalEl.textContent = "-";
    return;
  }
  const j = await fetchJSON(
    `/api/trades/intraday?dt=${encodeURIComponent(dt)}&sym=${encodeURIComponent(sym)}&expdt=${encodeURIComponent(expdt)}`
  );
  const trades = j.trades || [];
  tbody.innerHTML = "";
  if (trades.length === 0) {
    tbody.innerHTML = `<tr><td colspan="11" class="text-muted">No trades yet.</td></tr>`;
    totalEl.textContent = "-";
    return;
  }

  let total = 0;
  for (const t of trades) {
    total += Number(t.pl || 0);
    const tr = document.createElement("tr");
    const pl = Number(t.pl || 0);
    const plClass = pl >= 0 ? "text-success" : "text-danger";
    const qtyUnits = Number(t.qty_lots || 0) * Number(t.lot_size || 0);
    tr.innerHTML = `
      <td>${t.dt || "-"}</td>
      <td>${t.side}</td>
      <td>${t.opt}</td>
      <td class="text-end num">${fmtPrice(t.stk)}</td>
      <td class="text-end num">${fmtInt(t.qty_lots)}</td>
      <td class="text-end num">${fmtInt(qtyUnits)}</td>
      <td class="text-end num">${fmtPrice(t.entry_price)}</td>
      <td class="text-end num">${fmtPrice(t.exit_price)}</td>
      <td class="text-end num ${plClass}">${fmtPrice(pl)}</td>
      <td class="text-end num ${plClass}">${fmtPct(t.pl_pct)}</td>
      <td class="text-end">
        <button type="button" class="btn btn-sm btn-outline-danger trade-del-btn" data-id="${t.id}" title="Delete trade">&times;</button>
      </td>
    `;
    tbody.appendChild(tr);
  }
  const totalClass = total >= 0 ? "text-success" : "text-danger";
  totalEl.className = `text-end fw-semibold ${totalClass}`;
  totalEl.textContent = fmtPrice(total);
}

function setCashMeta(data) {
  const wrap = document.getElementById("cashMeta");
  wrap.innerHTML = "";
  if (!data) return;
  lastCash = data;
  const items = [
    ["Date", data.dt ?? "-"],
    ["Open", fmtPrice(data.opn)],
    ["High", fmtPrice(data.hgh)],
    ["Low", fmtPrice(data.low)],
    ["Close", fmtPrice(data.cls)],
    ["Volume", fmtInt(data.vol)],
    ["Chg", fmtPrice(data.chg)],
    ["Chg %", data.chg_pct != null ? fmtPrice(data.chg_pct) + "%" : "-"],
  ];
  for (const [label, value] of items) {
    const chip = document.createElement("div");
    chip.className = "px-2 py-1 border rounded-3 bg-white";
    chip.innerHTML = `<span class="text-muted">${label}:</span> <span class="fw-semibold num">${value}</span>`;
    wrap.appendChild(chip);
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  const symSel = document.getElementById("sym");
  const expSel = document.getElementById("expdt");
  const ocDtSel = document.getElementById("ocDt");
  const ocFilters = document.getElementById("ocFilters");
  const ocCountSel = document.getElementById("ocCount");
  const minPriceSel = document.getElementById("minPrice");
  const btn = document.getElementById("btnChain");
  const chartCard = document.getElementById("chartCard");
  const btnChartToggle = document.getElementById("btnChartToggle");
  const btnTradesClear = document.getElementById("btnTradesClear");
  const expiryCache = new Map();

  // initial load
  // default to NIFTY if present
  if ([...symSel.options].some(o => o.value === "NIFTY")) {
    symSel.value = "NIFTY";
  }
  const all = await fetchJSON("/api/expiries/all");
  Object.entries(all.expiries || {}).forEach(([sym, exps]) => {
    expiryCache.set(sym, exps || []);
  });
  const initial = expiryCache.get(symSel.value) || [];
  populateExpirySelect(expSel, initial);
  // Fallback: if cache had no expiries for default sym, fetch directly
  if (expSel.options.length <= 1 && symSel.value) {
    await loadExpiries(symSel.value);
  }
  setChainTable([], null);
  await loadOcDates(symSel.value, expSel.value);




btn.addEventListener("click", async () => {
  const sym = symSel.value;
  const expdt = expSel.value;
  const dt = ocDtSel.value;
  const count = ocCountSel.value;
  const minPrice = minPriceSel.value;

  if (!expdt) {
    alert("Please select expiry date first.");
    return;
  }
  if (!dt) {
    alert("Please select option chain date.");
    return;
  }

  setOcHeader(expdt, dt);
  ocFilters.classList.remove("d-none");

  // 1) cash for same dt
  const cash = await fetchJSON(`/api/cash?sym=${encodeURIComponent(sym)}&dt=${encodeURIComponent(dt)}`);
  setCashMeta(cash.data);

  // 2) option chain with filters
  await loadOptionChain(sym, expdt, dt, count, minPrice);
  lastOcRequest = { sym, expdt, dt };
});



  symSel.addEventListener("change", async () => {
    const sym = symSel.value;
    const cached = expiryCache.get(sym) || [];
    populateExpirySelect(expSel, cached);
    setChainTable([], null);

    document.getElementById("chainMeta").textContent = "";
    document.getElementById("cashMeta").innerHTML = "";
    ocFilters.classList.add("d-none");
    lastOcRequest = null;
    await loadOcDates(sym, expSel.value);
    if (ocDtSel.value && expSel.value) {
      await loadIntradayTrades(symSel.value, expSel.value, ocDtSel.value);
    } else {
      await loadIntradayTrades(null, null, null);
    }
  });
  expSel.addEventListener("change", async () => {
    document.getElementById("ocDt").value = "";
    await loadOcDates(symSel.value, expSel.value);
    await loadIntradayTrades(null, null, null);
  });
  ocDtSel.addEventListener("change", async () => {
    const sym = symSel.value;
    const expdt = expSel.value;
    const dt = ocDtSel.value;
    if (!sym || !expdt || !dt) return;
    const count = ocCountSel.value;
    const minPrice = minPriceSel.value;

    setOcHeader(expdt, dt);
    ocFilters.classList.remove("d-none");

    const cash = await fetchJSON(`/api/cash?sym=${encodeURIComponent(sym)}&dt=${encodeURIComponent(dt)}`);
    setCashMeta(cash.data);

    await loadOptionChain(sym, expdt, dt, count, minPrice);
    lastOcRequest = { sym, expdt, dt };
  });
  const refetchIfReady = async () => {
    if (!lastOcRequest) return;
    const { sym, expdt, dt } = lastOcRequest;
    const count = ocCountSel.value;
    const minPrice = minPriceSel.value;
    await loadOptionChain(sym, expdt, dt, count, minPrice);
  };
  ocCountSel.addEventListener("change", refetchIfReady);
  minPriceSel.addEventListener("change", refetchIfReady);
document.getElementById("btnChart").addEventListener("click", async () => {
  const sym = symSel.value;
  if (chartCard.classList.contains("d-none")) {
    chartCard.classList.remove("d-none");
    await loadChart(sym);
  } else {
    chartCard.classList.add("d-none");
  }

});
btnChartToggle.addEventListener("click", () => {
  chartCard.classList.add("d-none");
});

btnTradesClear.addEventListener("click", async () => {
  const sym = symSel.value;
  const expdt = expSel.value;
  const dt = ocDtSel.value;
  if (!sym || !expdt || !dt) {
    alert("Please select stock, expiry, and option chain date first.");
    return;
  }
  if (!confirm("Clear all trades for selected date?")) return;
  try {
    await clearIntradayTrades({ sym, expdt, dt });
    await loadIntradayTrades(sym, expdt, dt);
  } catch (err) {
    alert(err.message || "Failed to clear trades");
  }
});

// intraday trade buttons (event delegation)
document.querySelector("#chainTable tbody").addEventListener("click", async (e) => {
  const btnTrade = e.target.closest(".oc-trade-btn");
  if (!btnTrade) return;
  const sym = symSel.value;
  const expdt = expSel.value;
  const dt = ocDtSel.value;
  if (!expdt || !dt) {
    alert("Please select expiry date and option chain date first.");
    return;
  }
  const payload = {
    dt,
    sym,
    expdt,
    opt: btnTrade.getAttribute("data-opt"),
    stk: btnTrade.getAttribute("data-stk"),
    side: btnTrade.getAttribute("data-side"),
    qty: 1
  };
  try {
    await createIntradayTrade(payload);
    await loadIntradayTrades(sym, expdt, dt);
  } catch (err) {
    alert(err.message || "Failed to create trade");
  }
});

// intraday trade delete buttons
document.querySelector("#tradesTable tbody").addEventListener("click", async (e) => {
  const btnDel = e.target.closest(".trade-del-btn");
  if (!btnDel) return;
  const id = btnDel.getAttribute("data-id");
  if (!id) return;
  if (!confirm("Delete this trade?")) return;
  const sym = symSel.value;
  const expdt = expSel.value;
  const dt = ocDtSel.value;
  try {
    await deleteIntradayTrade(id);
    await loadIntradayTrades(sym, expdt, dt);
  } catch (err) {
    alert(err.message || "Failed to delete trade");
  }
});

});
