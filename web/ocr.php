<?php
/**
 * OC Report (ocr.php) - daily OI range through the life of one or more expiries.
 *
 * For every day an expiry traded it finds the strikes with the highest open interest:
 *   Range 1 = highest-OI put strike (support)  ->  highest-OI call strike (resistance)
 *   Range 2 = 2nd-highest put  ->  2nd-highest call,   Range 3 = 3rd ... (up to 5 ranges)
 * next to the underlying's close (tblfo.cash) and its move in points and % - from the previous day and from the
 * expiry's first day - so you can see how the OI walls shift as the expiry gets closer.
 *
 *   page:  ocr.php?sym=NIFTY&exps=2026-10-28,2026-11-25
 *   JSON:  ocr.php?a=report&sym=NIFTY&exps=2026-10-28,2026-11-25&top=3[&days=all]
 *   By default each expiry starts on its series' first day (the day after the previous expiry); days=all = every day it was listed.
 * Symbols, dates and the expiry list come from oc_api.php (a=meta, a=symbols, a=expiries).
 */
declare(strict_types=1);
require __DIR__ . '/oc_lib.php';

// ------------------------------------------------------------------ JSON: the report
/** First day of each expiry's own series: the trading day after the previous expiry
 *  (a monthly starts after the previous monthly, a weekly after the previous expiry of any kind). */
