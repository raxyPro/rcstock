async function fetchJSON(url) {
  const r = await fetch(url);
  const j = await r.json();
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

  if (!rows || rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="15" class="text-muted">No option chain data found for selection.</td></tr>`;
    return;
  }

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

    const tr = document.createElement("tr");

    // ✅ highlight ATM strike row
    if (atm_strike !== null && atm_strike !== undefined && Number(stk) === Number(atm_strike)) {
      tr.classList.add("table-warning", "atm-row"); // bootstrap highlight + bold
    }

    tr.innerHTML = `
      <td class="text-end num">${fmtInt(ce_oi)}</td>
      <td class="text-end num">${fmtInt(ce_chg)}</td>
      <td class="text-end num">${fmtInt(ce_nt)}</td>
      <td class="text-end num">${fmtPrice(ce_opn)}</td>
      <td class="text-end num">${fmtPrice(ce_hgh)}</td>
      <td class="text-end num">${fmtPrice(ce_low)}</td>
      <td class="text-end num">${fmtPrice(ce_cls)}</td>
      <td class="text-end fw-semibold num">${fmtPrice(stk)}</td>
      <td class="text-end num">${fmtPrice(pe_cls)}</td>
      <td class="text-end num">${fmtPrice(pe_low)}</td>
      <td class="text-end num">${fmtPrice(pe_hgh)}</td>
      <td class="text-end num">${fmtPrice(pe_opn)}</td>
      <td class="text-end num">${fmtInt(pe_nt)}</td>
      <td class="text-end num">${fmtInt(pe_chg)}</td>
      <td class="text-end num">${fmtInt(pe_oi)}</td>
    `;
    tbody.appendChild(tr);
  }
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

  document.getElementById("chainMeta").textContent =
    `Sym: ${sym} | Expiry: ${expdt} | Date: ${dt} | Cash Open: ${j.cash_open ?? ""} | ATM: ${j.atm_strike ?? ""} | Rows: ${j.rows.length}`;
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
  });
  expSel.addEventListener("change", async () => {
    document.getElementById("ocDt").value = "";
    await loadOcDates(symSel.value, expSel.value);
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

});
