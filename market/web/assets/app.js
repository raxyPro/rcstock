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
      this.tabs.forEach((t) => t.addEventListener("click", () => this.load(this.sym, t.dataset.tf, this.asof)));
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
        rightPriceScale: { borderColor: rule },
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
      this.chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 }, visible: false });
      this.smaSeries = {};
      this.rsi = this.chart.addSeries(LW.LineSeries, { color: this.colors.accent, lineWidth: 1.5, priceLineVisible: false,
                                                       lastValueVisible: true }, 1);
      this.rsi.createPriceLine({ price: 70, color: muted, lineStyle: 2, lineWidth: 1, axisLabelVisible: false });
      this.rsi.createPriceLine({ price: 30, color: muted, lineStyle: 2, lineWidth: 1, axisLabelVisible: false });
      this.rsi.createPriceLine({ price: 50, color: rule, lineStyle: 3, lineWidth: 1, axisLabelVisible: false });
      const panes = this.chart.panes();
      if (panes[1]) { panes[0].setStretchFactor(3.2); panes[1].setStretchFactor(1); }
      this.markers = LW.createSeriesMarkers(this.candles, []);
      this.chart.subscribeCrosshairMove((p) => this.showLegend(p && p.time ? p.time : null));
      return true;
    }

    async load(sym, tf, asof) {
      if (!sym) return;
      this.sym = sym; this.tf = tf || "D"; this.asof = asof || "";
      saveTf(this.tf);
      this.tabs.forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.tf === this.tf)));
      if (!this.build()) return;
      const my = ++this.req;
      this.root.classList.add("loading");
      this.status.textContent = "Loading " + TF_NAMES[this.tf].toLowerCase() + " chart…";
      let data;
      try {
        const r = await fetch("chart.php?" + new URLSearchParams({ s: sym, tf: this.tf, d: this.asof }));
        data = await r.json();
        if (!r.ok) throw new Error(data.error || r.statusText);
      } catch (e) {
        if (my === this.req) { this.status.textContent = "Could not load the chart: " + e.message; this.root.classList.remove("loading"); }
        return;
      }
      if (my !== this.req) return;                 // a newer request won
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
      this.markers.setMarkers(data.patterns.map((p) => ({
        time: p.t, position: p.dir === "BEAR" ? "aboveBar" : "belowBar",
        shape: p.dir === "BULL" ? "arrowUp" : p.dir === "BEAR" ? "arrowDown" : "circle",
        color: p.dir === "BULL" ? this.colors.gain : p.dir === "BEAR" ? this.colors.loss : this.colors.muted,
        size: 0.8, text: "",
      })));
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
  function openChart(sym, asof, name) {
    const dlg = document.getElementById("chartbox");
    if (!dlg) return;
    dlg.querySelector(".cb-sym").textContent = sym;
    dlg.querySelector(".cb-name").textContent = name || "";
    dlg.querySelector(".cb-copy").dataset.copy = sym;
    dlg.querySelector(".cb-copy").setAttribute("aria-label", "Copy " + sym);
    const page = dlg.querySelector(".cb-page");
    page.href = "stock.php?" + new URLSearchParams(asof ? { s: sym, d: asof } : { s: sym });
    if (!dlg.open) dlg.showModal();
    dialogView = dialogView || new ChartView(dlg.querySelector(".cv"));
    dialogView.load(sym, savedTf(), asof);
  }

  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-chart]");
    if (btn) {
      ev.preventDefault();
      openChart(btn.dataset.chart, btn.dataset.d || "", btn.dataset.name || "");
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
    if (view && view.sym) { ev.preventDefault(); view.load(view.sym, key, view.asof); }
  });

  // ------------------------------------------------------------ inline chart (stock page)
  document.addEventListener("DOMContentLoaded", () => {
    const inline = document.querySelector(".cv[data-inline]");
    if (!inline) return;
    window.rcInlineChart = new ChartView(inline);
    window.rcInlineChart.load(inline.dataset.sym, savedTf(), inline.dataset.d || "");
  });
})();
