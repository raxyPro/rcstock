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

function num(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function fmt2(v) {
  const n = num(v);
  if (n == null) return "-";
  return n.toFixed(2);
}

function setChainTable(rows) {
  const tbody = document.querySelector("#chainTable tbody");
  tbody.innerHTML = "";

  if (!rows || rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="15" class="text-muted">No option chain data found for selection.</td></tr>`;
    return;
  }

  const strikes = rows
    .map(r => num(r.stk ?? r.stk))
    .filter(v => v != null);
  const cashOpn = lastCash ? num(lastCash.opn) : null;
  const cashCls = lastCash ? num(lastCash.cls) : null;
  const nearestStrike = (target) => {
    if (target == null || strikes.length === 0) return null;
    let best = strikes[0];
    let bestDiff = Math.abs(strikes[0] - target);
    for (let i = 1; i < strikes.length; i++) {
      const d = Math.abs(strikes[i] - target);
      if (d < bestDiff) {
        bestDiff = d;
        best = strikes[i];
      }
    }
    return best;
  };
  const matchOpn = nearestStrike(cashOpn);
  const matchCls = nearestStrike(cashCls);

  const filterSel = document.getElementById("strikeFilter");
  const filterVal = filterSel ? filterSel.value : "10";
  let filtered = rows;
  if (filterVal !== "all") {
    const count = Math.max(1, parseInt(filterVal, 10) || 10);
    const centerTarget = cashCls != null ? cashCls : (cashOpn != null ? cashOpn : null);
    const centerStrike = nearestStrike(centerTarget) ?? (strikes.length ? strikes[Math.floor(strikes.length / 2)] : null);
    if (centerStrike != null) {
      const sorted = rows.slice().sort((a, b) => (num(a.stk) ?? 0) - (num(b.stk) ?? 0));
      const idx = sorted.findIndex(r => num(r.stk) === centerStrike);
      const half = Math.floor(count / 2);
      const start = Math.max(0, idx - half);
      const end = Math.min(sorted.length, start + count);
      filtered = sorted.slice(start, end);
    }
  }

  // Display a compact chain: CE opn/hgh/low/cls/oi/chg_oi/notrn | Strike | PE notrn/chg_oi/oi/cls/low/hgh/opn
  for (const r of filtered) {
    const ce_opn = r.CE_opn ?? "";
    const ce_hgh = r.CE_hgh ?? "";
    const ce_low = r.CE_low ?? "";
    const ce_cls = r.CE_cls ?? "";
    const ce_oi = r.CE_oi ?? "";
    const ce_chg = r.CE_chg_oi ?? "";
    const ce_notrn = r.CE_notrn ?? "";
    const stk = r.stk ?? "";
    const pe_notrn = r.PE_notrn ?? "";
    const pe_chg = r.PE_chg_oi ?? "";
    const pe_oi = r.PE_oi ?? "";
    const pe_cls = r.PE_cls ?? "";
    const pe_low = r.PE_low ?? "";
    const pe_hgh = r.PE_hgh ?? "";
    const pe_opn = r.PE_opn ?? "";
    const strikeVal = num(stk);
    const matchStrike = strikeVal != null && (strikeVal === matchOpn || strikeVal === matchCls);

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="text-end">${ce_opn}</td>
      <td class="text-end">${ce_hgh}</td>
      <td class="text-end">${ce_low}</td>
      <td class="text-end oc-close">${ce_cls}</td>
      <td class="text-end">${ce_oi}</td>
      <td class="text-end">${ce_chg}</td>
      <td class="text-end">${ce_notrn}</td>
      <td class="text-end fw-semibold oc-strike${matchStrike ? " oc-strike-match" : ""}">${stk}</td>
      <td class="text-end">${pe_notrn}</td>
      <td class="text-end">${pe_chg}</td>
      <td class="text-end">${pe_oi}</td>
      <td class="text-end oc-close">${pe_cls}</td>
      <td class="text-end">${pe_low}</td>
      <td class="text-end">${pe_hgh}</td>
      <td class="text-end">${pe_opn}</td>
    `;
    tbody.appendChild(tr);
  }
}

async function loadExpiries(sym) {
  const expSel = document.getElementById("expdt");
  expSel.innerHTML = `<option value="">-- select --</option>`;

  const j = await fetchJSON(`/api/expiries?sym=${encodeURIComponent(sym)}`);
  for (const d of j.expiries) {
    const opt = document.createElement("option");
    opt.value = d;
    opt.textContent = d;
    expSel.appendChild(opt);
  }
}

async function loadChart(sym) {
  document.getElementById("chartCard").classList.remove("d-none");
  document.getElementById("chartTitle").textContent = `Daily Chart - ${sym}`;
  const j = await fetchJSON(`/api/eod?sym=${encodeURIComponent(sym)}`);
  renderCandle(sym, j.data);

  const meta = document.getElementById("meta");
  meta.textContent = `Bars: ${j.data.length}`;
}

async function loadAllForSym(sym) {
  // 1) chart
  await loadChart(sym);
  // 2) expiries
  await loadExpiries(sym);
  // 3) reset chain table
  setChainTable([]);
  document.getElementById("chainMeta").textContent = "";
}

async function loadOptionChain(sym, expdt, dt) {
  const j = await fetchJSON(`/api/optionchain?sym=${encodeURIComponent(sym)}&expdt=${encodeURIComponent(expdt)}&dt=${encodeURIComponent(dt)}`);
  window.__lastChainRows = j.rows || [];
  setChainTable(window.__lastChainRows);
  document.getElementById("chainMeta").textContent =
    `Sym: ${sym} | Expiry: ${expdt} | Date: ${dt} | Strikes: ${j.rows.length}`;
}

async function loadFoDates(sym, expdt) {
  const dtSel = document.getElementById("dt");
  dtSel.innerHTML = `<option value="">-- select --</option>`;
  if (!expdt) return;
  const j = await fetchJSON(`/api/fo_dates?sym=${encodeURIComponent(sym)}&expdt=${encodeURIComponent(expdt)}`);
  for (const d of j.dates) {
    const opt = document.createElement("option");
    opt.value = d;
    opt.textContent = d;
    dtSel.appendChild(opt);
  }
  if (dtSel.options.length > 1) {
    dtSel.selectedIndex = dtSel.options.length - 1; // latest date
  }
}

function setCashMeta(data) {
  const wrap = document.getElementById("cashMeta");
  wrap.innerHTML = "";
  if (!data) return;
  lastCash = data;
  const items = [
    ["Date", data.dt ?? "-"],
    ["Open", fmt2(data.opn)],
    ["High", fmt2(data.hgh)],
    ["Low", fmt2(data.low)],
    ["Close", fmt2(data.cls)],
    ["Volume", data.vol ?? "-"],
    ["Chg", fmt2(data.chg)],
    ["Chg %", data.chg_pct != null ? fmt2(data.chg_pct) + "%" : "-"],
  ];
  for (const [label, value] of items) {
    const chip = document.createElement("div");
    chip.className = "px-2 py-1 border rounded-3 bg-white";
    chip.innerHTML = `<span class="text-muted">${label}:</span> <span class="fw-semibold">${value}</span>`;
    wrap.appendChild(chip);
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  const symSel = document.getElementById("sym");
  const expSel = document.getElementById("expdt");
  const dtSel = document.getElementById("dt");
  const btn = document.getElementById("btnChain");
  const chartCard = document.getElementById("chartCard");
  const btnChartToggle = document.getElementById("btnChartToggle");
  const strikeFilter = document.getElementById("strikeFilter");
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
  expSel.innerHTML = `<option value="">-- select --</option>`;
  for (const d of initial) {
    const opt = document.createElement("option");
    opt.value = d;
    opt.textContent = d;
    expSel.appendChild(opt);
  }
  if (expSel.options.length > 1) {
    expSel.selectedIndex = 1; // first expiry after placeholder
  }
  await loadFoDates(symSel.value, expSel.value);
  setChainTable([]);



  btn.addEventListener("click", async () => {
    const sym = symSel.value;
    const expdt = expSel.value;
    const dt = dtSel.value;
    if (!expdt || !dt) {
      alert("Please select expiry date and date first.");
      return;
    }
    const cash = await fetchJSON(`/api/cash?sym=${encodeURIComponent(sym)}`);
    setCashMeta(cash.data);
    await loadOptionChain(sym, expdt, dt);
  });
  symSel.addEventListener("change", async () => {
    const sym = symSel.value;
    const cached = expiryCache.get(sym) || [];
    expSel.innerHTML = `<option value="">-- select --</option>`;
    for (const d of cached) {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      expSel.appendChild(opt);
    }
    await loadFoDates(sym, expSel.value);
    setChainTable([]);
    document.getElementById("chainMeta").textContent = "";
  });
  expSel.addEventListener("change", async () => {
    const sym = symSel.value;
    const expdt = expSel.value;
    await loadFoDates(sym, expdt);
  });
  strikeFilter.addEventListener("change", () => {
    const tableRows = window.__lastChainRows || [];
    setChainTable(tableRows);
  });
document.getElementById("btnChart").addEventListener("click", async () => {
  const sym = symSel.value;
  await loadChart(sym);
  await loadExpiries(sym);
  setChainTable([]);
});
btnChartToggle.addEventListener("click", () => {
  chartCard.classList.add("d-none");
});

});
