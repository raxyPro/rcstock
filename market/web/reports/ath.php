<?php
// Report: ATH candidates - stocks whose close is within N% of their all-time high (highest high stored up to the date),
// with the last 5 monthly % gains.
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }

const ATH_WITHIN = [5, 10, 15, 20];
const ATH_SORTS = ['dist' => 'Distance from ATH', 'g5' => '5-month gain', 'sym' => 'Stock'];

function ath_params(): array
{
    $indices = indices();
    [$u, $sel, $members] = universe_pick($indices, ($_GET['u'] ?? '') !== '' ? $_GET['u'] : 'ALL');
    $w = (int)($_GET['w'] ?? 10);
    $w = in_array($w, ATH_WITHIN, true) ? $w : 10;
    $o = array_key_exists($_GET['o'] ?? '', ATH_SORTS) ? $_GET['o'] : 'dist';
    $d = snap_date($_GET['d'] ?? null);
    return compact('indices', 'u', 'sel', 'members', 'w', 'o', 'd');
}

function ath_url(array $P, array $over = []): string
{
    return 'reports.php' . url(array_merge(['r' => 'ath', 'u' => $P['u'] === 'ALL' ? null : $P['u'], 'w' => $P['w'] === 10 ? null : $P['w'],
        'o' => $P['o'] === 'dist' ? null : $P['o'], 'd' => $P['d'] === latest_date() ? null : $P['d']], $over));
}

/** Last 5 calendar months up to the date (the last one may still be running). */
function ath_months(string $d): array
{
    $first = date('Y-m-01', strtotime($d));
    $out = [];
    for ($k = 4; $k >= 0; $k--) $out[] = date('Y-m-01', strtotime("$first -$k month"));
    return $out;
}

