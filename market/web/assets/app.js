/* rcstock market: one-click symbol copy + candlestick chart (daily / weekly / monthly).
   Charts use TradingView Lightweight Charts (assets/vendor, Apache-2.0). */
(function () {
  "use strict";

  // ------------------------------------------------------------ copy symbol
  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
      const ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (e2) { ok = false; }
      ta.remove();
      return ok;
    }
  }
  const live = document.createElement("div");
  live.className = "sr-only"; live.setAttribute("aria-live", "polite");
  document.addEventListener("DOMContentLoaded", () => document.body.appendChild(live));

  document.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("[data-copy]");
    if (!btn) return;
    ev.preventDefault();
    const sym = btn.dataset.copy;
    const ok = await copyText(sym);
    btn.classList.add(ok ? "done" : "fail");
    btn.title = ok ? "Copied " + sym : "Copy failed";
    live.textContent = ok ? sym + " copied" : "Could not copy " + sym;
    setTimeout(() => { btn.classList.remove("done", "fail"); btn.title = "Copy " + sym; }, 1400);
  });

  // ------------------------------------------------------------ chart
  const TF_NAMES = { D: "Daily", W: "Weekly", M: "Monthly" };
  const VISIBLE = { D: 160, W: 130, M: 96 };
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const fmt = (v, dp = 2) => (v === null || v === undefined || isNaN(v)) ? "–"
    : Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  const savedTf = () => { try { return localStorage.getItem("rc.tf") || "D"; } catch (e) { return "D"; } };
  const saveTf = (tf) => { try { localStorage.setItem("rc.tf", tf); } catch (e) { /* storage blocked */ } };
  const savedSmas = () => {
    try { const v = localStorage.getItem("rc.smas"); return new Set(v === null ? ["50"] : v.split(",").filter(Boolean)); }
    catch (e) { return new Set(["50"]); }
  };
  const saveSmas = (set) => { try { localStorage.setItem("rc.smas", [...set].join(",")); } catch (e) { /* storage blocked */ } };

  class ChartView {
    constructor(root) {
      this.root = root;
      this.el = root.querySelector(".cv-chart");
      this.legend = root.querySelector(".cv-legend");
      this.status = root.querySelector(".cv-status");
      this.tabs = [...root.querySelectorAll("[data-tf]")];
      this.tabs.forEach((t) => t.addEventListener("click", () => this.load(this.sym, t.dataset.tf, this.asof, this.ex)));
      this.smaBox = root.querySelector(".cv-smas");
      this.smaOn = savedSmas();
      this.smaBox.addEventListener("click", (ev) => {
        const b = ev.target.closest("[data-sma]");
        if (b) this.toggleSma(b.dataset.sma);
      });
      this.chart = null;
      this.req = 0;
    }

    build() {
      const LW = window.LightweightCharts;
      if (!LW) { this.status.textContent = "The chart library did not load."; return false; }
      if (this.chart) return true;
      const ink = css("--ink"), muted = css("--muted"), rule = css("--rule"), panel = css("--panel");
      this.colors = { gain: css("--gain"), loss: css("--loss"), accent: css("--accent"), ink, muted,
                      sma: { 20: css("--sma20"), 50: css("--accent"), 100: css("--sma100"), 200: css("--loss") } };
      this.chart = LW.createChart(this.el, {
        autoSize: true,
        layout: { background: { color: panel }, textColor: muted, fontFamily: getComputedStyle(document.body).fontFamily,
                  panes: { separatorColor: rule } },
        grid: { vertLines: { color: rule + "66" }, horzLines: { color: rule + "66" } },
        // candles fill the price area (small gaps top and bottom; volume sits in the bottom 10%)
        rightPriceScale: { borderColor: rule, scaleMargins: { top: 0.04, bottom: 0.11 } },
        timeScale: { borderColor: rule, rightOffset: 4 },
        crosshair: { mode: LW.CrosshairMode.Normal },
        localization: { locale: "en-IN", priceFormatter: (p) => fmt(p) },
      });
      this.candles = this.chart.addSeries(LW.CandlestickSeries, {
        upColor: this.colors.gain, downColor: this.colors.loss, borderVisible: false,
        wickUpColor: this.colors.gain, wickDownColor: this.colors.loss, priceLineVisible: false,
      });
      this.volume = this.chart.addSeries(LW.HistogramSeries, {
        priceScaleId: "vol", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false,
      });
      this.chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.9, bottom: 0 }, visible: false });
      this.smaSeries = {};
      this.rsi = this.chart.addSeries(LW.LineSeries, { color: this.colors.accent, lineWidth: 1.5, priceLineVisible: false,
                                                       lastValueVisible: true }, 1);
      this.rsi.createPriceLine({ price: 70, color: muted, lineStyle: 2, lineWidth: 1, axisLabelVisible: false });
      this.rsi.createPriceLine({ price: 30, color: muted, lineStyle: 2, lineWidth: 1, axisLabelVisible: false });
      this.rsi.createPriceLine({ price: 50, color: rule, lineStyle: 3, lineWidth: 1, axisLabelVisible: false });
      const panes = this.chart.panes();
      if (panes[1]) { panes[0].setStretchFactor(4.5); panes[1].setStretchFactor(1); }   // price pane ~82% of the height
      this.markers = LW.createSeriesMarkers(this.candles, []);
      this.chart.subscribeCrosshairMove((p) => {            // at most one legend update per frame, and only when the bar changes
        const t = p && p.time ? p.time : null;
        if (t === this.lastTime && this.legend.childElementCount) return;
        this.nextTime = t;
        if (this.frame) return;
        this.frame = requestAnimationFrame(() => { this.frame = 0; this.showLegend(this.nextTime); });
      });
      return true;
    }

    async load(sym, tf, asof, ex) {
      if (!sym) return;
      this.sym = sym; this.tf = tf || "D"; this.asof = asof || ""; this.ex = ex || "";
      saveTf(this.tf);
      this.tabs.forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.tf === this.tf)));
      if (!this.build()) return;
      const my = ++this.req;
      this.root.classList.add("loading");
      this.status.textContent = "Loading " + TF_NAMES[this.tf].toLowerCase() + " chart…";
      let data;
      try {
        const q = { s: sym, tf: this.tf, d: this.asof };
        if (this.ex === "BSE") q.ex = "BSE";
        const r = await fetch("chart.php?" + new URLSearchParams(q));
        data = await r.json();
        if (!r.ok) throw new Error(data.error || r.statusText);
      } catch (e) {
        if (my === this.req) { this.status.textContent = "Could not load the chart: " + e.message; this.root.classList.remove("loading"); }
        return;
      }
      if (my !== this.req) return;                 // a newer request won
      const ext = this.root.closest("dialog") && this.root.closest("dialog").querySelector(".cb-ext");
      if (ext) { if (data.screener) { ext.href = data.screener; ext.hidden = false; } else { ext.hidden = true; } }
      this.data = data;
      this.byTime = new Map(data.bars.map((b, i) => [b.t, i]));
      this.candles.setData(data.bars.map((b) => ({ time: b.t, open: b.o, high: b.h, low: b.l, close: b.c })));
      this.volume.setData(data.bars.map((b) => ({ time: b.t, value: b.v,
        color: (b.c >= b.o ? this.colors.gain : this.colors.loss) + "55" })));
      Object.values(this.smaSeries).forEach((s) => this.chart.removeSeries(s));
      this.smaSeries = {};
      for (const [n, vals] of Object.entries(data.sma)) {
        const s = this.chart.addSeries(window.LightweightCharts.LineSeries, {
          color: this.colors.sma[n] || this.colors.muted, lineWidth: n === "200" || n === "100" ? 1 : 1.5,
          lineStyle: n === "200" ? 2 : 0, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
          visible: this.smaOn.has(n),
        });
        s.setData(vals.map((v, i) => (v === null ? { time: data.bars[i].t } : { time: data.bars[i].t, value: v })));
        this.smaSeries[n] = s;
      }
      this.renderSmaButtons();
      this.rsi.setData(data.rsi.map((v, i) => (v === null ? { time: data.bars[i].t } : { time: data.bars[i].t, value: v })));
      const marks = data.patterns.map((p) => ({
        time: p.t, position: p.dir === "BEAR" ? "aboveBar" : "belowBar",
        shape: p.dir === "BULL" ? "arrowUp" : p.dir === "BEAR" ? "arrowDown" : "circle",
        color: p.dir === "BULL" ? this.colors.gain : p.dir === "BEAR" ? this.colors.loss : this.colors.muted,
        size: 0.8, text: "",
      }));
      (data.events || []).forEach((e) => marks.push({ time: e.t, position: "aboveBar", shape: "square",
        color: this.colors.accent, size: 1, text: e.text }));            // e.g. main-board listing after NSE SME
      marks.sort((a, b) => (a.time < b.time ? -1 : a.time > b.time ? 1 : 0));
      this.markers.setMarkers(marks);
      const n = data.bars.length;
      this.chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - VISIBLE[this.tf]), to: n + 3 });
      this.root.classList.remove("loading");
      this.status.textContent = TF_NAMES[this.tf] + " candles to " + data.asof
        + (data.partial ? ". The last candle is still running as of this date." : ".")
        + " Scroll to zoom, drag to pan.";
      this.showLegend(null);
    }

    renderSmaButtons() {
      this.smaBox.innerHTML = Object.keys(this.data.sma).map((n) =>
        `<button type="button" data-sma="${n}" aria-pressed="${this.smaOn.has(n)}" style="--k:${this.colors.sma[n]}"` +
        ` title="Show or hide the ${n}-period SMA">SMA ${n}</button>`).join("");
    }

    toggleSma(n) {
      if (this.smaOn.has(n)) this.smaOn.delete(n); else this.smaOn.add(n);
      saveSmas(this.smaOn);
      if (this.smaSeries[n]) this.smaSeries[n].applyOptions({ visible: this.smaOn.has(n) });
      this.renderSmaButtons();
      this.showLegend(this.lastTime || null);
    }

    showLegend(time) {
      this.lastTime = time;
      if (!this.data) return;
      const bars = this.data.bars;
      const i = time && this.byTime.has(time) ? this.byTime.get(time) : bars.length - 1;
      const b = bars[i], prev = bars[i - 1];
      const chg = prev ? (b.c / prev.c - 1) * 100 : null;
      const tone = chg === null ? "" : chg >= 0 ? "up" : "down";
      const smas = Object.entries(this.data.sma).filter(([n]) => this.smaOn.has(n)).map(([n, v]) =>
        `<span class="k" style="--k:${this.colors.sma[n]}">SMA ${n} ${fmt(v[i])}</span>`).join("");
      const pats = this.data.patterns.filter((p) => p.t === b.t).map((p) =>
        `<span class="chip ${p.dir.toLowerCase()}">${p.p}</span>`).join("");
      this.legend.innerHTML =
        `<span class="d">${b.t}</span>` +
        `<span>O ${fmt(b.o)}</span><span>H ${fmt(b.h)}</span><span>L ${fmt(b.l)}</span><span>C ${fmt(b.c)}</span>` +
        `<span class="${tone}">${chg === null ? "" : (chg >= 0 ? "+" : "−") + fmt(Math.abs(chg)) + "%"}</span>` +
        smas + `<span class="k" style="--k:${this.colors.accent}">RSI ${fmt(this.data.rsi[i], 1)}</span>` + pats;
    }
  }

  // ------------------------------------------------------------ chart dialog (any page)
  let dialogView = null;
  function openChart(sym, asof, name, ex) {
    const dlg = document.getElementById("chartbox");
    if (!dlg) return;
    dlg.querySelector(".cb-sym").textContent = sym;
    dlg.querySelector(".cb-name").textContent = name || "";
    dlg.querySelector(".cb-copy").dataset.copy = sym;
    dlg.querySelector(".cb-copy").setAttribute("aria-label", "Copy " + sym);
    const page = dlg.querySelector(".cb-page");
    const pq = { s: sym };
    if (ex === "BSE") pq.ex = "BSE";
    if (asof) pq.d = asof;
    page.href = "stock.php?" + new URLSearchParams(pq);
    const ext = dlg.querySelector(".cb-ext");                 // screener.in; BSE-only stocks get their code from chart.php
    if (ext) { ext.href = "https://www.screener.in/company/" + encodeURIComponent(sym) + "/"; ext.hidden = ex === "BSE"; }
    if (!dlg.open) dlg.showModal();
    dialogView = dialogView || new ChartView(dlg.querySelector(".cv"));
    dialogView.load(sym, savedTf(), asof, ex);
  }

  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-chart]");
    if (btn) {
      ev.preventDefault();
      openChart(btn.dataset.chart, btn.dataset.d || "", btn.dataset.name || "", btn.dataset.ex || "");
      return;
    }
    const dlg = document.getElementById("chartbox");
    if (dlg && dlg.open && ev.target === dlg) dlg.close();          // click on the backdrop
    if (ev.target.closest(".cb-close")) dlg.close();
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.target.matches("input, select, textarea")) return;
    const key = ev.key.toUpperCase();
    if (!["D", "W", "M"].includes(key) || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const dlg = document.getElementById("chartbox");
    const view = dlg && dlg.open ? dialogView : window.rcInlineChart;
    if (view && view.sym) { ev.preventDefault(); view.load(view.sym, key, view.asof, view.ex); }
  });

  // ------------------------------------------------------------ stock search (page header)
  // Tracked stocks open their page; a stock that isn't tracked yet is added to "My searches" (POST) and opened.
  function track(ex, sym) {
    const f = document.createElement("form");
    f.method = "post"; f.action = "act.php"; f.hidden = true;
    for (const [k, v] of Object.entries({ act: "track", ex, sym })) {
      const i = document.createElement("input");
      i.type = "hidden"; i.name = k; i.value = v; f.appendChild(i);
    }
    document.body.appendChild(f);
    f.submit();
  }

  function initSearch(form) {
    const input = form.querySelector("input[name=q]");
    const list = form.querySelector(".sugg");
    if (!input || !list) return;
    let items = [], active = -1, timer = null, seq = 0;
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
    const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; };
    const highlight = (i) => {
      active = i;
      [...list.children].forEach((li, j) => li.setAttribute("aria-selected", String(j === i)));
      if (i >= 0 && list.children[i]) input.setAttribute("aria-activedescendant", list.children[i].id);
      else input.removeAttribute("aria-activedescendant");
    };
    const choose = (it) => {
      if (!it) return;
      if (it.all) { form.submit(); return; }
      if (it.tracked) location.href = it.href; else track(it.ex, it.sym);
    };
    function render(q) {
      list.textContent = "";
      const rows = items.concat([{ all: true }]);
      rows.forEach((it, i) => {
        const li = el("li", it.all ? "all" : (it.tracked ? "" : "new"));
        li.id = "q-opt-" + i; li.setAttribute("role", "option"); li.setAttribute("aria-selected", "false");
        if (it.all) {
          li.textContent = items.length ? "All results for “" + q + "”" : "No match yet, search all for “" + q + "”";
        } else {
          const top = el("span", "s1");
          top.appendChild(el("b", "", it.sym));
          if (it.ex === "BSE") top.appendChild(el("span", "exb", "BSE"));
          if (it.board === "SME") top.appendChild(el("span", "exb", "SME"));
          top.appendChild(el("span", "st", it.tracked ? "" : "Track"));
          li.appendChild(top);
          li.appendChild(el("span", "s2", (it.name || "") + (it.listed ? ", listed " + it.listed.slice(0, 4) : "")));
        }
        li.addEventListener("mousedown", (ev) => { ev.preventDefault(); choose(it); });
        list.appendChild(li);
      });
      list.hidden = false; input.setAttribute("aria-expanded", "true");
      highlight(items.length ? 0 : -1);
    }
    async function lookup() {
      const q = input.value.trim();
      if (!q) { close(); return; }
      const my = ++seq;
      try {
        const r = await fetch("search.php?" + new URLSearchParams({ q, json: 1 }));
        const data = await r.json();
        if (my !== seq) return;
        items = Array.isArray(data) ? data : [];
        render(q);
      } catch (e) { if (my === seq) close(); }
    }
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(lookup, 140); });
    input.addEventListener("focus", () => { if (input.value.trim() && list.children.length) { list.hidden = false; input.setAttribute("aria-expanded", "true"); } });
    input.addEventListener("blur", () => setTimeout(close, 120));
    input.addEventListener("keydown", (ev) => {
      const n = list.children.length;
      if (ev.key === "ArrowDown" && n) { ev.preventDefault(); list.hidden = false; highlight((active + 1) % n); }
      else if (ev.key === "ArrowUp" && n) { ev.preventDefault(); highlight((active - 1 + n) % n); }
      else if (ev.key === "Escape") { close(); }
      else if (ev.key === "Enter" && !list.hidden && active >= 0) { ev.preventDefault(); choose(items.concat([{ all: true }])[active]); }
    });
  }

  document.addEventListener("DOMContentLoaded", () => document.querySelectorAll("form.search").forEach(initSearch));
  document.addEventListener("keydown", (ev) => {        // "/" jumps to the search box
    if (ev.key !== "/" || ev.target.matches("input, select, textarea") || ev.ctrlKey || ev.metaKey) return;
    const q = document.querySelector("form.search input[name=q]");
    if (q) { ev.preventDefault(); q.focus(); q.select(); }
  });

  // ------------------------------------------------------------ pop-up panels (journal Manage, Trade, New trade)
  document.addEventListener("toggle", (ev) => {
    const d = ev.target;
    if (!(d instanceof HTMLDetailsElement) || !d.open || !d.querySelector(":scope > .pop")) return;
    document.querySelectorAll("details[open]").forEach((o) => { if (o !== d && o.querySelector(":scope > .pop")) o.open = false; });
    const f = d.querySelector("[data-focus]");              // e.g. Trade form: cursor in "Why I am entering"
    if (f) setTimeout(() => f.focus(), 0);
  }, true);
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-close]");
    if (b) { const d = b.closest("details"); if (d) d.open = false; }
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") document.querySelectorAll("details[open]").forEach((d) => { if (d.querySelector(":scope > .pop")) d.open = false; });
  });

  // ------------------------------------------------------------ "Add to watchlist": name box only for a new list
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("form[data-newlist]").forEach((f) => {
      const sel = f.querySelector("select[name=w]"), box = f.querySelector(".newname"), inp = box && box.querySelector("input");
      if (!sel || !box) return;
      const sync = () => { const isNew = sel.value === "__new"; box.hidden = !isNew; inp.required = isNew; if (!isNew) inp.value = ""; };
      sel.addEventListener("change", () => { sync(); if (sel.value === "__new") inp.focus(); });
      sync();
    });
  });

  // ------------------------------------------------------------ folded sections (Scans page): closed by default,
  // opening / closing is remembered in this browser; a link to the section (#p6) opens it
  function openFoldFor(hash) {
    if (!hash) return;
    const t = document.getElementById(hash.slice(1));
    const d = t && (t.matches("details.fold") ? t : t.querySelector("details.fold"));
    if (d) {
      d.open = true;
      t.scrollIntoView();
      try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { /* ignore */ }   // reloads keep your choice
    }
  }
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("details.fold[data-fold]").forEach((d) => {
      const key = "rc.fold." + d.dataset.fold;
      try { if (localStorage.getItem(key) === "1") d.open = true; } catch (e) { /* storage blocked */ }
      d.addEventListener("toggle", () => { try { localStorage.setItem(key, d.open ? "1" : "0"); } catch (e) { /* ignore */ } });
    });
    openFoldFor(location.hash);
  });
  window.addEventListener("hashchange", () => openFoldFor(location.hash));

  // ------------------------------------------------------------ inline chart (stock page)
  document.addEventListener("DOMContentLoaded", () => {
    const inline = document.querySelector(".cv[data-inline]");
    if (!inline) return;
    window.rcInlineChart = new ChartView(inline);
    window.rcInlineChart.load(inline.dataset.sym, savedTf(), inline.dataset.d || "", inline.dataset.ex || "");
  });
})();
