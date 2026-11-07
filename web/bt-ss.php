<?php
/**
 * Backtest: short straddle / strangle (bt-ss.php). Every run is saved (bt_run / bt_trade) and listed in bt.php.
 *
 * Entry at the OPEN: find ATM (default: the strike nearest the underlying's open - tblyahoo for indices, tblcm EQ for stocks;
 * on a day without an open, call ≈ put at the open. Other choices: call ≈ put at the open, nearest previous close), SELL the CE `sell` strikes above ATM and the PE
 * `sell` strikes below (0 = straddle), and if `hedge` > 0 BUY the CE / PE `hedge` strikes beyond the sold ones.
 * Credit C = sold opens - bought opens (per unit). Position value V = sold prices - bought prices (cost to close).
 *   SL (% of C):  exit when V >= C x (1 + SL%), filled at the SL level; a later day that OPENS beyond it fills at that open (SL-gap).
 *                 Checked on  hl      = High / Low by direction (default): the worse of "underlying at its high" (every CE at its high,
 *                                       every PE at its low) and "underlying at its low" (CEs at their low, PEs at their high)
 *                             extreme = every sold leg at its high and every bought leg at its low at the same time (harshest)
 *                             close   = the close only (fills at the close)
 *   PT (% of C):  exit at the close when V(close) <= C x (1 - PT%).
 *   Otherwise: intraday = buy back at that day's close; hold = carry day to day, exit at the expiry-day close.
 * Days: chosen expiries (each from the day after the previous expiry - the previous monthly for a monthly),
 *       current week = the nearest expiry on every day From - To (dates),
 *       current month = every monthly expiry From expiry - To expiry, each over its full series (day after the previous monthly -> expiry).
 * P&L = (C - V exit) x lot x lots - charges per leg x legs. EOD bhavcopy prices (tblfo).
 */
declare(strict_types=1);
require __DIR__ . '/bt_lib.php';

function ss_params(array $in): array
{
    $sym = strtoupper(trim((string)($in['sym'] ?? '')));
    if ($sym === '') throw new InvalidArgumentException('symbol missing');
    $mode = in_array($in['mode'] ?? '', ['exp', 'week', 'month'], true) ? $in['mode'] : 'exp';
    $isDate = static fn($v) => (bool)preg_match('/^\d{4}-\d{2}-\d{2}$/', (string)$v);
    $exps = [];
    $from = $to = null;
    if ($mode === 'exp') {
        $exps = array_values(array_unique(array_filter(array_map('trim', array_map('strval', (array)($in['exps'] ?? []))), $isDate)));
        sort($exps);
        if (!$exps) throw new InvalidArgumentException('tick at least one expiry');
        if (count($exps) > 150) throw new InvalidArgumentException('at most 150 expiries per run');
    } elseif ($mode === 'month') {
        $from = (string)($in['from_exp'] ?? '');
        $to = (string)($in['to_exp'] ?? '');
        if (!$isDate($from) || !$isDate($to) || $from > $to) throw new InvalidArgumentException('choose a From expiry and a To expiry (From first)');
    } else {
        $from = (string)($in['from'] ?? '');
        $to = (string)($in['to'] ?? '');
        if (!$isDate($from) || !$isDate($to) || $from > $to) throw new InvalidArgumentException('give a From and To date (From before To)');
    }
    return [
        'sym' => $sym, 'mode' => $mode, 'exps' => $exps, 'from' => $from, 'to' => $to,
        'hold' => ($in['hold'] ?? '') === 'expiry' ? 'expiry' : 'intraday',
        'sell' => max(0, min(20, (int)($in['sell'] ?? 0))),
        'hedge' => max(0, min(40, (int)($in['hedge'] ?? 0))),
        'sl' => max(0.0, min(1000.0, (float)($in['sl'] ?? 0))),
        'pt' => max(0.0, min(100.0, (float)($in['pt'] ?? 0))),
        'slcheck' => in_array($in['slcheck'] ?? '', ['close', 'extreme'], true) ? $in['slcheck'] : 'hl',
        'atm' => in_array($in['atm'] ?? '', ['parity', 'prev'], true) ? $in['atm'] : 'open',
        'lots' => max(1, (int)($in['lots'] ?? 1)),
        'cost' => max(0.0, (float)($in['cost'] ?? 0)),
        'mindte' => max(0, (int)($in['mindte'] ?? 0)),
        'name' => trim((string)($in['name'] ?? '')),
    ];
}

