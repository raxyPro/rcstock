<?php
/**
 * Straddle tracker (bt-stdl.php): for a symbol and one or more expiries, on every day of each expiry's series
 * (the day after the previous expiry - the previous monthly for a monthly - up to the expiry):
 *   - ATM at the open (call ≈ put at the open, within 5% of the previous close; else the strike nearest the underlying's open)
 *   - straddle cost   = CE open + PE open at that strike
 *   - day close       = CE close + PE close the same day     -> result: long (buyer) = close - cost, short (seller) = cost - close
 *     (the JSON gives the seller's result; the page flips it for the Side switch)
 *   - expiry close    = CE + PE close on the expiry day, or the last day in the data if it is still trading
 *   - underlying: that day's open -> close, day-1 open -> that day's close, that day's close -> expiry (last) close
 * Underlying prices: indices from tblyahoo, stocks from tblcm (series EQ); a day missing there uses the F&O underlying close.
 * A report only - nothing is saved.
 *
 *   page:  bt-stdl.php?sym=NIFTY&exps=2026-10-28,2026-11-25
 *   JSON:  bt-stdl.php?a=report&sym=NIFTY&exps=2026-10-28,2026-11-25
 */
declare(strict_types=1);
require __DIR__ . '/bt_lib.php';

const STDL_INDEX = ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'NIFTYNXT50'];

/** Underlying open / close per day: [map dt => [open|null, close|null, src], source label, note]. */
function stdl_under(string $sym, string $from, string $to): array
{
    $map = [];
    $label = '';
    $note = '';
    if (in_array($sym, STDL_INDEX, true)) {
        $t = null;
        try { $t = oc_table('tblyahoo', false); } catch (Throwable $e) { $t = null; }
        $label = 'tblyahoo';
        if ($t === null) $note = 'table tblyahoo not found';
        else foreach (oc_q("SELECT dt, opn, cls FROM $t WHERE sym = ? AND dt BETWEEN ? AND ? AND cls > 0 ORDER BY dt", [$sym, $from, $to]) as $r) {
            $map[bt_d($r['dt'])] = [$r['opn'] > 0 ? (float)$r['opn'] : null, (float)$r['cls'], 'yahoo'];
        }
    } else {
        $t = oc_cash_table();
        $label = 'tblcm EQ';
        if ($t === null) $note = 'table tblcm not found';
        else foreach (oc_q("SELECT dt, opn, cls FROM $t WHERE sym = ? AND ss = 'EQ' AND dt BETWEEN ? AND ? AND cls > 0 ORDER BY dt", [$sym, $from, $to]) as $r) {
            $map[bt_d($r['dt'])] = [$r['opn'] > 0 ? (float)$r['opn'] : null, (float)$r['cls'], 'cm'];
        }
    }
    // days missing there: the F&O bhavcopy's underlying close (no open)
    foreach (oc_q('SELECT dt, MAX(cash) AS cash FROM ' . bt_fo() . ' WHERE sym = ? AND dt BETWEEN ? AND ? AND cash > 0 GROUP BY dt', [$sym, $from, $to]) as $r) {
        $d = bt_d($r['dt']);
        if (!isset($map[$d])) $map[$d] = [null, (float)$r['cash'], 'fo'];
    }
    ksort($map);
    return [$map, $label, $note];
}