function ocr_series_start(string $fo, string $sym, array $exps): array
{
    $from = date('Y-m-d', strtotime(min($exps) . ' -100 days'));
    $rows = oc_q("SELECT expdt, MAX(CASE WHEN UPPER(opt) IN ('XX','FUT') THEN 1 ELSE 0 END) AS fut FROM $fo
                  WHERE sym = ? AND expdt BETWEEN ? AND ? GROUP BY expdt ORDER BY expdt", [$sym, $from, max($exps)]);
    $all = [];
    $monthly = [];
    foreach ($rows as $r) {
        $e = substr((string)$r['expdt'], 0, 10);
        $all[] = $e;
        if ((int)$r['fut']) $monthly[] = $e;
    }
    $out = [];
    foreach ($exps as $e) {
        $pool = in_array($e, $monthly, true) ? $monthly : $all;
        $prev = null;
        foreach ($pool as $x) {
            if ($x < $e) $prev = $x;
        }
        $out[$e] = $prev;                                     // days AFTER this date belong to the series; null = no earlier expiry in the data
    }
    return $out;
}

function ocr_report(string $sym, array $exps, int $top, bool $allDays = false, int $futureDays = 10): array
{
    $fo = oc_table('tblfo');
    $prevExp = $allDays ? [] : ocr_series_start($fo, $sym, $exps);
    $in = implode(',', array_fill(0, count($exps), '?'));
    $rows = oc_q("SELECT dt, expdt, stk, UPPER(opt) AS opt, oi, chg_oi FROM $fo
                  WHERE sym = ? AND expdt IN ($in) AND UPPER(opt) IN ('CE','C','CALL','PE','P','PUT') AND oi > 0",
        array_merge([$sym], $exps));
    if (!$rows) {
        throw new RuntimeException("no option OI for $sym on the chosen expiries");
    }
    $g = [];
    $first = '9999-12-31';
    $last = '0000-00-00';
    foreach ($rows as $r) {
        $d = substr((string)$r['dt'], 0, 10);
        $e = substr((string)$r['expdt'], 0, 10);
        $side = in_array($r['opt'], ['CE', 'C', 'CALL'], true) ? 'ce' : 'pe';
        $g[$e][$d][$side][] = [(float)$r['stk'], (float)$r['oi'], $r['chg_oi'] === null ? null : (float)$r['chg_oi']];
        if ($d < $first) $first = $d;
        if ($d > $last) $last = $d;
    }

    // underlying close per day (tblfo.cash), starting a little before the first day so day 1 has a previous close
    $from = date('Y-m-d', strtotime($first . ' -15 days'));
    $spot = [];
    foreach (oc_q("SELECT dt, MAX(cash) AS cash FROM $fo WHERE sym = ? AND dt BETWEEN ? AND ? AND cash > 0 GROUP BY dt ORDER BY dt",
        [$sym, $from, $last]) as $r) {
        $spot[substr((string)$r['dt'], 0, 10)] = (float)$r['cash'];
    }
    [$spot, $spotSrc] = oc_spot_merge($sym, $spot, $from, $last);    // tblcm close first, F&O underlying otherwise
    $sDates = array_keys($spot);
    $prevSpot = [];
    foreach ($sDates as $i => $d) {
        $prevSpot[$d] = $i > 0 ? $spot[$sDates[$i - 1]] : null;
    }

    $pick = static function (array $list, int $n): array {
        usort($list, static fn($a, $b) => $b[1] <=> $a[1] ?: $a[0] <=> $b[0]);
        return array_slice($list, 0, $n);
    };
    $pct = static fn($now, $ref) => ($now === null || !$ref) ? null : round(($now - $ref) / $ref * 100, 2);

    $out = [];
    foreach ($exps as $e) {
        if (empty($g[$e])) {
            $out[] = ['expdt' => $e, 'days' => []];
            continue;
        }
        ksort($g[$e]);
        $after = $prevExp[$e] ?? null;
        $future = null;
        if ($after !== null) {
            $series = array_filter($g[$e], static fn($d) => $d > $after, ARRAY_FILTER_USE_KEY);
            if (!$series && $futureDays > 0) {                    // series not begun yet: the last N calendar days up to today
                $cut = date('Y-m-d', strtotime("-$futureDays days"));
                $series = array_filter($g[$e], static fn($d) => $d >= $cut, ARRAY_FILTER_USE_KEY);
                $future = $futureDays;
            }
            $g[$e] = $series;
        }
        if (!$g[$e]) {
            $out[] = ['expdt' => $e, 'series_from' => $after, 'future' => $future, 'days' => []];
            continue;
        }
        $startSpot = null;
        $days = [];
        foreach ($g[$e] as $d => $x) {
            $ce = $pick($x['ce'] ?? [], $top);
            $pe = $pick($x['pe'] ?? [], $top);
            $ceTot = array_sum(array_map(static fn($r) => $r[1], $x['ce'] ?? []));
            $peTot = array_sum(array_map(static fn($r) => $r[1], $x['pe'] ?? []));
            $ranges = [];
            for ($i = 0; $i < $top; $i++) {
                $c = $ce[$i] ?? null;
                $p = $pe[$i] ?? null;
                $ranges[] = [
                    'pe' => $p ? $p[0] : null, 'pe_oi' => $p ? $p[1] : null, 'pe_chg' => $p ? $p[2] : null,
                    'ce' => $c ? $c[0] : null, 'ce_oi' => $c ? $c[1] : null, 'ce_chg' => $c ? $c[2] : null,
                    'width' => ($c && $p) ? $c[0] - $p[0] : null,
                ];
            }
            $s = $spot[$d] ?? null;
            $ps = $prevSpot[$d] ?? null;
            if ($startSpot === null) $startSpot = $ps ?? $s;     // move "from start" is measured from the close before day 1
            $days[] = [
                'dt' => $d,
                'dte' => (int)round((strtotime($e) - strtotime($d)) / 86400),
                'spot' => $s, 'spot_src' => $spotSrc[$d] ?? null, 'prev' => $ps,
                'chg' => ($s !== null && $ps !== null) ? round($s - $ps, 2) : null, 'pct' => $pct($s, $ps),
                'cum' => ($s !== null && $startSpot !== null) ? round($s - $startSpot, 2) : null, 'cum_pct' => $pct($s, $startSpot),
                'ce_tot' => $ceTot, 'pe_tot' => $peTot, 'pcr' => $ceTot > 0 ? round($peTot / $ceTot, 2) : null,
                'ranges' => $ranges,
            ];
        }
        $out[] = ['expdt' => $e, 'series_from' => $after, 'future' => $future, 'start_spot' => $startSpot, 'days' => $days];
    }
    return ['sym' => $sym, 'top' => $top, 'all_days' => $allDays, 'fo_table' => $fo, 'expiries' => $out];
}

if (isset($_GET['a'])) {
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    try {
        if ($_GET['a'] !== 'report') throw new InvalidArgumentException('unknown action');
        $sym = strtoupper(trim((string)($_GET['sym'] ?? '')));
        if ($sym === '') throw new InvalidArgumentException('sym missing');
        $exps = array_values(array_unique(array_filter(array_map('trim', explode(',', (string)($_GET['exps'] ?? ''))),
            static fn($v) => (bool)preg_match('/^\d{4}-\d{2}-\d{2}$/', $v))));
        sort($exps);
        if (!$exps) throw new InvalidArgumentException('choose at least one expiry');
        if (count($exps) > 40) throw new InvalidArgumentException('at most 40 expiries at a time');
        $top = max(1, min(5, (int)($_GET['top'] ?? 3)));
        echo json_encode(['ok' => true, 'data' => ocr_report($sym, $exps, $top, ($_GET['days'] ?? '') === 'all', in_array((int)($_GET['future'] ?? 10), [10, 20, 30], true) ? (int)($_GET['future'] ?? 10) : 10)], JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION);
    } catch (Throwable $e) {
        http_response_code($e instanceof InvalidArgumentException ? 400 : 500);
        echo json_encode(['ok' => false, 'error' => $e->getMessage()], JSON_UNESCAPED_SLASHES);
    }
    exit;
}

$setupError = '';
try {
    oc_table('tblfo');
} catch (Throwable $e) {
    $setupError = $e->getMessage();
}
?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OC Report · OI Range</title>
<style>
:root {
  --bg: #f3f5f8; --card: #fff; --ink: #172033; --muted: #667085; --line: #e2e6ec; --soft: #f6f8fb; --soft2: #eef2f7;
  --accent: #1f5fbf; --buy: #0d8457; --buy-bg: #e3f4ec; --sell: #c2372a; --sell-bg: #fbe8e5; --sel: #fff3c4;
  --sans: "Segoe UI", system-ui, Roboto, Arial, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f1216; --card: #171b21; --ink: #e5e8ec; --muted: #98a1ad; --line: #2a3038; --soft: #1d2229; --soft2: #232932;
    --accent: #5b9bf0; --buy: #3ccf91; --buy-bg: #11301f; --sell: #ff6e61; --sell-bg: #3a1a17; --sel: #3d3511;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 13px/1.4 var(--sans); }
button, input, select { font: inherit; color: var(--ink); }
input, select { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 5px 7px; }
button { cursor: pointer; border: 1px solid var(--line); background: var(--soft); border-radius: 6px; padding: 5px 12px; }
button.primary { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
button.ghost { background: transparent; } button.tiny { padding: 1px 8px; font-size: 12px; }
a { color: var(--accent); text-decoration: none; } a:hover { text-decoration: underline; }
.muted { color: var(--muted); } .small { font-size: 12px; } .pos { color: var(--buy); } .neg { color: var(--sell); }
header { background: var(--card); border-bottom: 1px solid var(--line); padding: 10px 16px; display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
header h1 { font-size: 16px; margin: 0; }
main { max-width: 1600px; margin: 0 auto; padding: 12px 16px 40px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; margin-bottom: 12px; }
.card-h { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 8px 12px; border-bottom: 1px solid var(--line); }
.card-h h2 { font-size: 14px; margin: 0; } .grow { flex: 1; }
.card-b { padding: 10px 12px; }
.form { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px 12px; align-items: end; }
.form label { display: block; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-bottom: 3px; }
.form input, .form select { width: 100%; }
.form .run { display: flex; gap: 8px; }
.desc { margin-top: 8px; font-size: 12px; color: var(--muted); }
.scroll { overflow-x: auto; }
table.t { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
table.t th, table.t td { padding: 4px 8px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
table.t th { font-size: 11px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .3px; background: var(--soft); }
table.t th.g { text-align: center; } table.t td.gl, table.t th.gl { border-left: 2px solid var(--line); }
table.t td.l, table.t th.l { text-align: left; }
table.t tbody tr:hover td { background: var(--soft); }
table.t tr.exp td { background: var(--sel); }
.stk { font-weight: 700; } .oi { display: block; font-size: 11px; color: var(--muted); font-weight: 400; }
.mv { font-size: 10px; margin-left: 2px; }
.breach { background: var(--sell-bg) !important; }
.inside { color: var(--muted); font-size: 11px; display: block; }
.error { padding: 10px 12px; border-radius: 8px; background: var(--sell-bg); color: var(--sell); font-weight: 600; margin-bottom: 12px; }
.loading { opacity: .5; pointer-events: none; }
.exbox { margin-top: 12px; border: 1px solid var(--line); border-radius: 8px; }
.exh { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 6px 10px; background: var(--soft); border-radius: 8px 8px 0 0; }
.exlist { display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 10px; max-height: 190px; overflow-y: auto; }
.ex { display: inline-flex; align-items: center; gap: 5px; border: 1px solid var(--line); border-radius: 999px; padding: 2px 10px 2px 6px; cursor: pointer;
  font-size: 12px; user-select: none; background: var(--card); font-variant-numeric: tabular-nums; }
.ex input { margin: 0; } .ex.on { background: var(--accent); border-color: var(--accent); color: #fff; }
.ex .m { font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 4px; background: var(--soft2); color: var(--muted); }
.ex.on .m { background: rgba(255,255,255,.25); color: #fff; } .ex.live { border-style: dashed; }
.exyr { width: 100%; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-top: 2px; }
.chart svg { width: 100%; height: 220px; display: block; }
.legend { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; margin: 4px 0 0; }
.legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 5px; }
.kpis { display: flex; gap: 8px; flex-wrap: wrap; }
.kpi { background: var(--soft); border-radius: 8px; padding: 3px 10px; }
.kpi .k { font-size: 10px; color: var(--muted); text-transform: uppercase; letter-spacing: .3px; } .kpi .v { font-weight: 700; font-variant-numeric: tabular-nums; }
</style>
</head>
<body>
<header>
  <h1>OC Report · daily OI range</h1>
  <a href="oc.php">← option chain</a>
  <a href="oc_strategy.php" class="small">strategy test</a>
</header>
<main>
<?php if ($setupError !== ''): ?><div class="error"><?= h($setupError) ?></div><?php endif; ?>
  <section class="card">
    <div class="card-b">
      <div class="form">
        <div><label for="sym">Symbol</label><input id="sym" list="symList" autocomplete="off" spellcheck="false" style="text-transform:uppercase"><datalist id="symList"></datalist></div>
        <div><label for="top">OI ranges</label><select id="top"><?php foreach ([1, 2, 3, 4, 5] as $n): ?><option value="<?= $n ?>" <?= $n === 3 ? 'selected' : '' ?>>top <?= $n ?></option><?php endforeach; ?></select></div>
        <div><label for="unit">OI shown in</label><select id="unit"><option value="L">lakh</option><option value="K">thousand</option><option value="1">units</option></select></div>
        <div><label for="days">Start from</label><select id="days"><option value="series">first day of expiry</option><option value="all">all days (since listed)</option></select></div>
        <div id="futureBox"><label for="future" title="for an expiry whose series has not begun yet (the previous expiry is still trading)">Future start</label><select id="future"><option value="10">last 10 days</option><option value="20">last 20 days</option><option value="30">last 30 days</option></select></div>
        <div><label for="order">Days</label><select id="order"><option value="asc">oldest first</option><option value="desc">latest first</option></select></div>
        <div class="run"><button class="primary" id="run">Run</button><button id="csv" disabled>CSV</button></div>
      </div>
      <div class="exbox">
        <div class="exh"><b>Expiries</b> <span class="muted small" id="exCount"></span><span class="grow"></span>
          <button class="ghost tiny" data-q="monthly">monthly</button><button class="ghost tiny" data-q="weekly">weekly</button>
          <button class="ghost tiny" data-q="last3">last 3 monthly</button><button class="ghost tiny" data-q="near">near 2</button>
          <button class="ghost tiny" data-q="none">none</button><button class="ghost tiny" id="exFresh" title="read the list again from the database">↻</button></div>
        <div id="exList" class="exlist"><span class="muted small">loading…</span></div>
      </div>
      <div class="desc">On every day an expiry traded: <b>Range 1</b> = the put strike with the highest OI (support) → the call strike with the highest OI (resistance);
        <b>Range 2</b>, <b>3</b> … the next highest. ▲ / ▼ = that strike moved up / down from the previous day. A red cell means the close was outside that range.
        Spot is the underlying close from the F&amp;O bhavcopy; <b>Δ</b> is the move from the previous trading day, <b>since start</b> from the close before the first day shown. <b>Start from</b>: <i>first day of expiry</i> begins the day after the previous expiry (previous monthly for a monthly), <i>all days</i> from when the contract was first listed.</div>
    </div>
  </section>

  <div id="msg"></div>
  <div id="out"></div>
</main>

<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"], WD = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
const dmy = d => d ? `${d.slice(8, 10)}-${MON[+d.slice(5, 7) - 1]}-${d.slice(2, 4)}` : "-";
const wd = d => WD[new Date(d + "T00:00:00").getDay()];
const fnum = (v, dp = 0) => v === null || v === undefined || isNaN(v) ? "-" : Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
const sgn = (v, dp = 2) => v === null || v === undefined ? "-" : (v > 0 ? "+" : "") + fnum(v, dp);
const pn = v => v > 0 ? "pos" : v < 0 ? "neg" : "";
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = { get(k, d) { try { const v = localStorage.getItem("ocr." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
                set(k, v) { try { localStorage.setItem("ocr." + k, JSON.stringify(v)); } catch { /* private window */ } } };
async function getJ(url, params) {
  const r = await fetch(url + "?" + new URLSearchParams(params));
  const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
const api = (a, p) => getJ("oc_api.php", { a, ...p });
const oiFmt = v => { const u = $("#unit").value; if (v === null || v === undefined) return "-";
  return u === "L" ? fnum(v / 1e5, 2) + "L" : u === "K" ? fnum(v / 1e3, 0) + "K" : fnum(v, 0); };
const stkFmt = v => v === null || v === undefined ? "-" : fnum(v, v % 1 ? 1 : 0);

// ------------------------------------------------------------------ form + expiry picker
const EX = { list: [], on: new Set(), sym: "" };
let D = null;
async function boot() {
  let meta;
  try { meta = await api("meta", {}); } catch (e) { $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; return; }
  const saved = store.get("form", {}), u = new URLSearchParams(location.search);
  $("#sym").value = (u.get("sym") || saved.sym || "NIFTY").toUpperCase();
  ["top", "unit", "order", "days", "future"].forEach(k => { if (saved[k] !== undefined) $("#" + k).value = saved[k]; });
  syncFuture();
  try { $("#symList").innerHTML = (await api("symbols", { dt: meta.latest })).map(s => `<option value="${esc(s)}">`).join(""); } catch { /* optional */ }
  const want = (u.get("exps") || "").split(",").filter(Boolean);
  await loadExpiries(want.length ? want : store.get("exps." + $("#sym").value, null));
  if (u.get("sym") && EX.on.size) run();
}
async function loadExpiries(want, fresh = false) {
  const sym = $("#sym").value.trim().toUpperCase();
  $("#exList").innerHTML = `<span class="muted small">reading the expiries of ${esc(sym)}… (the first time for a symbol can take a few seconds)</span>`;
  try { EX.list = await api("expiries", fresh ? { sym, fresh: 1 } : { sym }); }
  catch (e) { EX.list = []; $("#exList").innerHTML = `<span class="neg small">${esc(e.message)}</span>`; $("#exCount").textContent = ""; return; }
  EX.sym = sym;
  const have = new Set(EX.list.map(e => e.expdt));
  // default: the current monthly (still trading) and the last expired monthly
  const def = [...EX.list.filter(e => e.monthly && !e.live).slice(-1), ...EX.list.filter(e => e.monthly && e.live).slice(0, 1)];
  EX.on = new Set((want || def.map(e => e.expdt)).filter(e => have.has(e)));
  renderExpiries();
}
function renderExpiries() {
  if (!EX.list.length) { $("#exList").innerHTML = `<span class="muted small">no expiries for ${esc(EX.sym)}</span>`; $("#exCount").textContent = ""; return; }
  let yr = "";
  $("#exList").innerHTML = EX.list.map(e => {
    const y = e.expdt.slice(0, 4), head = y !== yr ? `<div class="exyr">${y}</div>` : ""; yr = y;
    return head + `<label class="ex ${EX.on.has(e.expdt) ? "on" : ""} ${e.live ? "live" : ""}" title="${e.days} trading days in the data, ${dmy(e.first)} → ${dmy(e.last)}${e.live ? " - still trading" : ""}">
      <input type="checkbox" value="${e.expdt}" ${EX.on.has(e.expdt) ? "checked" : ""}>${dmy(e.expdt)}${e.monthly ? ` <span class="m">M</span>` : ""} <span class="small">${e.days}d</span></label>`;
  }).join("");
  $("#exCount").textContent = `${EX.on.size} of ${EX.list.length} chosen · M = monthly · dashed = still trading`;
  $$("#exList input").forEach(cb => cb.onchange = () => { cb.checked ? EX.on.add(cb.value) : EX.on.delete(cb.value); renderExpiries(); });
}
$$(".exh [data-q]").forEach(b => b.onclick = () => {
  const q = b.dataset.q, L = EX.list;
  const pick = q === "monthly" ? L.filter(e => e.monthly) : q === "weekly" ? L.filter(e => !e.monthly)
    : q === "last3" ? L.filter(e => e.monthly && !e.live).slice(-3) : q === "near" ? L.filter(e => e.live).slice(0, 2) : [];
  EX.on = new Set(pick.map(e => e.expdt)); renderExpiries();
});
$("#exFresh").onclick = () => loadExpiries([...EX.on], true);
$("#sym").addEventListener("change", () => { $("#sym").value = $("#sym").value.trim().toUpperCase(); if ($("#sym").value !== EX.sym) loadExpiries(store.get("exps." + $("#sym").value, null)); });
$("#run").onclick = run;
["unit", "order"].forEach(k => $("#" + k).addEventListener("change", () => { store.set("form", formVals()); if (D) render(); }));
document.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.closest(".form")) run(); });
function syncFuture() { $("#futureBox").hidden = $("#days").value !== "series"; }
$("#days").addEventListener("change", syncFuture);
const formVals = () => ({ sym: $("#sym").value.trim().toUpperCase(), top: $("#top").value, days: $("#days").value, future: $("#future").value, unit: $("#unit").value, order: $("#order").value });

async function run() {
  $("#sym").value = $("#sym").value.trim().toUpperCase();
  if ($("#sym").value !== EX.sym) await loadExpiries(store.get("exps." + $("#sym").value, null));
  if (!EX.on.size) { $("#msg").innerHTML = `<div class="error">Tick at least one expiry.</div>`; return; }
  const p = formVals(), exps = [...EX.on].sort();
  store.set("form", p); store.set("exps." + p.sym, exps);
  history.replaceState(null, "", "?" + new URLSearchParams({ sym: p.sym, exps: exps.join(",") }));
  $("#msg").innerHTML = ""; document.body.classList.add("loading"); $("#run").textContent = "Running…";
  try { D = await getJ("ocr.php", { a: "report", sym: p.sym, exps: exps.join(","), top: p.top, ...(p.days === "all" ? { days: "all" } : { future: p.future }) }); render(); }
  catch (e) { D = null; $("#out").innerHTML = ""; $("#csv").disabled = true; $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; }
  finally { document.body.classList.remove("loading"); $("#run").textContent = "Run"; }
}

// ------------------------------------------------------------------ report
function mv(now, before) {                       // arrow when a strike moved from the previous day
  if (now === null || before === null || before === undefined || now === before) return "";
  return now > before ? `<span class="mv pos" title="up from ${stkFmt(before)}">▲</span>` : `<span class="mv neg" title="down from ${stkFmt(before)}">▼</span>`;
}
function render() {
  $("#csv").disabled = !D;
  const N = D.top, desc = $("#order").value === "desc";
  const meta = Object.fromEntries(EX.list.map(e => [e.expdt, e]));
  $("#out").innerHTML = D.expiries.map((x, xi) => {
    if (!x.days.length) return `<section class="card"><div class="card-h"><h2>${esc(D.sym)} · ${dmy(x.expdt)}</h2><span class="muted small">no OI data${x.future ? ` in the last ${x.future} days` : x.series_from ? ` after the ${dmy(x.series_from)} expiry - try Start from: all days` : ""}</span></div></section>`;
    const L = x.days, f = L[0], z = L[L.length - 1];
    const r1 = L.map(d => d.ranges[0]);
    const ceMoves = r1.filter((r, i) => i && r.ce !== r1[i - 1].ce).length, peMoves = r1.filter((r, i) => i && r.pe !== r1[i - 1].pe).length;
    const breaches = L.filter(d => d.spot !== null && ((d.ranges[0].ce !== null && d.spot > d.ranges[0].ce) || (d.ranges[0].pe !== null && d.spot < d.ranges[0].pe))).length;
    const kpi = (k, v, c = "") => `<div class="kpi"><div class="k">${k}</div><div class="v ${c}">${v}</div></div>`;
    const kpis = kpi("Spot", `${fnum(x.start_spot, 2)} → ${fnum(z.spot, 2)}`) + kpi("Move", `${sgn(z.cum)} (${sgn(z.cum_pct)}%)`, pn(z.cum))
      + kpi("R1 at start", `${stkFmt(f.ranges[0].pe)} – ${stkFmt(f.ranges[0].ce)}`) + kpi("R1 now", `${stkFmt(z.ranges[0].pe)} – ${stkFmt(z.ranges[0].ce)}`)
      + kpi("R1 shifts", `PE ${peMoves} · CE ${ceMoves}`) + kpi("Close outside R1", `${breaches} of ${L.length} days`, breaches ? "neg" : "");
    const head1 = `<tr><th class="l" rowspan="2">Date</th><th rowspan="2">DTE</th><th rowspan="2" class="gl">Spot</th><th rowspan="2">Δ pts</th><th rowspan="2">Δ %</th>
      <th rowspan="2">since start</th><th rowspan="2">%</th>`
      + Array.from({ length: N }, (_, i) => `<th class="g gl" colspan="3">Range ${i + 1}</th>`).join("")
      + `<th class="gl" rowspan="2">PE OI</th><th rowspan="2">CE OI</th><th rowspan="2">PCR</th></tr>`;
    const head2 = `<tr>` + Array.from({ length: N }, () => `<th class="gl">Put (support)</th><th>Call (resist.)</th><th>Width</th>`).join("") + `</tr>`;
    const idx = L.map((_, i) => i); if (desc) idx.reverse();
    const body = idx.map(i => {
      const d = L[i], p = i ? L[i - 1] : null;
      const cells = d.ranges.map((r, k) => {
        const pr = p ? p.ranges[k] : null, out = d.spot !== null && ((r.ce !== null && d.spot > r.ce) || (r.pe !== null && d.spot < r.pe));
        const where = k === 0 && d.spot !== null && r.pe !== null && r.ce !== null && r.ce > r.pe
          ? `<span class="inside">spot at ${fnum((d.spot - r.pe) / (r.ce - r.pe) * 100, 0)}%</span>` : "";
        return `<td class="gl ${out ? "breach" : ""}"><span class="stk">${stkFmt(r.pe)}</span>${mv(r.pe, pr && pr.pe)}<span class="oi">${oiFmt(r.pe_oi)} <span class="${pn(r.pe_chg)}">${r.pe_chg === null ? "" : (r.pe_chg > 0 ? "+" : "") + oiFmt(r.pe_chg)}</span></span></td>
          <td class="${out ? "breach" : ""}"><span class="stk">${stkFmt(r.ce)}</span>${mv(r.ce, pr && pr.ce)}<span class="oi">${oiFmt(r.ce_oi)} <span class="${pn(r.ce_chg)}">${r.ce_chg === null ? "" : (r.ce_chg > 0 ? "+" : "") + oiFmt(r.ce_chg)}</span></span></td>
          <td class="${out ? "breach" : ""}">${stkFmt(r.width)}${where}</td>`;
      }).join("");
      return `<tr class="${d.dt === x.expdt ? "exp" : ""}"><td class="l"><a href="oc.php?sym=${encodeURIComponent(D.sym)}&dt=${d.dt}" title="open this day's chain">${dmy(d.dt)}</a> <span class="muted small">${wd(d.dt)}</span></td>
        <td>${d.dte}</td><td class="gl">${fnum(d.spot, 2)}</td><td class="${pn(d.chg)}">${sgn(d.chg)}</td><td class="${pn(d.pct)}">${sgn(d.pct)}%</td>
        <td class="${pn(d.cum)}">${sgn(d.cum)}</td><td class="${pn(d.cum_pct)}">${sgn(d.cum_pct)}%</td>${cells}
        <td class="gl">${oiFmt(d.pe_tot)}</td><td>${oiFmt(d.ce_tot)}</td><td>${fnum(d.pcr, 2)}</td></tr>`;
    }).join("");
    const m = meta[x.expdt];
    return `<section class="card">
      <div class="card-h"><h2>${esc(D.sym)} · expiry ${dmy(x.expdt)}${m && m.monthly ? ` <span class="muted small">monthly</span>` : ""}</h2>
        <span class="muted small">${L.length} days · ${dmy(f.dt)} → ${dmy(z.dt)} · spot ${(n => n === L.length ? "cash close ✓" : n ? `cash close ${n} / F&O ${L.length - n} days` : "F&O (no cash close)")(L.filter(d => d.spot_src === "cm").length)}${D.all_days ? " · all days" : x.future ? ` · <b>future expiry</b> (series starts after ${dmy(x.series_from)}): last ${x.future} calendar days` : x.series_from ? ` · series after ${dmy(x.series_from)} expiry` : " · all days (no earlier expiry in data)"}</span><span class="grow"></span><div class="kpis">${kpis}</div></div>
      <div class="card-b chart">${chart(x, N)}</div>
      <div class="scroll"><table class="t"><thead>${head1}${head2}</thead><tbody>${body}</tbody></table></div>
    </section>`;
  }).join("");
}

// spot against the Range 1 / Range 2 strikes, day by day
function chart(x, N) {
  const L = x.days, W = 900, H = 220, pl = 8, pr = 8, pt = 10, pb = 18;
  const vals = [];
  L.forEach(d => { if (d.spot !== null) vals.push(d.spot); d.ranges.slice(0, Math.min(2, N)).forEach(r => { if (r.ce !== null) vals.push(r.ce); if (r.pe !== null) vals.push(r.pe); }); });
  if (!vals.length) return "";
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * .06 || 1; lo -= pad; hi += pad;
  const X = i => pl + (L.length < 2 ? (W - pl - pr) / 2 : i * (W - pl - pr) / (L.length - 1)), Y = v => pt + (hi - v) * (H - pt - pb) / (hi - lo);
  const step = get => { let s = "", prev = null; L.forEach((d, i) => { const v = get(d); if (v === null || v === undefined) { prev = null; return; }
      const x = X(i), y = Y(v); s += prev === null ? `M${x},${y}` : `H${x}V${y}`; prev = v; }); return s; };
  const line = get => L.map((d, i) => get(d) === null ? null : `${X(i)},${Y(get(d))}`).filter(Boolean).join(" ");
  const grid = [0, .25, .5, .75, 1].map(t => { const v = lo + (hi - lo) * t;
    return `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)" stroke-width="1"/><text x="${W - pr}" y="${Y(v) - 2}" text-anchor="end" font-size="10" fill="var(--muted)">${fnum(v, 0)}</text>`; }).join("");
  const xl = L.map((d, i) => (i === 0 || i === L.length - 1 || i % Math.ceil(L.length / 8) === 0)
    ? `<text x="${X(i)}" y="${H - 4}" text-anchor="middle" font-size="10" fill="var(--muted)">${dmy(d.dt).slice(0, 6)}</text>` : "").join("");
  const r2 = N > 1 ? `<path d="${step(d => d.ranges[1].ce)}" fill="none" stroke="var(--sell)" stroke-width="1.2" stroke-dasharray="4 3" opacity=".6" vector-effect="non-scaling-stroke"/>
    <path d="${step(d => d.ranges[1].pe)}" fill="none" stroke="var(--buy)" stroke-width="1.2" stroke-dasharray="4 3" opacity=".6" vector-effect="non-scaling-stroke"/>` : "";
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="spot and OI range">${grid}${xl}${r2}
    <path d="${step(d => d.ranges[0].ce)}" fill="none" stroke="var(--sell)" stroke-width="2" vector-effect="non-scaling-stroke"/>
    <path d="${step(d => d.ranges[0].pe)}" fill="none" stroke="var(--buy)" stroke-width="2" vector-effect="non-scaling-stroke"/>
    <polyline points="${line(d => d.spot)}" fill="none" stroke="var(--accent)" stroke-width="2.2" vector-effect="non-scaling-stroke"/></svg>
    <div class="legend"><span><i style="background:var(--accent)"></i>Spot close</span><span><i style="background:var(--sell)"></i>R1 call (max CE OI)</span>
      <span><i style="background:var(--buy)"></i>R1 put (max PE OI)</span>${N > 1 ? `<span class="muted">dashed: Range 2</span>` : ""}</div>`;
}

// ------------------------------------------------------------------ CSV
$("#csv").onclick = () => {
  if (!D) return;
  const N = D.top, hdr = ["symbol", "expiry", "date", "dte", "spot", "chg_pts", "chg_pct", "since_start_pts", "since_start_pct"];
  for (let i = 1; i <= N; i++) hdr.push(`r${i}_put`, `r${i}_put_oi`, `r${i}_put_chg_oi`, `r${i}_call`, `r${i}_call_oi`, `r${i}_call_chg_oi`, `r${i}_width`);
  hdr.push("pe_oi_total", "ce_oi_total", "pcr");
  const rows = [hdr];
  D.expiries.forEach(x => x.days.forEach(d => rows.push([D.sym, x.expdt, d.dt, d.dte, d.spot, d.chg, d.pct, d.cum, d.cum_pct,
    ...d.ranges.flatMap(r => [r.pe, r.pe_oi, r.pe_chg, r.ce, r.ce_oi, r.ce_chg, r.width]), d.pe_tot, d.ce_tot, d.pcr])));
  const csv = rows.map(r => r.map(v => v === null || v === undefined ? "" : String(v)).join(",")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = `oi_range_${D.sym}_${D.expiries.map(x => x.expdt).join("_").slice(0, 60)}.csv`;
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

boot();
</script>
</body>
</html>