function ss_num(float $v): string
{
    return rtrim(rtrim(number_format($v, 2, '.', ''), '0'), '.');
}

function ss_describe(array $p): string
{
    $when = $p['mode'] === 'exp' ? count($p['exps']) . ' expiries'
        : ($p['mode'] === 'week' ? "current week {$p['from']}→{$p['to']}" : "current month, expiries {$p['from']}→{$p['to']}");
    $sell = $p['sell'] ? "strangle ATM±{$p['sell']}" : 'ATM straddle';
    return "{$p['sym']} · $sell" . ($p['hedge'] ? " · hedge +{$p['hedge']}" : '') . ' · ' . ($p['hold'] === 'expiry' ? 'hold to expiry' : 'intraday')
        . ' · SL ' . ($p['sl'] ? ss_num($p['sl']) . '%' . (['hl' => ' (H/L)', 'extreme' => ' (H/L extreme)', 'close' => ' (close)'][$p['slcheck']]) : 'off')
        . ' · PT ' . ($p['pt'] ? ss_num($p['pt']) . '%' : 'off') . " · $when";
}

/** Which expiries, and from which day each one is traded: [[expdt, previous expiry or null], ...] */
function ss_plan(array $p, array $E): array
{
    $plan = [];
    if ($p['mode'] === 'exp') {
        foreach ($p['exps'] as $e) {
            if (!isset($E[$e])) throw new InvalidArgumentException("{$p['sym']} has no options expiring $e");
            $plan[] = [$e, bt_prev_expiry($E, $e, $E[$e]['monthly'] ? 'monthly' : 'any')];
        }
        return $plan;
    }
    if ($p['mode'] === 'month') {                               // monthly expiries From expiry - To expiry, each over its full series
        foreach ($E as $e => $info) {
            if ($info['monthly'] && $e >= $p['from'] && $e <= $p['to']) $plan[] = [$e, bt_prev_expiry($E, $e, 'monthly')];
        }
        if (!$plan) throw new InvalidArgumentException("no {$p['sym']} monthly expiries from {$p['from']} to {$p['to']}");
        if (count($plan) > 150) throw new InvalidArgumentException('at most 150 expiries per run');
        return $plan;
    }
    $rule = 'any';
    foreach ($E as $e => $info) {
        if ($rule === 'monthly' && !$info['monthly']) continue;
        if ($e < $p['from'] || $info['first'] > $p['to']) continue;
        $prev = bt_prev_expiry($E, $e, $rule);
        if ($prev !== null && $prev >= $p['to']) continue;
        $plan[] = [$e, $prev];
    }
    if (!$plan) throw new InvalidArgumentException("no {$p['sym']} expiries between {$p['from']} and {$p['to']}");
    if (count($plan) > 150) throw new InvalidArgumentException('that is ' . count($plan) . ' expiries - choose a shorter range (at most 150)');
    return $plan;
}