function stdl_report(string $sym, array $exps): array
{
    $fo = bt_fo();
    $E = bt_expiries($sym);
    if (!$E) throw new InvalidArgumentException("no options for $sym in $fo");
    $plan = [];
    foreach ($exps as $e) {
        if (!isset($E[$e])) throw new InvalidArgumentException("$sym has no options expiring $e");
        $plan[] = [$e, bt_prev_expiry($E, $e, $E[$e]['monthly'] ? 'monthly' : 'any')];
    }
    $lo = min(array_map(static fn($x) => $x[1] ?? $E[$x[0]]['first'], $plan));
    [$U, $uLabel, $uNote] = stdl_under($sym, date('Y-m-d', strtotime($lo . ' -20 days')), max($exps));
    $uDays = array_keys($U);
    $prevClose = static function (string $d) use ($U, $uDays): ?float {
        $v = null;
        foreach ($uDays as $x) { if ($x >= $d) break; $v = $U[$x][1]; }
        return $v;
    };
    $pct = static fn($v, $ref) => ($v === null || !$ref) ? null : round($v / $ref * 100, 2);

    $out = [];
    foreach ($plan as [$e, $prev]) {
        $c = [];
        $lot = null;
        foreach (oc_q("SELECT dt, stk, UPPER(opt) AS opt, lot, opn, cls FROM $fo
                       WHERE sym = ? AND expdt = ? AND dt > ? AND dt <= ? AND (UPPER(opt) IN " . BT_CE . ' OR UPPER(opt) IN ' . BT_PE . ')',
            [$sym, $e, $prev ?? '0000-00-00', $e]) as $r) {
            $o = in_array($r['opt'], ['CE', 'C', 'CALL'], true) ? 'CE' : 'PE';
            $c[bt_d($r['dt'])][(string)(float)$r['stk']][$o] = [(float)$r['opn'], $r['cls'] === null ? null : (float)$r['cls']];
            $lot = (int)$r['lot'] ?: $lot;
        }
        if (!$c) { $out[] = ['expdt' => $e, 'series_from' => $prev, 'days' => [], 'skipped' => []]; continue; }
        ksort($c);
        $days = array_keys($c);
        $last = end($days);                                       // expiry day, or the latest day in the data
        $final = $last === $e;
        $d1 = $days[0];
        $u1open = $U[$d1][0] ?? null;
        $u1ref = $u1open ?? $prevClose($d1);                      // no day-1 open: the close before day 1
        $uLast = $U[$last][1] ?? null;

        // the expiry (last-day) close of a contract; if it has no row that day, its last earlier close
        $expClose = static function (string $k, string $opt) use ($c, $days): array {
            for ($i = count($days) - 1; $i >= 0; $i--) {
                $x = $c[$days[$i]][$k][$opt] ?? null;
                if ($x && $x[1] !== null && $x[1] > 0) return [$x[1], $days[$i]];
            }
            return [null, null];
        };

        $rows = [];
        $skipped = [];
        foreach ($days as $d) {
            $chain = $c[$d];
            $stks = array_map('floatval', array_keys($chain));
            sort($stks);
            $pc = $prevClose($d);
            $uo = $U[$d][0] ?? null;
            $uc = $U[$d][1] ?? null;
            $atm = null;
            $by = 'parity';
            $best = null;
            foreach ($stks as $k) {
                if ($pc && abs($k - $pc) > 0.05 * $pc) continue;
                $ce = $chain[(string)$k]['CE'][0] ?? 0;
                $pe = $chain[(string)$k]['PE'][0] ?? 0;
                if ($ce > 0 && $pe > 0 && ($best === null || abs($ce - $pe) < $best)) { $best = abs($ce - $pe); $atm = $k; }
            }
            if ($atm === null) {
                $by = 'nearest';
                $ref = $uo ?? $pc;
                if ($ref === null) { $skipped[] = [$d, 'no underlying price for ATM']; continue; }
                foreach ($stks as $k) if ($atm === null || abs($k - $ref) < abs($atm - $ref)) $atm = $k;
            }
            $K = (string)$atm;
            $ce = $chain[$K]['CE'] ?? null;
            $pe = $chain[$K]['PE'] ?? null;
            if (!$ce || !$pe || !($ce[0] > 0) || !($pe[0] > 0)) { $skipped[] = [$d, 'no open price for the ATM CE or PE ' . ss_fmt($atm)]; continue; }
            $cost = $ce[0] + $pe[0];
            $close = ($ce[1] ?? 0) > 0 && ($pe[1] ?? 0) > 0 ? $ce[1] + $pe[1] : null;
            [$ceX, $ceXd] = $expClose($K, 'CE');
            [$peX, $peXd] = $expClose($K, 'PE');
            $expV = ($ceX !== null && $peX !== null) ? $ceX + $peX : null;
            $dayRes = $close === null ? null : round($cost - $close, 2);
            $expRes = $expV === null ? null : round($cost - $expV, 2);
            $rows[] = [
                'dt' => $d, 'dte' => (int)round((strtotime($e) - strtotime($d)) / 86400),
                'u_src' => $U[$d][2] ?? null, 'u_open' => $uo, 'u_close' => $uc, 'u_prev' => $pc,
                'u_day' => ($uo !== null && $uc !== null) ? round($uc - $uo, 2) : null, 'u_day_pct' => ($uo !== null && $uc !== null) ? $pct($uc - $uo, $uo) : null,
                'u_from1' => ($u1ref !== null && $uc !== null) ? round($uc - $u1ref, 2) : null, 'u_from1_pct' => ($u1ref !== null && $uc !== null) ? $pct($uc - $u1ref, $u1ref) : null,
                'u_to_exp' => ($uc !== null && $uLast !== null) ? round($uLast - $uc, 2) : null, 'u_to_exp_pct' => ($uc !== null && $uLast !== null) ? $pct($uLast - $uc, $uc) : null,
                'atm' => $atm, 'atm_by' => $by,
                'ce_open' => $ce[0], 'pe_open' => $pe[0], 'cost' => round($cost, 2), 'cost_pct' => $uo ? $pct($cost, $uo) : ($pc ? $pct($cost, $pc) : null),
                'ce_close' => $ce[1], 'pe_close' => $pe[1], 'close' => $close === null ? null : round($close, 2),
                'day_res' => $dayRes, 'day_res_pct' => $pct($dayRes, $cost),
                'ce_exp' => $ceX, 'pe_exp' => $peX, 'exp_val' => $expV === null ? null : round($expV, 2),
                'exp_stale' => ($ceXd !== null && $ceXd !== $last) || ($peXd !== null && $peXd !== $last),
                'exp_res' => $expRes, 'exp_res_pct' => $pct($expRes, $cost),
                'be_lo' => round($atm - $cost, 2), 'be_hi' => round($atm + $cost, 2),
                'inside' => $uLast === null ? null : ($uLast > $atm - $cost && $uLast < $atm + $cost),
            ];
        }
        $out[] = ['expdt' => $e, 'series_from' => $prev, 'last' => $last, 'final' => $final, 'lot' => $lot,
            'day1' => $d1, 'u_day1_open' => $u1open, 'u_day1_ref' => $u1ref, 'u_last' => $uLast, 'days' => $rows, 'skipped' => $skipped];
    }
    return ['sym' => $sym, 'under' => $uLabel, 'under_note' => $uNote, 'expiries' => $out];
}

function ss_fmt(float $v): string
{
    return rtrim(rtrim(number_format($v, 2, '.', ''), '0'), '.');
}

if (($_GET['a'] ?? '') === 'report') {
    @set_time_limit(180);
    try {
        $sym = strtoupper(trim((string)($_GET['sym'] ?? '')));
        if ($sym === '') throw new InvalidArgumentException('symbol missing');
        $exps = array_values(array_unique(array_filter(array_map('trim', explode(',', (string)($_GET['exps'] ?? ''))),
            static fn($v) => (bool)preg_match('/^\d{4}-\d{2}-\d{2}$/', $v))));
        sort($exps);
        if (!$exps) throw new InvalidArgumentException('tick at least one expiry');
        if (count($exps) > 60) throw new InvalidArgumentException('at most 60 expiries at a time');
        bt_out(stdl_report($sym, $exps));
    } catch (InvalidArgumentException $e) {
        bt_fail($e->getMessage());
    } catch (Throwable $e) {
        bt_fail($e->getMessage(), 500);
    }
}

$setupError = '';
try {
    bt_fo();
} catch (Throwable $e) {
    $setupError = $e->getMessage();
}
?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Straddle Tracker</title>
<?= bt_style() ?>
<style>
table.t td.u { background: color-mix(in srgb, var(--soft) 60%, transparent); }
.stale { color: var(--muted); font-size: 10px; }
.in { color: var(--buy); font-weight: 600; } .out { color: var(--sell); font-weight: 600; }
.src { font-size: 10px; color: var(--muted); }
.mini { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 900px) { .mini { grid-template-columns: 1fr; } }
.mini svg { width: 100%; height: 150px; display: block; }
.mini h3 { font-size: 12px; margin: 0 0 4px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .3px; }
</style>
</head>
<body>
<header>
  <h1>Straddle tracker</h1>
  <a href="bt.php">← backtests</a>
  <a href="oc.php" class="small">option chain</a>
</header>
<main>
<?php if ($setupError !== ''): ?><div class="error"><?= h($setupError) ?></div><?php endif; ?>
  <section class="card">
    <div class="card-b">
      <div class="form">
        <div><label for="sym">Symbol</label><input id="sym" list="symList" autocomplete="off" spellcheck="false" style="text-transform:uppercase"><datalist id="symList"></datalist></div>
        <div><label for="side">Side</label><select id="side"><option value="long">Long straddle (buyer)</option><option value="short">Short straddle (seller)</option></select></div>
        <div><label for="show">Results in</label><select id="show"><option value="pts">points</option><option value="lot">₹ per lot</option></select></div>
        <div><label for="order">Days</label><select id="order"><option value="asc">oldest first</option><option value="desc">latest first</option></select></div>
        <div class="run"><button class="primary" id="run">Show</button><button id="csv" disabled>CSV</button></div>
      </div>
      <div class="exbox">
        <div class="exh"><b>Expiries</b> <span class="muted small" id="exCount"></span><span class="grow"></span>
          <button class="ghost tiny" data-q="monthly">monthly</button><button class="ghost tiny" data-q="weekly">weekly</button>
          <button class="ghost tiny" data-q="last3">last 3 monthly</button><button class="ghost tiny" data-q="near">near 2</button>
          <button class="ghost tiny" data-q="none">none</button><button class="ghost tiny" id="exFresh" title="read the list again from the database">↻</button></div>
        <div id="exList" class="exlist"><span class="muted small">loading…</span></div>
      </div>
      <div class="desc">On every day of each expiry's series (from the day after the previous expiry; the previous monthly for a monthly): the <b>ATM straddle at the open</b>
        (strike where call ≈ put at the open), its <b>cost</b> (CE + PE open), its value at that <b>day's close</b> and at the <b>expiry close</b> (or the last day in the data while it is still trading).
        <b>Result</b> follows the <b>Side</b>: long (buyer) = value − cost, short (seller) = cost − value. <b>BE</b> = ATM ± cost; the expiry (last) close ending <i>outside</i> it is a win for the buyer, <i>inside</i> for the seller.
        Underlying: indices from <b>tblyahoo</b>, stocks from <b>tblcm</b> (series EQ); a day missing there uses the F&amp;O underlying close (marked <span class="src">fo</span>, no open).
        <b>Day</b> = that day's open → close; <b>from day 1</b> = day-1 open → that day's close; <b>to expiry</b> = that day's close → expiry (last) close.</div>
    </div>
  </section>
  <div id="msg"></div>
  <div id="out"></div>
</main>
<script src="bt_view.js"></script>
<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const { dmy, wd, esc, f2, pn } = BTV;
const sg = (v, dp = 2) => v === null || v === undefined || isNaN(v) ? "-" : (v > 0 ? "+" : "") + Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
const pc = v => v === null || v === undefined ? "" : `<div class="small ${pn(v)}">${sg(v)}%</div>`;
const store = { get(k, d) { try { const v = localStorage.getItem("stdl." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
                set(k, v) { try { localStorage.setItem("stdl." + k, JSON.stringify(v)); } catch { /* private window */ } } };
async function getJ(url, params) {
  const r = await fetch(url + "?" + new URLSearchParams(params));
  const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
const api = (a, p) => getJ("oc_api.php", { a, ...p });
const EX = { list: [], on: new Set(), sym: "" };
let D = null;

async function boot() {
  let meta;
  try { meta = await api("meta", {}); } catch (e) { $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; return; }
  const saved = store.get("form", {}), u = new URLSearchParams(location.search);
  $("#sym").value = (u.get("sym") || saved.sym || "NIFTY").toUpperCase();
  ["side", "show", "order"].forEach(k => { if (saved[k]) $("#" + k).value = saved[k]; });
  try { $("#symList").innerHTML = (await api("symbols", { dt: meta.latest })).map(s => `<option value="${esc(s)}">`).join(""); } catch { /* optional */ }
  const want = (u.get("exps") || "").split(",").filter(Boolean);
  await loadExpiries(want.length ? want : store.get("exps." + $("#sym").value, null));
  if (u.get("sym") && EX.on.size) run();
}
async function loadExpiries(want, fresh = false) {
  const sym = $("#sym").value.trim().toUpperCase();
  $("#exList").innerHTML = `<span class="muted small">reading the expiries of ${esc(sym)}…</span>`;
  try { EX.list = await api("expiries", fresh ? { sym, fresh: 1 } : { sym }); }
  catch (e) { EX.list = []; $("#exList").innerHTML = `<span class="neg small">${esc(e.message)}</span>`; $("#exCount").textContent = ""; return; }
  EX.sym = sym;
  const have = new Set(EX.list.map(e => e.expdt));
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
["side", "show", "order"].forEach(k => $("#" + k).addEventListener("change", () => { store.set("form", formVals()); if (D) render(); }));
document.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.closest(".form")) run(); });
const formVals = () => ({ sym: $("#sym").value.trim().toUpperCase(), side: $("#side").value, show: $("#show").value, order: $("#order").value });

async function run() {
  $("#sym").value = $("#sym").value.trim().toUpperCase();
  if ($("#sym").value !== EX.sym) await loadExpiries(store.get("exps." + $("#sym").value, null));
  if (!EX.on.size) { $("#msg").innerHTML = `<div class="error">Tick at least one expiry.</div>`; return; }
  const p = formVals(), exps = [...EX.on].sort();
  store.set("form", p); store.set("exps." + p.sym, exps);
  history.replaceState(null, "", "?" + new URLSearchParams({ sym: p.sym, exps: exps.join(",") }));
  $("#msg").innerHTML = ""; document.body.classList.add("loading"); $("#run").textContent = "Loading…";
  try { D = await getJ("bt-stdl.php", { a: "report", sym: p.sym, exps: exps.join(",") }); render(); }
  catch (e) { D = null; $("#out").innerHTML = ""; $("#csv").disabled = true; $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; }
  finally { document.body.classList.remove("loading"); $("#run").textContent = "Show"; }
}

// ------------------------------------------------------------------ report
function spark(vals, color, fmt) {
  const pts = vals.map((v, i) => [i, v]).filter(p => p[1] !== null && p[1] !== undefined);
  if (pts.length < 2) return `<div class="muted small">not enough days</div>`;
  const W = 600, H = 150, p = 8, ys = pts.map(q => q[1]);
  let lo = Math.min(...ys), hi = Math.max(...ys); const pad = (hi - lo) * .08 || 1; lo -= pad; hi += pad;
  const X = i => p + i * (W - 2 * p) / Math.max(1, vals.length - 1), Y = v => p + (hi - v) * (H - 2 * p) / (hi - lo);
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img">
    <text x="${W - p}" y="${p + 8}" text-anchor="end" font-size="11" fill="var(--muted)">${fmt(hi - pad)}</text>
    <text x="${W - p}" y="${H - p}" text-anchor="end" font-size="11" fill="var(--muted)">${fmt(lo + pad)}</text>
    <polyline points="${pts.map(q => `${X(q[0])},${Y(q[1])}`).join(" ")}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke"/>
    ${pts.map(q => `<circle cx="${X(q[0])}" cy="${Y(q[1])}" r="2.5" fill="${color}"/>`).join("")}</svg>`;
}
function render() {
  $("#csv").disabled = !D;
  const lotMode = $("#show").value === "lot", desc = $("#order").value === "desc";
  const long = $("#side").value === "long", S = long ? -1 : 1, who = long ? "Buyer" : "Seller";     // JSON results are the seller's
  const res = (d, k) => d[k] === null || d[k] === undefined ? null : S * d[k];
  const win = inside => inside === null ? null : long ? !inside : inside;
  const meta = Object.fromEntries(EX.list.map(e => [e.expdt, e]));
  $("#out").innerHTML = (D.under_note ? `<div class="error">${esc(D.under_note)} - using the F&amp;O underlying close</div>` : "") + D.expiries.map(x => {
    const L = x.days, m = x.lot && lotMode ? x.lot : 1, r = v => v === null || v === undefined ? null : v * m;
    const unit = lotMode && x.lot ? ` <span class="muted small">(₹ per lot of ${x.lot})</span>` : ` <span class="muted small">(points)</span>`;
    if (!L.length) return `<section class="card"><div class="card-h"><h2>${esc(D.sym)} · ${dmy(x.expdt)}</h2><span class="muted small">no days could be priced</span></div></section>`;
    const n = L.length, okD = L.filter(d => d.day_res !== null), okE = L.filter(d => d.exp_res !== null);
    const beW = L.filter(d => win(d.inside)).length, beN = L.filter(d => d.inside !== null).length;
    const avg = a => a.length ? a.reduce((s, v) => s + v, 0) / a.length : null;
    const kpi = (k, v, c = "") => `<div class="kpi"><div class="k">${k}</div><div class="v ${c}">${v}</div></div>`;
    const avgCost = avg(L.map(d => d.cost)), avgDay = avg(okD.map(d => res(d, "day_res"))), avgExp = avg(okE.map(d => res(d, "exp_res")));
    const kpis = kpi("Underlying", `${f2(x.u_day1_ref)} → ${f2(x.u_last)}`) + kpi("Move", `${sg(x.u_last - x.u_day1_ref)} (${sg(x.u_day1_ref ? (x.u_last - x.u_day1_ref) / x.u_day1_ref * 100 : null)}%)`, pn(x.u_last - x.u_day1_ref))
      + kpi("Avg cost", f2(r(avgCost))) + kpi(`${who} wins by close`, `${okD.filter(d => res(d, "day_res") > 0).length} / ${okD.length}`) + kpi("Avg day result", sg(r(avgDay)), pn(avgDay))
      + kpi(x.final ? `${who} wins at expiry` : `${who} ahead now`, `${okE.filter(d => res(d, "exp_res") > 0).length} / ${okE.length}`) + kpi(x.final ? "Avg expiry result" : "Avg result to date", sg(r(avgExp)), pn(avgExp))
      + kpi(long ? "Expiry close outside BE" : "Expiry close inside BE", `${beW} / ${beN}`);
    const idx = L.map((_, i) => i); if (desc) idx.reverse();
    const body = idx.map(i => { const d = L[i];
      return `<tr class="${d.dt === x.expdt ? "sel" : ""}"><td class="l"><a href="oc.php?sym=${encodeURIComponent(D.sym)}&dt=${d.dt}" title="open this day's chain">${dmy(d.dt)}</a> <span class="muted small">${wd(d.dt)}</span></td><td>${d.dte}</td>
        <td class="gl u">${f2(d.u_open)}</td><td class="u">${f2(d.u_close)}${d.u_src && d.u_src !== "yahoo" && d.u_src !== "cm" ? ` <span class="src">${esc(d.u_src)}</span>` : ""}</td>
        <td class="u ${pn(d.u_day)}">${sg(d.u_day)}${pc(d.u_day_pct)}</td><td class="u ${pn(d.u_from1)}">${sg(d.u_from1)}${pc(d.u_from1_pct)}</td><td class="u ${pn(d.u_to_exp)}">${sg(d.u_to_exp)}${pc(d.u_to_exp_pct)}</td>
        <td class="gl"><b>${f2(d.atm).replace(/\.00$/, "")}</b>${d.atm_by !== "parity" ? ` <span class="src" title="no call ≈ put match: nearest the underlying's open">near</span>` : ""}</td>
        <td title="CE ${f2(d.ce_open)} + PE ${f2(d.pe_open)}"><b>${f2(r(d.cost))}</b>${d.cost_pct !== null ? `<div class="small muted">${d.cost_pct}% of spot</div>` : ""}</td>
        <td class="gl" title="CE ${f2(d.ce_close)} + PE ${f2(d.pe_close)}">${f2(r(d.close))}</td><td class="${pn(res(d, "day_res"))}">${sg(r(res(d, "day_res")))}${pc(res(d, "day_res_pct"))}</td>
        <td class="gl" title="CE ${f2(d.ce_exp)} + PE ${f2(d.pe_exp)}">${f2(r(d.exp_val))}${d.exp_stale ? ` <span class="stale" title="a leg had no row on the last day: its last earlier close">stale</span>` : ""}</td>
        <td class="${pn(res(d, "exp_res"))}">${sg(r(res(d, "exp_res")))}${pc(res(d, "exp_res_pct"))}</td>
        <td class="small">${f2(d.be_lo).replace(/\.00$/, "")} – ${f2(d.be_hi).replace(/\.00$/, "")}<div class="${win(d.inside) ? "in" : win(d.inside) === false ? "out" : ""}">${d.inside === null ? "" : d.inside ? "inside" : "outside"}</div></td></tr>`; }).join("");
    const expLbl = x.final ? "at expiry close" : `at last close ${dmy(x.last)} (still trading)`;
    const sk = x.skipped.length ? `<div class="card-b small muted">Skipped: ${x.skipped.map(s => `${dmy(s[0])} (${esc(s[1])})`).join(" · ")}</div>` : "";
    return `<section class="card">
      <div class="card-h"><h2>${esc(D.sym)} · expiry ${dmy(x.expdt)}${meta[x.expdt] && meta[x.expdt].monthly ? ` <span class="muted small">monthly</span>` : ""}</h2>
        <span class="chip">${long ? "Long straddle" : "Short straddle"}</span><span class="muted small">${n} days · ${dmy(x.day1)} → ${dmy(x.last)}${x.series_from ? ` · series after ${dmy(x.series_from)}` : ""} · underlying ${esc(D.under)}</span>${unit}
        <span class="grow"></span><div class="kpis">${kpis}</div></div>
      <div class="card-b mini"><div><h3>Underlying close</h3>${spark(L.map(d => d.u_close), "var(--s1)", f2)}</div>
        <div><h3>Straddle cost at the open${lotMode && x.lot ? " (₹/lot)" : ""}</h3>${spark(L.map(d => r(d.cost)), "var(--s4)", f2)}</div></div>
      <div class="scroll"><table class="t"><thead>
        <tr><th class="l" rowspan="2">Date</th><th rowspan="2">DTE</th><th class="gl" colspan="5" style="text-align:center">Underlying</th>
          <th class="gl" colspan="2" style="text-align:center">Straddle at open</th><th class="gl" colspan="2" style="text-align:center">Day close</th>
          <th class="gl" colspan="2" style="text-align:center">${expLbl}</th><th rowspan="2" title="ATM ± cost; is the expiry (last) close inside?">BE range</th></tr>
        <tr><th class="gl">Open</th><th>Close</th><th>Day</th><th>From day 1</th><th>To expiry</th><th class="gl">ATM</th><th>Cost</th>
          <th class="gl">Value</th><th title="${long ? "buyer: value − cost" : "seller: cost − value"}">Result</th><th class="gl">Value</th><th title="${long ? "buyer: value − cost" : "seller: cost − value"}">Result</th></tr></thead>
        <tbody>${body}</tbody></table></div>${sk}</section>`;
  }).join("");
}

$("#csv").onclick = () => {
  if (!D) return;
  const H = ["symbol", "expiry", "date", "dte", "u_src", "u_open", "u_close", "u_day", "u_day_pct", "u_from_day1", "u_from_day1_pct", "u_to_expiry", "u_to_expiry_pct",
    "atm", "atm_by", "ce_open", "pe_open", "cost", "cost_pct_spot", "ce_close", "pe_close", "close_value", "day_result", "day_result_pct",
    "ce_expiry", "pe_expiry", "expiry_value", "expiry_result", "expiry_result_pct", "expiry_final", "be_lo", "be_hi", "expiry_inside_be", "lot", "side"];
  const S = $("#side").value === "long" ? -1 : 1, f = v => v === null || v === undefined ? null : S * v;
  const rows = [H];
  D.expiries.forEach(x => x.days.forEach(d => rows.push([D.sym, x.expdt, d.dt, d.dte, d.u_src, d.u_open, d.u_close, d.u_day, d.u_day_pct, d.u_from1, d.u_from1_pct,
    d.u_to_exp, d.u_to_exp_pct, d.atm, d.atm_by, d.ce_open, d.pe_open, d.cost, d.cost_pct, d.ce_close, d.pe_close, d.close, f(d.day_res), f(d.day_res_pct),
    d.ce_exp, d.pe_exp, d.exp_val, f(d.exp_res), f(d.exp_res_pct), x.final ? 1 : 0, d.be_lo, d.be_hi, d.inside === null ? "" : d.inside ? 1 : 0, x.lot, $("#side").value])));
  const csv = rows.map(r => r.map(v => v === null || v === undefined ? "" : String(v)).join(",")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = `straddle_${D.sym}_${D.expiries.map(x => x.expdt).join("_").slice(0, 60)}.csv`;
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
boot();
</script>
</body>
</html>
