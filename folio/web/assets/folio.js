/* rcstock folio: lot rows, the stock / fund picker on the add-holding form, confirm buttons.
   Copy-symbol and the chart dialog come from market's app.js. */
(function () {
  "use strict";

  // ------------------------------------------------------------ show / hide a holding's lots
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest(".lots-toggle");
    if (!b) return;
    const row = document.getElementById(b.getAttribute("aria-controls"));
    if (!row) return;
    const open = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", String(open));
    row.hidden = !open;
    b.closest("tr").classList.toggle("open", open);
  });

  // ------------------------------------------------------------ confirm before destructive buttons
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-confirm]");
    if (b && !window.confirm(b.dataset.confirm)) { ev.preventDefault(); ev.stopPropagation(); }
  }, true);

  // ------------------------------------------------------------ add-holding form
  function initLotForm(form) {
    const q = form.querySelector(".pick-q");
    const val = form.querySelector(".pick-v");
    const list = form.querySelector(".sugg");
    const hint = form.querySelector(".pick-hint");
    const pid = form.dataset.pid;
    const type = () => (form.querySelector("input[name=asset_type]:checked") || {}).value || "EQ";
    let items = [], active = -1, timer = null, seq = 0;

    const setType = () => {
      const t = type();
      form.classList.toggle("is-mf", t === "MF");
      q.placeholder = t === "MF" ? "Type part of the fund name, e.g. hdfc mid cap direct" : "Type a symbol or company";
      val.value = ""; hint.textContent = ""; close();
    };
    form.querySelectorAll("input[name=asset_type]").forEach((r) => r.addEventListener("change", () => { q.value = ""; setType(); q.focus(); }));

    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
    function close() { list.hidden = true; q.setAttribute("aria-expanded", "false"); q.removeAttribute("aria-activedescendant"); active = -1; }
    function highlight(i) {
      active = i;
      [...list.children].forEach((li, j) => li.setAttribute("aria-selected", String(j === i)));
      if (i >= 0 && list.children[i]) { q.setAttribute("aria-activedescendant", list.children[i].id); list.children[i].scrollIntoView({ block: "nearest" }); }
    }
    async function choose(it) {
      if (!it) return;
      val.value = it.key;
      q.value = type() === "MF" ? it.name : it.sym + (it.ex === "BSE" ? " (BSE)" : "") + " – " + (it.name || "");
      close();
      hint.textContent = "";
      try {
        const r = await fetch("api.php?" + new URLSearchParams({ f: "lot", p: pid, t: type(), k: it.key }));
        const js = await r.json();
        const where = type() === "MF" ? "this fund" : it.sym;
        hint.textContent = js.lot > 1 ? `Already held: this will be lot #${js.lot} of ${where}.` : "New holding: lot #1.";
        if (type() === "EQ" && it.tracked === false) hint.textContent += " Not tracked by market yet – prices load with the next market all.";
      } catch (e) { /* hint is optional */ }
    }
    function render() {
      list.textContent = "";
      if (!items.length) {
        const li = el("li", "all", type() === "MF" ? "No fund found (is the fund list loaded? run folio mf)" : "No NSE or BSE stock found");
        list.appendChild(li);
      }
      items.forEach((it, i) => {
        const li = el("li");
        li.id = "asset-opt-" + i; li.setAttribute("role", "option"); li.setAttribute("aria-selected", "false");
        const top = el("span", "s1");
        if (type() === "MF") { top.appendChild(el("b", "", it.name)); }
        else {
          top.appendChild(el("b", "", it.sym));
          if (it.ex === "BSE") top.appendChild(el("span", "exb", "BSE"));
          if (!it.tracked) top.appendChild(el("span", "st", "new to market"));
        }
        li.appendChild(top);
        li.appendChild(el("span", "s2", type() === "MF" ? (it.sym + (it.sub ? " · " + it.sub : "")) : ((it.name || "") + (it.sub ? " · " + it.sub : ""))));
        li.addEventListener("mousedown", (ev) => { ev.preventDefault(); choose(it); });
        list.appendChild(li);
      });
      list.hidden = false; q.setAttribute("aria-expanded", "true");
      highlight(items.length ? 0 : -1);
    }
    async function lookup() {
      const text = q.value.trim();
      val.value = "";
      if (text.length < (type() === "MF" ? 2 : 1)) { close(); return; }
      const my = ++seq;
      try {
        const r = await fetch("api.php?" + new URLSearchParams({ f: type() === "MF" ? "mf" : "stock", q: text }));
        const js = await r.json();
        if (my !== seq) return;
        items = Array.isArray(js) ? js : [];
        render();
      } catch (e) { if (my === seq) close(); }
    }
    q.addEventListener("input", () => { hint.textContent = ""; clearTimeout(timer); timer = setTimeout(lookup, 150); });
    q.addEventListener("blur", () => setTimeout(close, 120));
    q.addEventListener("keydown", (ev) => {
      const n = items.length;
      if (ev.key === "ArrowDown" && n) { ev.preventDefault(); list.hidden = false; highlight((active + 1) % n); }
      else if (ev.key === "ArrowUp" && n) { ev.preventDefault(); highlight((active - 1 + n) % n); }
      else if (ev.key === "Escape") close();
      else if (ev.key === "Enter" && !list.hidden && active >= 0) { ev.preventDefault(); choose(items[active]); }
    });
    form.addEventListener("submit", (ev) => {
      if (!val.value) {
        // a typed exact symbol (TCS, BSE:WPIL) is fine for stocks; funds must be picked
        if (type() === "EQ" && /^[A-Za-z0-9&:_\-.]+$/.test(q.value.trim())) { val.value = q.value.trim().toUpperCase(); return; }
        ev.preventDefault();
        hint.textContent = type() === "MF" ? "Pick the fund from the list." : "Pick the stock from the list.";
        q.focus();
      }
    });
    setType();
  }

  document.addEventListener("DOMContentLoaded", () => document.querySelectorAll("form.lotform").forEach(initLotForm));
})();
