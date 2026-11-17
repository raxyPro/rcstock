import sys
from pathlib import Path

root = Path(sys.argv[1])


def rep(text, old, new, count=1):
    n = text.count(old)
    if n != count:
        raise SystemExit(f"expected {count} match(es), found {n}:\n{old[:200]}")
    return text.replace(old, new)


p = root / "static" / "app.js"
s = p.read_text(encoding="utf-8")

# load message
s = rep(s, """        `${sv.tagged_from_import ? `, ${sv.tagged_from_import} tagged from an imported mapping` : ""}. Showing the saved trades.`""",
        """        `${sv.tagged_from_import ? `, ${sv.tagged_from_import} tagged from an imported mapping` : ""}` +
        `${sv.remarks_from_import ? `, ${sv.remarks_from_import} remarks restored from an import` : ""}. Showing the saved trades.`""")

# filter also matches remark
s = rep(s, """  const rows = (S.trades || []).filter(t => !f || (t.instrument + " " + (t.tcode || "")).toUpperCase().includes(f));""",
        """  const rows = (S.trades || []).filter(t => !f || (t.instrument + " " + (t.tcode || "") + " " + (t.remark || "")).toUpperCase().includes(f));""")

# header + cell
s = rep(s, """     <th class="n">Brokerage</th><th class="n">Taxes</th><th>Tcode</th><th>Product</th><th>Order id</th></tr>` +""",
        """     <th class="n">Brokerage</th><th class="n">Taxes</th><th>Tcode</th><th>Remark</th><th>Product</th><th>Order id</th></tr>` +""")
s = rep(s, """        <button class="tiny tc-save" hidden>Save</button>${t.tcode ? `<button class="copy" title="copy ${esc(t.tcode)}" data-copy="${esc(t.tcode)}">⧉</button><span class="tc-go" title="open in Analysis" data-open="${esc(t.tcode)}">↗</span>` : ""}</td>
      <td class="muted">${esc(t.product_type)}</td>""",
        """        <button class="tiny tc-save" hidden>Save</button>${t.tcode ? `<button class="copy" title="copy ${esc(t.tcode)}" data-copy="${esc(t.tcode)}">⧉</button><span class="tc-go" title="open in Analysis" data-open="${esc(t.tcode)}">↗</span>` : ""}</td>
      <td class="rm-cell"><input class="in rm-in" autocomplete="off" value="${esc(t.remark || "")}" data-was="${esc(t.remark || "")}"
        placeholder="remark (Enter saves)" title="${esc(t.remark || "")}"></td>
      <td class="muted">${esc(t.product_type)}</td>""")

# wire remark box
s = rep(s, """    btn.onclick = () => saveTradeTcode(tr, inp, btn);
    const go = tr.querySelector(".tc-go");""",
        """    btn.onclick = () => saveTradeTcode(tr, inp, btn);
    const rm = tr.querySelector(".rm-in");
    rm.oninput = () => tr.classList.toggle("dirty", rm.value.trim() !== rm.dataset.was || inp.value.trim().toLowerCase() !== inp.dataset.was.toLowerCase());
    rm.onkeydown = e => { if (e.key === "Enter") rm.blur(); if (e.key === "Escape") { rm.value = rm.dataset.was; rm.oninput(); rm.blur(); } };
    rm.onchange = () => saveTradeRemark(tr, rm);
    const go = tr.querySelector(".tc-go");""")

# save function, before findTcode
s = rep(s, """function findTcode(code) {""",
        """async function saveTradeRemark(tr, rm) {
  const text = rm.value.trim();
  if (text === rm.dataset.was) { rm.oninput(); return; }
  try {
    const r = await api("POST", "/api/trades/remark", { segment: tr.dataset.seg, order_id: tr.dataset.oid, remark: text });
    const t = S.trades.find(x => x.order_id === tr.dataset.oid && x.segment === tr.dataset.seg);
    if (t) t.remark = r.remark;
    rm.value = rm.dataset.was = rm.title = r.remark || "";
    rm.oninput();
    toast(r.remark ? "remark saved" : "remark removed", false, 1200);
  } catch (e) {
    toast(e.message, true);
    rm.classList.add("bad");
  }
}
function findTcode(code) {""")

# analysis detail: remark column
s = rep(s, """      <th class="n">Brokerage</th><th class="n">Taxes</th><th>Order id</th><th></th></tr>""",
        """      <th class="n">Brokerage</th><th class="n">Taxes</th><th>Remark</th><th>Order id</th><th></th></tr>""")
s = rep(s, """        <td class="n">${fmt(t.taxes)}</td><td class="muted small">${esc(t.order_id)}</td>""",
        """        <td class="n">${fmt(t.taxes)}</td><td class="rm-text">${esc(t.remark || "")}</td><td class="muted small">${esc(t.order_id)}</td>""")
p.write_text(s, encoding="utf-8")

p = root / "static" / "app.css"
s = p.read_text(encoding="utf-8")
s = rep(s, """td.tc-cell input.tc-in { width: 150px; }""",
        """td.tc-cell input.tc-in { width: 150px; }
td.rm-cell input.rm-in { width: 220px; }
table.grid input.rm-in.bad { border-color: var(--sell); background: var(--sell-bg); }
td.rm-text { white-space: normal; min-width: 160px; max-width: 320px; }""")
p.write_text(s, encoding="utf-8")

p = root / "README.md"
s = p.read_text(encoding="utf-8")
s = rep(s, """**without tcode only** shows the trades you haven't tagged, and ↗ opens the tcode on the Analysis tab.
""", """**without tcode only** shows the trades you haven't tagged, and ↗ opens the tcode on the Analysis tab.

**Remarks.** Each trade row also has a **Remark** box for your own note on that trade (why you took it, what went wrong ...). Type and press **Enter** (or click away) to save; **Esc** undoes the typing; clear it and press Enter to remove it. Remarks are saved in `trade_analysis.db` (column `remark` on `ic_trade_fo` / `ic_trade_cash`), are kept when trades are fetched again, and the filter box searches them. They are shown with each trade when you expand a tcode on the Analysis tab, and they travel with **Export / Import tcodes** (CSV/JSON column `remark`, 6th column in TXT) - an import fills in empty remarks and only replaces a different one when you choose overwrite.
""")
p.write_text(s, encoding="utf-8")
print("frontend patched")