function ath_rows(array $P): array
{
    if (!$P['members'] || !$P['d']) return [];
    $ids = implode(',', array_map('intval', array_keys($P['members'])));
    $rows = q("SELECT s.security_id, s.symbol, s.exchange, s.name, s.industry, c.close, a.ath,
                      (SELECT MAX(p2.trade_date) FROM price_daily p2 WHERE p2.security_id = a.security_id
                         AND p2.trade_date <= ? AND p2.high = a.ath) AS ath_date
               FROM (SELECT security_id, MAX(high) AS ath FROM price_daily
                     WHERE security_id IN ($ids) AND trade_date <= ? GROUP BY security_id) a
               JOIN price_daily c ON c.security_id = a.security_id AND c.trade_date = ?
               JOIN security s ON s.security_id = a.security_id AND s.sec_type = 'EQ'
               WHERE c.close >= a.ath * (1 - ? / 100)", [$P['d'], $P['d'], $P['d'], $P['w']]);
    if (!$rows) return [];
    $months = ath_months($P['d']);
    $prev = date('Y-m-01', strtotime($months[0] . ' -1 month'));
    $cand = implode(',', array_map(fn($r) => (int)$r['security_id'], $rows));
    $mc = [];
    foreach (q("SELECT security_id, month_start, close FROM price_monthly
                WHERE security_id IN ($cand) AND month_start BETWEEN ? AND ?", [$prev, $months[4]]) as $b) {
        $mc[(int)$b['security_id']][$b['month_start']] = (float)$b['close'];
    }
    foreach ($rows as &$r) {
        $c = $mc[(int)$r['security_id']] ?? [];
        $close = (float)$r['close'];
        $r['dist'] = ($close / (float)$r['ath'] - 1) * 100;
        $r['m'] = [];
        $before = $c[$prev] ?? null;
        foreach ($months as $k => $m) {
            $p = $k === 0 ? $before : ($c[$months[$k - 1]] ?? null);
            $now = $k === 4 ? $close : ($c[$m] ?? null);          // running month: up to the report date
            $r['m'][$m] = ($p && $now !== null) ? ($now / $p - 1) * 100 : null;
        }
        $r['g5'] = $before ? ($close / $before - 1) * 100 : null;
    }
    unset($r);
    usort($rows, match ($P['o']) {
        'g5' => fn($a, $b) => [(float)($b['g5'] ?? -1e9)] <=> [(float)($a['g5'] ?? -1e9)],
        'sym' => fn($a, $b) => $a['symbol'] <=> $b['symbol'],
        default => fn($a, $b) => $b['dist'] <=> $a['dist'],              // closest to the high first
    });
    return $rows;
}

return [
    'csv' => function (): array {
        $P = ath_params();
        $months = ath_months($P['d']);
        $out = [array_merge(['Symbol', 'Exchange', 'Name', 'Date', 'Close'],
            array_map(fn($m) => date('M Y', strtotime($m)) . ' %', $months), ['5-month gain %', 'ATH', 'ATH date', 'Distance from ATH %'])];
        foreach (ath_rows($P) as $r) {
            $f = fn($v) => $v === null ? '' : round((float)$v, 2);
            $out[] = array_merge([$r['symbol'], $r['exchange'], $r['name'], $P['d'], $f($r['close'])],
                array_map($f, array_values($r['m'])), [$f($r['g5']), $f($r['ath']), $r['ath_date'], $f($r['dist'])]);
        }
        return $out;
    },

    'render' => function (): string {
        $P = ath_params();
        $rows = ath_rows($P);
        $months = ath_months($P['d']);
        $running = $P['d'] < date('Y-m-t', strtotime($P['d'])) && $P['d'] === latest_date();
        ob_start(); ?>
<section class="rep-head">
  <div>
    <h1>ATH candidates</h1>
    <p class="rule">Stocks whose close is within <?= $P['w'] ?>% of their all-time high (the highest high stored up to the date),
      with each of the last 5 months' % gain. Closest to the high first.</p>
  </div>
  <form method="get" class="rep-controls">
    <input type="hidden" name="r" value="ath">
    <label>Universe <?= universe_select($P['indices'], $P['u']) ?></label>
    <label>Within <select name="w" onchange="this.form.submit()"><?php foreach (ATH_WITHIN as $k): ?><option value="<?= $k ?>"<?= $k === $P['w'] ? ' selected' : '' ?>><?= $k ?>%</option><?php endforeach; ?></select> of ATH</label>
    <label>Date <input type="date" name="d" value="<?= h($P['d']) ?>" onchange="this.form.submit()"></label>
    <?php if ($P['o'] !== 'dist'): ?><input type="hidden" name="o" value="<?= h($P['o']) ?>"><?php endif; ?>
    <noscript><button>Show</button></noscript>
    <a class="btn" href="<?= h(ath_url($P, ['csv' => 1])) ?>">Download CSV</a>
  </form>
</section>
<p class="rep-scope"><?= count($rows) ?> stocks in <?= h($P['sel']['name'] ?? '') ?> on <?= h(nice_date($P['d'], 'j M Y')) ?>.
  Sorted by <?= h(ATH_SORTS[$P['o']]) ?>; click a column heading to sort.</p>
<?php if (!$rows): ?>
  <p class="empty">No stock within <?= $P['w'] ?>% of its all-time high on this day.</p>
<?php else: ?>
<div class="scroll heat-wrap">
<table class="heat">
  <thead><tr>
    <?php $th = function (string $k, string $label, string $cls = '') use ($P) {
        $on = $P['o'] === $k;
        return '<th scope="col" class="' . $cls . '"' . ($on ? ' aria-sort="' . ($k === 'g5' ? 'descending' : 'ascending') . '"' : '') . '>'
            . '<a href="' . h(ath_url($P, ['o' => $k === 'dist' ? null : $k])) . '">' . $label . ($on ? ' <span aria-hidden="true">' . ($k === 'g5' ? '↓' : '↑') . '</span>' : '') . '</a></th>';
    }; ?>
    <?= $th('sym', 'Stock', 'stk') ?>
    <th scope="col" class="n">Close</th>
    <?php foreach ($months as $k => $m): ?><th scope="col" class="n mo"><?= h(date('M', strtotime($m))) ?><span class="yr"><?= h(date('y', strtotime($m))) ?><?= $k === 4 && $running ? ' so far' : '' ?></span></th><?php endforeach; ?>
    <?= $th('g5', '5 months', 'n sum') ?>
    <th scope="col" class="n sum">ATH</th>
    <?= $th('dist', 'From ATH', 'n sum last') ?>
  </tr></thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <th scope="row" class="stk"><a href="<?= h(stock_url($r['symbol'], $r['exchange'])) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], $P['d'], $r['name'], true, $r['exchange']) ?>
        <span class="ind"><?= h($r['industry'] ?: $r['name']) ?></span></th>
      <td class="n strong"><?= num($r['close']) ?></td>
      <?php foreach ($r['m'] as $m => $v):
          if ($v === null): ?><td class="n hm na">–</td><?php continue; endif;
          $part = $m === $months[4] && $running; ?>
        <td class="n hm <?= $v >= 0 ? 'up' : 'down' ?><?= abs($v) >= 10 ? ' big' : '' ?><?= $part ? ' part' : '' ?>" style="--t: <?= (int)round(min(abs($v) / 25, 1) * 100) ?>%"><?= pct($v, 1) ?></td>
      <?php endforeach; ?>
      <td class="n sum strong <?= tone($r['g5']) ?>"><?= pct($r['g5'], 1) ?></td>
      <td class="n sum"><?= num($r['ath']) ?><span class="sub"><?= h(nice_date($r['ath_date'], 'j M y')) ?></span></td>
      <td class="n sum last strong <?= tone($r['dist']) ?>"><?= pct($r['dist'], 1) ?></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
</div>
<?php endif; ?>
<p class="foot-note">Monthly gain = month close vs the previous month's close<?= $running ? '; the current month (dashed) is up to ' . h(nice_date($P['d'], 'j M')) : '' ?>.
  5 months = close on the date vs the close of the month before the first column. Prices are split and bonus adjusted.
  “From ATH” = close vs the all-time high (0% = closed at the high).</p>
<?php
        return ob_get_clean();
    },
];
