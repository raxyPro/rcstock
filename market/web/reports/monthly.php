<?php
// Report: monthly performance heatmap - for spotting stocks that make big monthly moves (long-straddle candidates).
//
// Each cell = one calendar month's move, from the previous month's close:
//   close  : month close vs previous month close
//   swing  : the bigger of (month high, month low) vs previous month close - the largest move a position held
//            through the month could have caught
// Summary columns use completed months only; the running month is shown but marked "so far".
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }

const MP_MONTHS = [6, 12, 24, 36];
const MP_THRESH = [5, 8, 10, 15, 20];
const MP_SORTS = ['big' => 'Big-move months', 'avg' => 'Average move', 'last' => 'Last month', 'next' => 'Next month (history)',
                  'maxup' => 'Biggest up', 'maxdn' => 'Biggest down', 'sym' => 'Stock'];

function mp_params(): array
{
    $indices = indices();
    $defU = count(fno_members()) ? 'FNO' : 'NIFTY500';
    [$u, $sel, $members] = universe_pick($indices, ($_GET['u'] ?? '') !== '' ? $_GET['u'] : $defU);
    $fo = !empty($_GET['fo']) && $u !== 'FNO';
    if ($fo) $members = array_intersect_key($members, fno_members());
    $n = (int)($_GET['n'] ?? 12);
    $n = in_array($n, MP_MONTHS, true) ? $n : 12;
    $t = (int)($_GET['t'] ?? 10);
    $t = in_array($t, MP_THRESH, true) ? $t : 10;
    $mode = ($_GET['m'] ?? '') === 'swing' ? 'swing' : 'close';
    $o = array_key_exists($_GET['o'] ?? '', MP_SORTS) ? $_GET['o'] : 'big';
    $allMonths = array_column(q('SELECT DISTINCT month_start FROM price_monthly ORDER BY month_start'), 'month_start');
    $to = (string)($_GET['to'] ?? '');
    $to = preg_match('/^\d{4}-\d{2}$/', $to) ? $to . '-01' : (end($allMonths) ?: date('Y-m-01'));
    $win = array_values(array_filter($allMonths, fn($m) => $m <= $to));
    $win = array_slice($win, -$n);
    return compact('indices', 'u', 'sel', 'members', 'fo', 'n', 't', 'mode', 'o', 'allMonths', 'to', 'win');
}

