<?php
/**
 * Backtests hub (bt.php): start a backtest (each one is its own bt-*.php page) and work with the saved runs.
 *
 *   GET  bt.php?a=runs[&type=ss][&sym=NIFTY]     saved runs (no trades)
 *   GET  bt.php?a=run&id=N                       one run with all its trades
 *   POST bt.php?a=rename {id, name, note}        POST bt.php?a=delete {id}
 *   page bt.php?run=N  opens run N;  bt.php?compare=3,5,9  compares runs
 */
declare(strict_types=1);
require __DIR__ . '/bt_lib.php';

if (isset($_GET['a'])) {
    try {
        bt_schema();
        $a = (string)$_GET['a'];
        if ($a === 'runs') {
            $w = [];
            $args = [];
            if (($_GET['type'] ?? '') !== '') { $w[] = 'bt_type = ?'; $args[] = (string)$_GET['type']; }
            if (($_GET['sym'] ?? '') !== '') { $w[] = 'sym = ?'; $args[] = strtoupper((string)$_GET['sym']); }
            $rows = oc_q('SELECT * FROM ' . bt_t('bt_run') . ($w ? ' WHERE ' . implode(' AND ', $w) : '') . ' ORDER BY id DESC LIMIT 1000', $args, false);
            bt_out(array_map(static function ($r) {
                $x = bt_run_row($r);
                unset($x['params']['skipped']);
                return $x;
            }, $rows));
        }
        if ($a === 'run') {
            $run = bt_load_run((int)($_GET['id'] ?? 0));
            if (!$run) bt_fail('no such run', 404);
            bt_out($run);
        }
        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') bt_fail("unknown action '$a'", 404);
        $in = bt_body();
        $id = (int)($in['id'] ?? 0);
        if ($a === 'rename') {
            $name = trim((string)($in['name'] ?? ''));
            if ($name === '') bt_fail('name is empty');
            oc_pdo(false)->prepare('UPDATE ' . bt_t('bt_run') . ' SET name = ?, note = ? WHERE id = ?')
                ->execute([mb_substr($name, 0, 160), mb_substr(trim((string)($in['note'] ?? '')), 0, 500) ?: null, $id]);
            bt_out(['id' => $id]);
        }
        if ($a === 'delete') {
            $pdo = oc_pdo(false);
            $pdo->prepare('DELETE FROM ' . bt_t('bt_trade') . ' WHERE run_id = ?')->execute([$id]);
            $pdo->prepare('DELETE FROM ' . bt_t('bt_run') . ' WHERE id = ?')->execute([$id]);
            bt_out(['id' => $id]);
        }
        bt_fail("unknown action '$a'", 404);
    } catch (Throwable $e) {
        bt_fail($e->getMessage(), 500);
    }
}

$setupError = '';
try {
    bt_fo();
    bt_schema();
} catch (Throwable $e) {
    $setupError = $e->getMessage();
}
?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Backtests</title>
<?= bt_style() ?>
</head>
<body>
<header>
  <h1>Backtests</h1>
  <a href="oc.php">option chain</a>
  <a href="oc_strategy.php" class="small">strategy test</a>
  <a href="ocr.php" class="small">OI report</a>
</header>
<main>
<?php if ($setupError !== ''): ?><div class="error"><?= h($setupError) ?></div><?php endif; ?>
  <section class="card">
    <div class="card-h"><h2>New backtest</h2></div>
    <div class="card-b"><div class="types">
      <?php foreach (BT_TYPES as $code => $t): ?>
        <a class="type" href="<?= h($t['file']) ?>"><b><?= h($t['name']) ?> →</b><div class="small muted"><?= h($t['desc']) ?></div></a>
      <?php endforeach; ?>
    </div></div>
  </section>

  <section class="card">
    <div class="card-h"><h2>Saved runs</h2><span class="muted small" id="runCount"></span><span class="grow"></span>
      <select id="fType"><option value="">all types</option><?php foreach (BT_TYPES as $code => $t): ?><option value="<?= h($code) ?>"><?= h($t['name']) ?></option><?php endforeach; ?></select>
      <input id="fSym" placeholder="symbol" style="width:110px;text-transform:uppercase">
      <input id="fText" placeholder="search name" style="width:160px">
      <button class="tiny" id="cmp" disabled>compare ticked</button></div>
    <div class="scroll" style="max-height:420px;overflow:auto"><table class="t click" id="runs"></table></div>
  </section>

  <div id="msg"></div>
  <section class="card" id="edit" hidden>
    <div class="card-b" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end">
      <label class="small muted" style="flex:2">Name<br><input id="eName" style="width:100%"></label>
      <label class="small muted" style="flex:2">Note<br><input id="eNote" style="width:100%"></label>
      <button id="eSave">save name</button><button class="danger" id="eDel">delete run</button>
    </div>
  </section>
  <div id="view"></div>