function ss_run(array $p): array
{
    $fo = bt_fo();
    $E = bt_expiries($p['sym']);
    if (!$E) throw new InvalidArgumentException("no options for {$p['sym']} in $fo");
    $plan = ss_plan($p, $E);
    $lo = $p['mode'] === 'week' ? $p['from'] : '0000-00-00';     // chosen expiries and current month: whole series
    $hi = $p['mode'] === 'week' ? $p['to'] : '9999-12-31';
    $spanLo = min(array_map(static fn($x) => $x[1] ?? $E[$x[0]]['first'], $plan));
    if ($lo > $spanLo) $spanLo = $lo;
    $spot = bt_spots($p['sym'], date('Y-m-d', strtotime($spanLo . ' -20 days')), max(array_map(static fn($x) => $x[0], $plan)));
    $uOpen = [];                                                 // the underlying's open per day (tblyahoo / tblcm)
    foreach (oc_cash($p['sym'], date('Y-m-d', strtotime($spanLo . ' -20 days')), max(array_map(static fn($x) => $x[0], $plan))) as $d => $x) {
        if (!empty($x['opn'])) $uOpen[$d] = (float)$x['opn'];
    }

    $trades = [];
    $skipped = [];
    foreach ($plan as [$e, $prev]) {
        $after = $prev ?? '0000-00-00';
        $dHi = $p['hold'] === 'intraday' ? min($e, $hi) : $e;
        $c = [];
        $lot = [];
        foreach (oc_q("SELECT dt, stk, UPPER(opt) AS opt, lot, opn, hgh, low, cls, cash FROM $fo
                       WHERE sym = ? AND expdt = ? AND dt > ? AND dt >= ? AND dt <= ? AND (UPPER(opt) IN " . BT_CE . ' OR UPPER(opt) IN ' . BT_PE . ')',
            [$p['sym'], $e, $after, $lo, $dHi]) as $r) {
            $d = bt_d($r['dt']);
            $o = in_array($r['opt'], ['CE', 'C', 'CALL'], true) ? 'CE' : 'PE';
            $c[$d][(string)(float)$r['stk']][$o] = [(float)$r['opn'], (float)$r['hgh'], (float)$r['low'], $r['cls'] === null ? null : (float)$r['cls']];
            $lot[$d] = (int)$r['lot'];
            if ($r['cash'] !== null && (float)$r['cash'] > 0 && !isset($spot[$d])) $spot[$d] = (float)$r['cash'];
        }
        if (!$c) { $skipped[] = [null, $e, 'no data in range']; continue; }
        ksort($c);
        ksort($spot);
        $days = array_keys($c);
        $starts = [];
        if ($p['hold'] === 'intraday') {
            foreach ($days as $i => $d) {
                if ($d > $hi) break;
                $dte = (int)round((strtotime($e) - strtotime($d)) / 86400);
                if ($dte < $p['mindte']) { $skipped[] = [$d, $e, "days to expiry $dte < {$p['mindte']}"]; continue; }
                $starts[] = $i;
            }
        } elseif ($days[0] <= $hi) {
            $starts[] = 0;
        }
        foreach ($starts as $i) {
            $t = ss_trade($p, $e, $days, $i, $c, $lot, $spot, $uOpen);
            if (isset($t['skip'])) { $skipped[] = [$days[$i], $e, $t['skip']]; continue; }
            $t['seq'] = count($trades) + 1;
            $trades[] = $t;
        }
    }
    return [$trades, $skipped];
}

/** The underlying's close on the last day before $d. */
function ss_prev_spot(array $spot, string $d): ?float
{
    $v = null;
    foreach ($spot as $x => $s) {
        if ($x >= $d) break;
        $v = $s;
    }
    return $v;
}

function ss_trade(array $p, string $e, array $days, int $i0, array $c, array $lot, array $spot, array $uOpen = []): array
{
    $d0 = $days[$i0];
    $chain = $c[$d0];
    $stks = array_map('floatval', array_keys($chain));
    sort($stks);
    $ps = ss_prev_spot($spot, $d0);
    $atm = null;
    $atmBy = $p['atm'];
    $uo = $uOpen[$d0] ?? null;
    if ($p['atm'] === 'open' && $uo !== null) {                  // the strike nearest the underlying's open
        foreach ($stks as $k) {
            $x = $chain[(string)$k];
            if (!(($x['CE'][0] ?? 0) > 0 && ($x['PE'][0] ?? 0) > 0)) continue;   // both legs must have traded at the open
            if ($atm === null || abs($k - $uo) < abs($atm - $uo)) $atm = $k;
        }
    }
    if ($p['atm'] === 'open' && $atm === null) $atmBy = 'parity';   // no open that day: call ≈ put at the open
    if ($atmBy === 'parity') {                               // the strike where call and put opened closest to each other
        $best = null;
        foreach ($stks as $k) {
            if ($ps && abs($k - $ps) > 0.05 * $ps) continue;    // only strikes near the market
            $ce = $chain[(string)$k]['CE'][0] ?? 0;
            $pe = $chain[(string)$k]['PE'][0] ?? 0;
            if ($ce > 0 && $pe > 0 && ($best === null || abs($ce - $pe) < $best)) { $best = abs($ce - $pe); $atm = $k; }
        }
        if ($atm === null) $atmBy = 'prev';
    }
    if ($atm === null) {
        $ref = $ps ?? ($spot[$d0] ?? null);
        if ($ref === null) return ['skip' => 'no spot price for ATM'];
        foreach ($stks as $k) if ($atm === null || abs($k - $ref) < abs($atm - $ref)) $atm = $k;
    }
    $ai = array_search($atm, $stks, true);
    $want = [['sell', 'CE', $ai + $p['sell']], ['sell', 'PE', $ai - $p['sell']]];
    if ($p['hedge'] > 0) {
        $want[] = ['buy', 'CE', $ai + $p['sell'] + $p['hedge']];
        $want[] = ['buy', 'PE', $ai - $p['sell'] - $p['hedge']];
    }
    $legs = [];
    foreach ($want as [$side, $opt, $idx]) {
        if (!isset($stks[$idx])) return ['skip' => "no $opt strike " . ($idx - $ai > 0 ? '+' : '') . ($idx - $ai) . ' strikes from ATM ' . ss_num($atm)];
        $k = $stks[$idx];
        $o = $chain[(string)$k][$opt][0] ?? 0;
        if (!($o > 0)) return ['skip' => "no trade at the open in $side $opt " . ss_num($k)];
        $legs[] = ['side' => $side, 'opt' => $opt, 'stk' => $k, 'entry' => $o, 'last' => $o, 'exit' => null];
    }
    $sgn = static fn($L) => $L['side'] === 'sell' ? 1 : -1;
    $credit = 0.0;
    foreach ($legs as $L) $credit += $sgn($L) * $L['entry'];
    if ($credit <= 0) return ['skip' => 'net credit is not positive'];
    $slLvl = $p['sl'] > 0 ? $credit * (1 + $p['sl'] / 100) : null;
    $ptLvl = $p['pt'] > 0 ? $credit * (1 - $p['pt'] / 100) : null;
    $qty = max(1, $lot[$d0] ?? 1) * $p['lots'];
    $charges = $p['cost'] * count($legs);
    $iEnd = $p['hold'] === 'intraday' ? $i0 : count($days) - 1;

    $path = [];
    $exitV = null;
    $reason = null;
    $exitDt = null;
    for ($j = $i0; $j <= $iEnd; $j++) {
        $d = $days[$j];
        $vo = $vc = $vUp = $vDn = $vEx = 0.0;
        foreach ($legs as &$L) {
            $row = $c[$d][(string)$L['stk']][$L['opt']] ?? null;          // [open, high, low, close]; missing -> last price (stale)
            $cl = ($row && $row[3] !== null && $row[3] > 0) ? $row[3] : $L['last'];
            $op = ($row && $row[0] > 0) ? $row[0] : $L['last'];
            $hg = ($row && $row[1] > 0) ? $row[1] : max($op, $cl);
            $lw = ($row && $row[2] > 0) ? $row[2] : min($op, $cl);
            $s = $sgn($L);
            $vo += $s * ($j === $i0 ? $L['entry'] : $op);
            $ce = $L['opt'] === 'CE';
            $vUp += $s * ($ce ? $hg : $lw);                                 // underlying at its high: calls at their high, puts at their low
            $vDn += $s * ($ce ? $lw : $hg);                                 // underlying at its low
            $vEx += $s > 0 ? $hg : -$lw;                                    // extreme: sold legs at their high, bought at their low
            $vc += $s * $cl;
            $L['last'] = $cl;
            $L['exit'] = $cl;
        }
        unset($L);
        $vw = $p['slcheck'] === 'extreme' ? $vEx : max($vUp, $vDn);
        if ($j > $i0 && $slLvl !== null && $vo >= $slLvl) { $exitV = $vo; $reason = 'SL-gap'; }
        elseif ($slLvl !== null && ($p['slcheck'] === 'close' ? $vc : $vw) >= $slLvl) { $exitV = $p['slcheck'] === 'close' ? $vc : $slLvl; $reason = 'SL'; }
        elseif ($ptLvl !== null && $vc <= $ptLvl) { $exitV = $vc; $reason = 'PT'; }
        elseif ($j === $iEnd) { $exitV = $vc; $reason = $d === $e ? 'expiry' : ($p['hold'] === 'intraday' ? 'close' : 'open'); }
        $mark = $exitV ?? $vc;
        $path[] = [$d, $spot[$d] ?? null, round($vc, 2), round($vw, 2), round(($credit - $mark) * $qty - $charges, 2)];
        if ($reason !== null) { $exitDt = $d; break; }
    }
    $pnl = round(($credit - $exitV) * $qty - $charges, 2);
    $lbl = static fn($L) => "{$L['opt']} " . ss_num($L['stk']);
    $sold = array_values(array_filter($legs, static fn($L) => $L['side'] === 'sell'));
    $bought = array_values(array_filter($legs, static fn($L) => $L['side'] === 'buy'));
    return [
        'expdt' => $e, 'entry_dt' => $d0, 'exit_dt' => $exitDt, 'exit_reason' => $reason,
        'label' => 'S ' . implode(' / ', array_map($lbl, $sold)) . ($bought ? ' · B ' . implode(' / ', array_map($lbl, $bought)) : ''),
        'credit' => round($credit, 2), 'exit_value' => round($exitV, 2), 'pnl' => $pnl,
        'detail' => [
            'atm' => $atm, 'atm_by' => $atmBy, 'spot_open' => $uo, 'spot_prev' => $ps, 'spot' => $spot[$d0] ?? null,
            'dte' => (int)round((strtotime($e) - strtotime($d0)) / 86400), 'lot' => $lot[$d0] ?? null, 'qty' => $qty, 'charges' => $charges,
            'sl_level' => $slLvl === null ? null : round($slLvl, 2), 'pt_level' => $ptLvl === null ? null : round($ptLvl, 2),
            'legs' => array_map(static fn($L) => ['side' => $L['side'], 'opt' => $L['opt'], 'stk' => $L['stk'], 'entry' => $L['entry'], 'exit' => $L['exit']], $legs),
            'path' => $path,
        ],
    ];
}

// ------------------------------------------------------------------ JSON: run + save
if (($_GET['a'] ?? '') === 'run') {
    @set_time_limit(300);
    try {
        $p = ss_params(bt_body());
        [$trades, $skipped] = ss_run($p);
        $sum = bt_summary($trades);
        $sum['skipped'] = count($skipped);
        $desc = ss_describe($p);
        $params = $p + ['desc' => $desc, 'skipped' => array_slice($skipped, 0, 300)];
        unset($params['name']);
        $id = bt_save_run('ss', $p['name'] !== '' ? $p['name'] : 'SS · ' . $desc, $p['sym'], $params, $sum, $trades);
        bt_out(bt_load_run($id));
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
<title>Backtest · Short Straddle</title>
<?= bt_style() ?>
</head>
<body>
<header>
  <h1>Backtest · short straddle / strangle</h1>
  <a href="bt.php">← all backtests &amp; saved runs</a>
  <a href="oc.php" class="small">option chain</a>
</header>
<main>
<?php if ($setupError !== ''): ?><div class="error"><?= h($setupError) ?></div><?php endif; ?>
  <section class="card">
    <div class="card-b">
      <div class="form">
        <div><label for="sym">Symbol</label><input id="sym" list="symList" autocomplete="off" spellcheck="false" style="text-transform:uppercase"><datalist id="symList"></datalist></div>
        <div><label for="sell">Sell strikes from ATM</label><select id="sell"><?php foreach (range(0, 10) as $n): ?><option value="<?= $n ?>"><?= $n ? "ATM ±$n (strangle)" : 'ATM (straddle)' ?></option><?php endforeach; ?></select></div>
        <div><label for="hedge">Hedge strikes beyond</label><select id="hedge"><?php foreach ([0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20] as $n): ?><option value="<?= $n ?>"><?= $n ? "+$n (buy wings)" : 'none' ?></option><?php endforeach; ?></select></div>
        <div><label for="sl">SL % of credit</label><input id="sl" type="number" min="0" step="5" value="50" title="0 = no stop loss"></div>
        <div><label for="pt">PT % of credit</label><input id="pt" type="number" min="0" max="100" step="5" value="0" title="0 = no profit target"></div>
        <div><label for="slcheck">SL checked on</label><select id="slcheck"><option value="hl">High / Low by direction</option><option value="extreme">High / Low extreme (all sold at high)</option><option value="close">Close only</option></select></div>
        <div><label for="hold">Holding</label><select id="hold"><option value="intraday">Intraday (open → close)</option><option value="expiry">Hold to expiry</option></select></div>
        <div><label for="atm">ATM at entry</label><select id="atm"><option value="open">nearest underlying open</option><option value="parity">call ≈ put at the open</option><option value="prev">nearest previous close</option></select></div>
        <div><label for="lots">Lots</label><input id="lots" type="number" min="1" value="1"></div>
        <div><label for="cost">Charges ₹ per leg</label><input id="cost" type="number" min="0" step="5" value="0" title="brokerage + taxes per leg, round trip"></div>
        <div id="mindteBox"><label for="mindte">Skip if days to expiry &lt;</label><input id="mindte" type="number" min="0" value="0" title="intraday only: 1 leaves out expiry days"></div>
        <div style="grid-column: span 2"><label for="name">Run name (optional)</label><input id="name" placeholder="auto: from the settings"></div>
        <div class="run"><button class="primary" id="run">Run &amp; save</button></div>
      </div>

      <div class="exbox">
        <div class="exh"><b>Days</b>
          <span class="seg" id="modeSeg"><button data-m="exp" class="on">Chosen expiries</button><button data-m="week">Current week</button><button data-m="month">Current month</button></span>
          <span class="grow"></span>
          <span id="expTools"><span class="muted small" id="exCount"></span>
            <button class="ghost tiny" data-q="monthly">monthly</button><button class="ghost tiny" data-q="weekly">weekly</button>
            <button class="ghost tiny" data-q="done">all expired</button><button class="ghost tiny" data-q="last3">last 3 monthly</button>
            <button class="ghost tiny" data-q="none">none</button><button class="ghost tiny" id="exFresh" title="read the list again from the database">↻</button></span>
        </div>
        <div id="exList" class="exlist"><span class="muted small">loading…</span></div>
        <div id="monthBox" class="exlist" hidden style="align-items:center">
          <label class="small muted">From expiry <select id="fromExp"></select></label>
          <label class="small muted">To expiry <select id="toExp"></select></label>
          <button class="ghost tiny" data-mr="3">last 3 monthly</button><button class="ghost tiny" data-mr="6">6</button>
          <button class="ghost tiny" data-mr="12">12</button><button class="ghost tiny" data-mr="all">all</button>
          <span class="muted small" id="monthNote"></span>
        </div>
        <div id="rangeBox" class="exlist" hidden style="align-items:center">
          <label class="small muted">From <input id="from" type="date"></label>
          <label class="small muted">To <input id="to" type="date"></label>
          <button class="ghost tiny" data-r="1">last 1 month</button><button class="ghost tiny" data-r="3">3 months</button>
          <button class="ghost tiny" data-r="6">6 months</button><button class="ghost tiny" data-r="12">12 months</button><button class="ghost tiny" data-r="ytd">this year</button>
          <span class="muted small" id="rangeNote"></span>
        </div>
      </div>
      <div class="desc">
        <b>Entry</b> at the open: ATM = the strike nearest the underlying's open (indices from tblyahoo, stocks from tblcm EQ; a day without an open uses call ≈ put at the open), then <b>sell</b> the CE <i>n</i> strikes above and the PE <i>n</i> strikes below it (0 = straddle); with a hedge, <b>buy</b> the CE / PE that many strikes further out.
        Credit = sold − bought premium. <b>SL</b>: exit once the position has lost SL% of the credit. With <i>High / Low by direction</i> it is checked against the worse of two moments - the underlying at its day high (calls at their high, puts at their low)
        and at its day low (the reverse) - and filled at the SL level; <i>extreme</i> puts every sold leg at its high and every bought leg at its low at once (harshest, ignores that CE and PE highs come at different times); a later day that opens beyond it fills at that open (<i>SL-gap</i>). <b>PT</b>: exit at the close once PT% of the credit is captured.
        <b>Intraday</b>: every day, buy back at the close (PT then has no effect, as the exit is the close anyway). <b>Hold to expiry</b>: one trade per expiry from its first day; after SL / PT it waits for the next expiry.
        <b>Chosen expiries</b> run from the day after the previous expiry (the previous monthly for a monthly); <b>current week</b> trades the nearest expiry on every day From–To; <b>current month</b> trades every monthly expiry From expiry–To expiry, each from the day after the previous monthly to its expiry.
        Prices are end-of-day bhavcopy. Every run is saved - see <a href="bt.php">saved runs</a>.
      </div>
    </div>
  </section>

  <div id="msg"></div>
  <div id="result"></div>
</main>
<script src="bt_view.js"></script>
<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const { dmy, esc } = BTV;
const store = { get(k, d) { try { const v = localStorage.getItem("btss." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
                set(k, v) { try { localStorage.setItem("btss." + k, JSON.stringify(v)); } catch { /* private window */ } } };
async function api(a, params) {
  const r = await fetch("oc_api.php?" + new URLSearchParams({ a, ...params }));
  const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
  if (!j.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j.data;
}
const FIELDS = ["sym", "sell", "hedge", "sl", "pt", "slcheck", "hold", "atm", "lots", "cost", "mindte", "from", "to"];
const EX = { list: [], on: new Set(), sym: "" };
let MODE = "exp", LATEST = null;
const iso = d => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);

async function boot() {
  let meta;
  try { meta = await api("meta", {}); } catch (e) { $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; return; }
  LATEST = meta.latest;
  const saved = store.get("form", {});
  if (!store.get("atmOpenV1", false)) { delete saved.atm; store.set("atmOpenV1", true); }   // new default: nearest underlying open
  FIELDS.forEach(k => { if (saved[k] !== undefined && saved[k] !== null && $("#" + k)) $("#" + k).value = saved[k]; });
  if (!$("#sym").value) $("#sym").value = "NIFTY";
  if (!$("#to").value) setRange(3);
  setMode(saved.mode || "exp");
  $("#hold").dispatchEvent(new Event("change"));
  try { $("#symList").innerHTML = (await api("symbols", { dt: meta.latest })).map(s => `<option value="${esc(s)}">`).join(""); } catch { /* optional */ }
  await loadExpiries(store.get("exps." + $("#sym").value, null));
}
function setMode(m) {
  MODE = m;
  $$("#modeSeg button").forEach(b => b.classList.toggle("on", b.dataset.m === m));
  $("#exList").hidden = m !== "exp"; $("#expTools").hidden = m !== "exp"; $("#rangeBox").hidden = m !== "week"; $("#monthBox").hidden = m !== "month";
  $("#rangeNote").textContent = m === "week" ? "each day trades the nearest expiry (the weekly, where the symbol has weeklies)" : "";
}
$$("#modeSeg button").forEach(b => b.onclick = () => setMode(b.dataset.m));
function setRange(r) {
  const to = LATEST || iso(new Date()), d = new Date(to + "T00:00:00");
  if (r === "ytd") d.setMonth(0, 1); else d.setMonth(d.getMonth() - +r);
  $("#from").value = iso(d);
  $("#to").value = to;
}
$$("#rangeBox [data-r]").forEach(b => b.onclick = () => setRange(b.dataset.r));

// current month: From expiry / To expiry, from the symbol's monthly expiries
const monthlies = () => EX.list.filter(e => e.monthly);
function fillMonths(want) {
  const M = monthlies(), opt = e => `<option value="${e.expdt}">${dmy(e.expdt)}${e.live ? " (trading)" : ""}</option>`;
  $("#fromExp").innerHTML = M.map(opt).join(""); $("#toExp").innerHTML = M.map(opt).join("");
  if (!M.length) { $("#monthNote").textContent = `no monthly expiries for ${EX.sym}`; return; }
  const has = v => M.some(e => e.expdt === v), done = M.filter(e => !e.live);
  const dTo = (done.length ? done : M)[(done.length ? done : M).length - 1].expdt;
  const dFrom = (done.length ? done : M)[Math.max(0, (done.length ? done : M).length - 3)].expdt;
  $("#fromExp").value = want && has(want.from) ? want.from : dFrom;
  $("#toExp").value = want && has(want.to) ? want.to : dTo;
  monthNote();
}
function monthNote() {
  const f = $("#fromExp").value, t = $("#toExp").value, n = monthlies().filter(e => e.expdt >= f && e.expdt <= t).length;
  $("#monthNote").textContent = f > t ? "From must be on or before To" : `${n} monthly expir${n === 1 ? "y" : "ies"}, each over its full series`;
}
["#fromExp", "#toExp"].forEach(s => $(s).addEventListener("change", monthNote));
$$("#monthBox [data-mr]").forEach(b => b.onclick = () => {
  const M = monthlies(), done = M.filter(e => !e.live), L = done.length ? done : M;
  if (!L.length) return;
  $("#toExp").value = L[L.length - 1].expdt;
  $("#fromExp").value = b.dataset.mr === "all" ? M[0].expdt : L[Math.max(0, L.length - +b.dataset.mr)].expdt;
  monthNote();
});
$("#hold").addEventListener("change", () => $("#mindteBox").style.opacity = $("#hold").value === "intraday" ? 1 : .4);

async function loadExpiries(want, fresh = false) {
  const sym = $("#sym").value.trim().toUpperCase();
  $("#exList").innerHTML = `<span class="muted small">reading the expiries of ${esc(sym)}… (the first time for a symbol can take a few seconds)</span>`;
  try { EX.list = await api("expiries", fresh ? { sym, fresh: 1 } : { sym }); }
  catch (e) { EX.list = []; $("#exList").innerHTML = `<span class="neg small">${esc(e.message)}</span>`; $("#exCount").textContent = ""; return; }
  EX.sym = sym;
  const have = new Set(EX.list.map(e => e.expdt));
  EX.on = new Set((want || EX.list.filter(e => e.monthly && !e.live).slice(-3).map(e => e.expdt)).filter(e => have.has(e)));
  renderExpiries();
  const sf = store.get("form", {});
  fillMonths(sf.sym === sym ? { from: sf.from_exp, to: sf.to_exp } : null);
}
function renderExpiries() {
  if (!EX.list.length) { $("#exList").innerHTML = `<span class="muted small">no expiries for ${esc(EX.sym)}</span>`; $("#exCount").textContent = ""; return; }
  let yr = "";
  $("#exList").innerHTML = EX.list.map(e => {
    const y = e.expdt.slice(0, 4), head = y !== yr ? `<div class="exyr">${y}</div>` : ""; yr = y;
    return head + `<label class="ex ${EX.on.has(e.expdt) ? "on" : ""} ${e.live ? "live" : ""}" title="${e.days} trading days in the data, ${dmy(e.first)} → ${dmy(e.last)}${e.live ? " - still trading" : ""}">
      <input type="checkbox" value="${e.expdt}" ${EX.on.has(e.expdt) ? "checked" : ""}>${dmy(e.expdt)}${e.monthly ? ` <span class="m">M</span>` : ""} <span class="small">${e.days}d</span></label>`;
  }).join("");
  $("#exCount").textContent = `${EX.on.size} of ${EX.list.length} chosen · M = monthly · dashed = still trading `;
  $$("#exList input").forEach(cb => cb.onchange = () => { cb.checked ? EX.on.add(cb.value) : EX.on.delete(cb.value); renderExpiries(); });
}
$$(".exh [data-q]").forEach(b => b.onclick = () => {
  const q = b.dataset.q, L = EX.list;
  const pick = q === "monthly" ? L.filter(e => e.monthly) : q === "weekly" ? L.filter(e => !e.monthly) : q === "done" ? L.filter(e => !e.live)
    : q === "last3" ? L.filter(e => e.monthly && !e.live).slice(-3) : [];
  EX.on = new Set(pick.map(e => e.expdt)); renderExpiries();
});
$("#exFresh").onclick = () => loadExpiries([...EX.on], true);
$("#sym").addEventListener("change", () => { $("#sym").value = $("#sym").value.trim().toUpperCase(); if ($("#sym").value !== EX.sym) loadExpiries(store.get("exps." + $("#sym").value, null)); });
$("#run").onclick = run;

async function run() {
  $("#sym").value = $("#sym").value.trim().toUpperCase();
  if ($("#sym").value !== EX.sym) await loadExpiries(store.get("exps." + $("#sym").value, null));
  const p = Object.fromEntries(FIELDS.map(k => [k, $("#" + k).value.trim()]));
  p.mode = MODE; p.name = $("#name").value.trim();
  p.from_exp = $("#fromExp").value; p.to_exp = $("#toExp").value;
  if (MODE === "month" && (!p.from_exp || !p.to_exp || p.from_exp > p.to_exp)) { $("#msg").innerHTML = `<div class="error">Choose a From expiry on or before the To expiry.</div>`; return; }
  if (MODE === "exp") {
    if (!EX.on.size) { $("#msg").innerHTML = `<div class="error">Tick at least one expiry.</div>`; return; }
    p.exps = [...EX.on].sort(); store.set("exps." + p.sym, p.exps);
  }
  store.set("form", { ...p, exps: undefined, name: undefined });
  $("#msg").innerHTML = ""; document.body.classList.add("loading"); $("#run").textContent = "Running…";
  try {
    const r = await fetch("bt-ss.php?a=run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p) });
    const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status} - the server did not answer with JSON` }));
    if (!j.ok) throw new Error(j.error);
    $("#msg").innerHTML = `<div class="ok">Saved as run #${j.data.id} · <a href="bt.php?run=${j.data.id}">open in saved runs →</a></div>`;
    BTV.render($("#result"), j.data);
    $("#result").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { $("#msg").innerHTML = `<div class="error">${esc(e.message)}</div>`; }
  finally { document.body.classList.remove("loading"); $("#run").textContent = "Run & save"; }
}
boot();
</script>
</body>
</html>