/** One row per stock with the month cells and summary numbers. */
function mp_rows(array $P): array
{
    if (!$P['members'] || !$P['win']) return [];
    $ids = implode(',', array_map('intval', array_keys($P['members'])));
    $secs = [];
    foreach (q("SELECT security_id, exchange, symbol, name, industry FROM security WHERE security_id IN ($ids) AND sec_type = 'EQ'") as $s) {
        $secs[(int)$s['security_id']] = $s;
    }
    $bars = [];
    foreach (q("SELECT security_id, month_start, high, low, close, is_partial FROM price_monthly
                WHERE security_id IN ($ids) AND month_start <= ? ORDER BY security_id, month_start", [$P['to']]) as $b) {
        $bars[(int)$b['security_id']][$b['month_start']] = $b;
    }
    $lots = fno_members();
    $next = date('Y-m-01', strtotime($P['to'] . ' +1 month'));
    $nextM = (int)date('n', strtotime($next));
    $T = $P['t'];
    $rows = [];
    foreach ($secs as $sid => $s) {
        $b = $bars[$sid] ?? [];
        if (!$b) continue;
        $moves = [];                                   // month_start => [value, partial]
        $prevClose = null; $prevKey = null;
        foreach ($b as $m => $bar) {
            if ($prevClose !== null && $prevKey === date('Y-m-01', strtotime($m . ' -1 month'))) {
                $c = (float)$bar['close'] / $prevClose - 1;
                if ($P['mode'] === 'swing') {
                    $up = (float)$bar['high'] / $prevClose - 1;
                    $dn = (float)$bar['low'] / $prevClose - 1;
                    $c = abs($up) >= abs($dn) ? $up : $dn;
                }
                $moves[$m] = [$c * 100, (bool)$bar['is_partial']];
            }
            $prevClose = (float)$bar['close'];
            $prevKey = $m;
        }
        $cells = [];
        foreach ($P['win'] as $m) $cells[$m] = $moves[$m] ?? null;
        $done = array_values(array_filter($cells, fn($c) => $c !== null && !$c[1]));
        $vals = array_map(fn($c) => $c[0], $done);
        $abs = array_map('abs', $vals);
        $season = [];
        foreach ($moves as $m => [$v, $partial]) {
            if (!$partial && (int)date('n', strtotime($m)) === $nextM) $season[] = abs($v);
        }
        $lastDone = $done ? end($done)[0] : null;
        $rows[] = $s + [
            'lot' => $lots[$sid] ?? null,
            'cells' => $cells,
            'months' => count($vals),
            'avg' => $abs ? array_sum($abs) / count($abs) : null,
            'big' => count(array_filter($abs, fn($x) => $x >= $T)),
            'big_up' => count(array_filter($vals, fn($x) => $x >= $T)),
            'big_dn' => count(array_filter($vals, fn($x) => $x <= -$T)),
            'maxup' => $vals ? max($vals) : null,
            'maxdn' => $vals ? min($vals) : null,
            'last' => $lastDone,
            'next_avg' => $season ? array_sum($season) / count($season) : null,
            'next_n' => count($season),
            'next_big' => count(array_filter($season, fn($x) => $x >= $T)),
        ];
    }
    foreach ($rows as &$r) $r['big_rate'] = $r['months'] ? $r['big'] / $r['months'] : null;
    unset($r);
    $key = match ($P['o']) {
        'big' => fn($r) => [$r['big_rate'] ?? -1, $r['avg'] ?? -1],
        'avg' => fn($r) => [$r['avg'] ?? -1],
        'last' => fn($r) => [$r['last'] === null ? -1 : abs($r['last'])],
        'next' => fn($r) => [$r['next_avg'] ?? -1, $r['next_n']],
        'maxup' => fn($r) => [$r['maxup'] ?? -999],
        'maxdn' => fn($r) => [-($r['maxdn'] ?? 999)],
        default => fn($r) => [$r['symbol']],
    };
    usort($rows, $P['o'] === 'sym' ? fn($a, $b) => strcmp($a['symbol'], $b['symbol']) : fn($a, $b) => $key($b) <=> $key($a));
    return $rows;
}

function mp_url(array $P, array $over = []): string
{
    return 'reports.php' . url(array_merge(['r' => 'monthly', 'u' => $P['u'], 'fo' => $P['fo'] ? 1 : null, 'n' => $P['n'],
        't' => $P['t'], 'm' => $P['mode'] === 'swing' ? 'swing' : null, 'o' => $P['o'] === 'big' ? null : $P['o'],
        'to' => substr($P['to'], 0, 7) === substr((string)end($P['allMonths']), 0, 7) ? null : substr($P['to'], 0, 7)], $over));
}

return [
    'csv' => function (): array {
        $P = mp_params();
        $rows = mp_rows($P);
        $head = ['Symbol', 'Exchange', 'Name', 'Industry', 'Lot'];
        foreach ($P['win'] as $m) $head[] = date('M Y', strtotime($m));
        $head = array_merge($head, ['Months', 'Avg move %', "Months >= {$P['t']}%", "Up >= {$P['t']}%", "Down >= {$P['t']}%",
            'Biggest up %', 'Biggest down %', 'Next month avg move %', 'Next month years']);
        $out = [$head];
        foreach ($rows as $r) {
            $line = [$r['symbol'], $r['exchange'], $r['name'], $r['industry'], $r['lot']];
            foreach ($r['cells'] as $c) $line[] = $c === null ? '' : round($c[0], 2);
            $f = fn($v) => $v === null ? '' : round($v, 2);
            $out[] = array_merge($line, [$r['months'], $f($r['avg']), $r['big'], $r['big_up'], $r['big_dn'], $f($r['maxup']),
                $f($r['maxdn']), $f($r['next_avg']), $r['next_n']]);
        }
        return $out;
    },

    'render' => function (): string {
        $P = mp_params();
        if (!$P['allMonths']) return '<p class="empty">No monthly bars yet. Run <code>market bars</code>.</p>';
        $rows = mp_rows($P);
        $T = $P['t'];
        $nextLabel = date('M', strtotime($P['to'] . ' +1 month'));
        $partial = false;
        foreach ($rows as $r) foreach ($r['cells'] as $c) if ($c && $c[1]) { $partial = true; break 2; }
        $hasFno = count(fno_members()) > 0;
        ob_start(); ?>
<section class="rep-head">
  <div>
    <h1>Monthly performance</h1>
    <p class="rule">Each cell is the stock's move in that calendar month, from the previous month's close
      (<?= $P['mode'] === 'swing' ? '<b>biggest swing</b>: the month\'s high or low, whichever is further away' : '<b>close to close</b>' ?>).
      For long straddles look for stocks that often move <?= $T ?>% or more in a month, either way, and for months that
      historically move a lot. The premium isn't in this data: a straddle pays off only if the move beats it.</p>
  </div>
  <form method="get" class="rep-controls">
    <input type="hidden" name="r" value="monthly">
    <label>Universe <?= universe_select($P['indices'], $P['u']) ?></label>
    <?php if ($hasFno && $P['u'] !== 'FNO'): ?>
      <label class="chk"><input type="checkbox" name="fo" value="1"<?= $P['fo'] ? ' checked' : '' ?> onchange="this.form.submit()"> F&amp;O stocks only</label>
    <?php endif; ?>
    <label>Months <select name="n" onchange="this.form.submit()"><?php foreach (MP_MONTHS as $k): ?><option<?= $k === $P['n'] ? ' selected' : '' ?>><?= $k ?></option><?php endforeach; ?></select></label>
    <label>Up to <select name="to" onchange="this.form.submit()"><?php foreach (array_reverse(array_slice($P['allMonths'], -60)) as $m): ?><option value="<?= h(substr($m, 0, 7)) ?>"<?= $m === $P['to'] ? ' selected' : '' ?>><?= h(date('M Y', strtotime($m))) ?></option><?php endforeach; ?></select></label>
    <label>Measure <select name="m" onchange="this.form.submit()"><option value="close">Close to close</option><option value="swing"<?= $P['mode'] === 'swing' ? ' selected' : '' ?>>Biggest swing</option></select></label>
    <label>Big move <select name="t" onchange="this.form.submit()"><?php foreach (MP_THRESH as $k): ?><option value="<?= $k ?>"<?= $k === $T ? ' selected' : '' ?>><?= $k ?>%</option><?php endforeach; ?></select></label>
    <?php if ($P['o'] !== 'big'): ?><input type="hidden" name="o" value="<?= h($P['o']) ?>"><?php endif; ?>
    <noscript><button>Show</button></noscript>
    <a class="btn" href="<?= h(mp_url($P, ['csv' => 1])) ?>">Download CSV</a>
  </form>
  <?php if (!$hasFno): ?><p class="note">No F&amp;O list yet: run <code>market master</code> (after the Zerodha login: <code>libs\login.bat zerodha-rax</code>) to load NSE's F&amp;O stocks.</p><?php endif; ?>
</section>
<p class="rep-scope"><?= count($rows) ?> stocks in <?= h($P['sel']['name'] ?? '') ?><?= $P['fo'] ? ', F&amp;O only' : '' ?>,
  <?= h(date('M Y', strtotime($P['win'][0]))) ?> to <?= h(date('M Y', strtotime(end($P['win'])))) ?>.
  Sorted by <?= h(strtolower(MP_SORTS[$P['o']])) ?>; click a column heading to sort.</p>
<?php if (!$rows): ?>
  <p class="empty">No stocks with monthly bars in this selection.</p>
<?php else: ?>
<div class="scroll heat-wrap">
<table class="heat">
  <thead><tr>
    <?php $th = function (string $k, string $label, string $cls = '', string $title = '') use ($P) {
        $on = $P['o'] === $k;
        return '<th scope="col" class="' . $cls . '"' . ($title ? ' title="' . h($title) . '"' : '') . ($on ? ' aria-sort="' . ($k === 'sym' ? 'ascending' : 'descending') . '"' : '') . '>'
            . '<a href="' . h(mp_url($P, ['o' => $k === 'big' ? null : $k])) . '">' . $label . ($on ? ' <span aria-hidden="true">' . ($k === 'sym' ? '↑' : '↓') . '</span>' : '') . '</a></th>';
    }; ?>
    <?= $th('sym', 'Stock', 'stk') ?>
    <th scope="col" class="n" title="F&amp;O lot size">Lot</th>
    <?= $th('big', 'Months ≥' . $T . '%', 'n sum', "Completed months that moved $T% or more either way (up / down)") ?>
    <?= $th('avg', 'Avg move', 'n sum', 'Average size of the monthly move, up or down') ?>
    <?= $th('maxup', 'Biggest up', 'n sum') ?>
    <?= $th('maxdn', 'Biggest down', 'n sum') ?>
    <?= $th('next', $nextLabel . ' history', 'n sum last', "Average size of the move in $nextLabel over all stored years (up to 8): the month ahead") ?>
    <?php foreach ($P['win'] as $m): ?><th scope="col" class="n mo"><?= h(date('M', strtotime($m))) ?><span class="yr"><?= h(date('y', strtotime($m))) ?></span></th><?php endforeach; ?>
  </tr></thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <th scope="row" class="stk"><a href="<?= h(stock_url($r['symbol'], $r['exchange'])) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], null, $r['name'], true, $r['exchange']) ?>
        <span class="ind"><?= h($r['industry'] ?: $r['name']) ?></span></th>
      <td class="n lot"><?= $r['lot'] ? number_format($r['lot']) : '' ?></td>
      <td class="n sum strong"><?= $r['months'] ? $r['big'] . '/' . $r['months'] : '–' ?><span class="sub"><span class="up"><?= $r['big_up'] ?>↑</span> <span class="down"><?= $r['big_dn'] ?>↓</span></span></td>
      <td class="n sum"><?= $r['avg'] === null ? '–' : number_format($r['avg'], 1) . '%' ?></td>
      <td class="n sum up"><?= pct($r['maxup'], 1) ?></td>
      <td class="n sum down"><?= pct($r['maxdn'], 1) ?></td>
      <td class="n sum last"><?= $r['next_avg'] === null ? '–' : number_format($r['next_avg'], 1) . '%' ?><span class="sub"><?= $r['next_n'] ? $r['next_big'] . ' of ' . $r['next_n'] . ' yrs ≥' . $T . '%' : '' ?></span></td>
      <?php foreach ($r['cells'] as $m => $c):
          if ($c === null): ?><td class="n hm na">–</td><?php continue; endif;
          [$v, $part] = $c; $big = abs($v) >= $T; ?>
        <td class="n hm <?= $v >= 0 ? 'up' : 'down' ?><?= $big ? ' big' : '' ?><?= $part ? ' part' : '' ?>" style="--t: <?= (int)round(min(abs($v) / 25, 1) * 100) ?>%"
            title="<?= h($r['symbol'] . ' ' . date('M Y', strtotime($m)) . ': ' . pct($v, 1) . ($part ? ' so far' : '')) ?>"><?= pct($v, 1) ?></td>
      <?php endforeach; ?>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
</div>
<?php endif; ?>
<p class="foot-note">
  Moves are split and bonus adjusted. Summary columns count completed months only<?= $partial ? '; the running month (dashed) is the move so far' : '' ?>.
  Cells with a strong border moved <?= $T ?>% or more. Calendar months, not F&amp;O expiry cycles (monthly contracts expire on the last Tuesday).
  “<?= h($nextLabel) ?> history” looks at the same calendar month in every stored year.
</p>
<?php
        return ob_get_clean();
    },
];