</main>
<script src="bt_view.js"></script>
<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const { dmy, esc, rs, pn } = BTV;
const R = { runs: [], ticked: new Set(), open: null };
async function get(a, p = {}) {
  const r = await fetch("bt.php?" + new URLSearchParams({ a, ...p }));
  const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
  if (!j.ok) throw new Error(j.error);
  return j.data;
}
async function post(a, body) {
  const r = await fetch("bt.php?a=" + a, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
  if (!j.ok) throw new Error(j.error);
  return j.data;
}
const err = e => $("#msg").innerHTML = `<div class="error">${esc(e.message || e)}</div>`;

async function loadRuns() {
  try { R.runs = await get("runs"); } catch (e) { err(e); return; }
  renderRuns();
}
function renderRuns() {
  const ty = $("#fType").value, sy = $("#fSym").value.trim().toUpperCase(), tx = $("#fText").value.trim().toLowerCase();
  const L = R.runs.filter(r => (!ty || r.type === ty) && (!sy || r.sym === sy) && (!tx || (r.name + " " + (r.note || "")).toLowerCase().includes(tx)));
  $("#runCount").textContent = `${L.length} of ${R.runs.length}`;
  $("#runs").innerHTML = `<thead><tr><th></th><th>#</th><th class="l">Name</th><th class="l">Type</th><th class="l">Symbol</th><th class="l">Period</th><th>Trades</th>
    <th>Win %</th><th>Total P&amp;L</th><th>Max DD</th><th>PF</th><th class="l">Saved</th></tr></thead><tbody>` +
    (L.length ? L.map(r => { const s = r.summary || {};
      return `<tr data-id="${r.id}" class="${R.open === r.id ? "sel" : ""}"><td><input type="checkbox" data-tick="${r.id}" ${R.ticked.has(r.id) ? "checked" : ""}></td><td>${r.id}</td>
        <td class="l" style="white-space:normal;max-width:520px">${esc(r.name)}${r.note ? `<div class="muted small">${esc(r.note)}</div>` : ""}</td><td class="l">${esc(r.type_name)}</td>
        <td class="l">${esc(r.sym)}</td><td class="l">${r.from ? dmy(r.from) + " → " + dmy(r.to) : "-"}</td><td>${r.n_trades}</td><td>${s.win_rate ?? "-"}${s.win_rate !== null && s.win_rate !== undefined ? "%" : ""}</td>
        <td class="${pn(r.total_pnl)}">${rs(r.total_pnl)}</td><td class="neg">${rs(s.max_dd)}</td><td>${s.profit_factor ?? "-"}</td><td class="l muted small">${esc(String(r.created_at).slice(0, 16))}</td></tr>`; }).join("")
      : `<tr><td colspan="12" class="l muted">no saved runs yet - start one above</td></tr>`) + `</tbody>`;
  $$("#runs tr[data-id]").forEach(tr => tr.onclick = ev => { if (ev.target.matches("input")) return; openRun(+tr.dataset.id); });
  $$("#runs [data-tick]").forEach(cb => cb.onchange = () => { const id = +cb.dataset.tick; cb.checked ? R.ticked.add(id) : R.ticked.delete(id); $("#cmp").disabled = R.ticked.size < 2; });
  $("#cmp").disabled = R.ticked.size < 2;
}
["#fType", "#fSym", "#fText"].forEach(s => $(s).addEventListener("input", renderRuns));

async function openRun(id) {
  $("#msg").innerHTML = ""; document.body.classList.add("loading");
  try {
    const run = await get("run", { id });
    R.open = id; renderRuns();
    $("#edit").hidden = false; $("#eName").value = run.name; $("#eNote").value = run.note || "";
    BTV.render($("#view"), run);
    history.replaceState(null, "", "?run=" + id);
    $("#edit").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { err(e); } finally { document.body.classList.remove("loading"); }
}
async function compareRuns(ids) {
  $("#msg").innerHTML = ""; document.body.classList.add("loading");
  try {
    const runs = await Promise.all(ids.map(id => get("run", { id })));
    R.open = null; $("#edit").hidden = true; renderRuns();
    BTV.compare($("#view"), runs);
    history.replaceState(null, "", "?compare=" + ids.join(","));
    $("#view").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { err(e); } finally { document.body.classList.remove("loading"); }
}
$("#cmp").onclick = () => compareRuns([...R.ticked].sort((a, b) => a - b));
$("#eSave").onclick = async () => {
  try { await post("rename", { id: R.open, name: $("#eName").value, note: $("#eNote").value }); await loadRuns(); openRun(R.open); } catch (e) { err(e); }
};
$("#eDel").onclick = async () => {
  if (!R.open) return;
  const b = $("#eDel");
  if (b.dataset.armed !== String(R.open)) { b.dataset.armed = String(R.open); b.textContent = `click again to delete #${R.open}`; setTimeout(() => { b.dataset.armed = ""; b.textContent = "delete run"; }, 4000); return; }
  try { await post("delete", { id: R.open }); R.ticked.delete(R.open); R.open = null; $("#view").innerHTML = ""; $("#edit").hidden = true;
    b.dataset.armed = ""; b.textContent = "delete run"; history.replaceState(null, "", "bt.php"); loadRuns(); } catch (e) { err(e); }
};

(async () => {
  await loadRuns();
  const u = new URLSearchParams(location.search);
  if (u.get("run")) openRun(+u.get("run"));
  else if (u.get("compare")) compareRuns(u.get("compare").split(",").map(Number).filter(Boolean));
})();
</script>
</body>
</html>
