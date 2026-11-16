<?php
// Report: distance of the close from its 50 SMA - daily (peaks over 3 months), weekly (6 months), monthly (24 months).
// Distance % = (close - 50 SMA) / 50 SMA x 100. Weekly / monthly "now" use the running week / month as of the date:
// SMA = (49 previous completed closes + the close on the date) / 50. Peaks = highest above and lowest below in the window.
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }

const SD_TF = ['D' => ['Daily', '3 months', 3], 'W' => ['Weekly', '6 months', 6], 'M' => ['Monthly', '24 months', 24]];
const SD_SORTS = ['D' => 'Daily distance', 'W' => 'Weekly distance', 'M' => 'Monthly distance', 'sym' => 'Stock'];

function sd_params(): array
{
    $indices = indices();
    [$u, $sel, $members] = universe_pick($indices, ($_GET['u'] ?? '') !== '' ? $_GET['u'] : 'ALL');
    $o = array_key_exists($_GET['o'] ?? '', SD_SORTS) ? $_GET['o'] : 'D';
    $dir = ($_GET['dir'] ?? '') === 'asc' ? 'asc' : ($o === 'sym' ? 'asc' : 'desc');
    $d = snap_date($_GET['d'] ?? null);
    return compact('indices', 'u', 'sel', 'members', 'o', 'dir', 'd');
}

function sd_url(array $P, array $over = []): string
{
    return 'reports.php' . url(array_merge(['r' => 'sma_dist', 'u' => $P['u'] === 'ALL' ? null : $P['u'],
        'o' => $P['o'] === 'D' ? null : $P['o'], 'dir' => $P['dir'] === ($P['o'] === 'sym' ? 'asc' : 'desc') ? null : $P['dir'],
        'd' => $P['d'] === latest_date() ? null : $P['d']], $over));
}

function sd_dist(float $close, ?float $sma): ?float
{
    return ($sma !== null && $sma > 0) ? ($close / $sma - 1) * 100 : null;
}

/** Keep the highest and lowest distance (with its date) in $acc. */
function sd_peak(array &$acc, ?float $v, string $date): void
{
    if ($v === null) return;
    if (!isset($acc['hi']) || $v > $acc['hi']) { $acc['hi'] = $v; $acc['hi_d'] = $date; }
    if (!isset($acc['lo']) || $v < $acc['lo']) { $acc['lo'] = $v; $acc['lo_d'] = $date; }
}

/** Weekly / monthly: completed bars before the running period + the running value as of the date. */
function sd_period(string $ids, string $d, string $tf, array $closes): array
{
    [$pt, $it, $k] = $tf === 'W' ? ['price_weekly', 'indicator_weekly', 'week_start'] : ['price_monthly', 'indicator_monthly', 'month_start'];
    $start = $tf === 'W' ? date('Y-m-d', strtotime($d . ' -' . (date('N', strtotime($d)) - 1) . ' days')) : date('Y-m-01', strtotime($d));
    $from = date('Y-m-d', strtotime($start . ($tf === 'W' ? ' -60 weeks' : ' -60 months')));
    $win = date('Y-m-d', strtotime(date('Y-m-01', strtotime($d)) . ' -' . SD_TF[$tf][2] . ' months'));
    $bars = [];
    foreach (q("SELECT p.security_id, p.$k AS d, p.close, i.sma50 FROM $pt p LEFT JOIN $it i ON i.security_id = p.security_id AND i.$k = p.$k
                WHERE p.security_id IN ($ids) AND p.$k >= ? AND p.$k < ? ORDER BY p.security_id, p.$k", [$from, $start]) as $b) {
        $bars[(int)$b['security_id']][] = $b;
    }
    $out = [];
    foreach ($closes as $sid => $close) {
        $acc = [];
        $list = $bars[$sid] ?? [];
        foreach ($list as $b) {
            if ($b['d'] >= $win) sd_peak($acc, sd_dist((float)$b['close'], $b['sma50'] === null ? null : (float)$b['sma50']), $b['d']);
        }
        $prev = array_slice(array_map(fn($b) => (float)$b['close'], $list), -49);
        $now = count($prev) === 49 ? sd_dist($close, (array_sum($prev) + $close) / 50) : null;
        sd_peak($acc, $now, $d);
        $acc['now'] = $now;
        $out[$sid] = $acc;
    }
    return $out;
}

function sd_rows(array $P): array
{
    if (!$P['members'] || !$P['d']) return [];
    $ids = implode(',', array_map('intval', array_keys($P['members'])));
    $rows = [];
    foreach (q("SELECT s.security_id, s.symbol, s.exchange, s.name, s.industry, p.close FROM price_daily p
                JOIN security s ON s.security_id = p.security_id AND s.sec_type = 'EQ'
                WHERE p.security_id IN ($ids) AND p.trade_date = ?", [$P['d']]) as $r) {
        $rows[(int)$r['security_id']] = $r;
    }
    if (!$rows) return [];
    $ids = implode(',', array_keys($rows));
    $closes = array_map(fn($r) => (float)$r['close'], $rows);
    $from = date('Y-m-d', strtotime($P['d'] . ' -3 months'));
    $daily = [];
    foreach (q("SELECT p.security_id, p.trade_date, p.close, i.sma50 FROM price_daily p
                JOIN indicator_daily i ON i.security_id = p.security_id AND i.trade_date = p.trade_date
                WHERE p.security_id IN ($ids) AND p.trade_date BETWEEN ? AND ? AND i.sma50 IS NOT NULL", [$from, $P['d']]) as $b) {
        $sid = (int)$b['security_id'];
        $v = sd_dist((float)$b['close'], (float)$b['sma50']);
        $daily[$sid] ??= [];
        sd_peak($daily[$sid], $v, $b['trade_date']);
        if ($b['trade_date'] === $P['d']) $daily[$sid]['now'] = $v;
    }
    $W = sd_period($ids, $P['d'], 'W', $closes);
    $M = sd_period($ids, $P['d'], 'M', $closes);
    foreach ($rows as $sid => &$r) {
        $r['D'] = $daily[$sid] ?? [];
        $r['W'] = $W[$sid] ?? [];
        $r['M'] = $M[$sid] ?? [];
    }
    unset($r);
    $rows = array_values($rows);
    $o = $P['o'];
    $sgn = $P['dir'] === 'asc' ? 1 : -1;
    usort($rows, function ($a, $b) use ($o, $sgn) {
        if ($o === 'sym') return $sgn * -strcmp($b['symbol'], $a['symbol']);
        $x = $a[$o]['now'] ?? null;
        $y = $b[$o]['now'] ?? null;
        if ($x === null || $y === null) return ($x === null) <=> ($y === null);   // missing values last
        return $sgn * ($x <=> $y);
    });
    return $rows;
}

function sd_th(array $P, string $k, string $label): string
{
    $on = $P['o'] === $k;
    $def = $k === 'sym' ? 'asc' : 'desc';
    $dir = $on ? ($P['dir'] === 'asc' ? 'desc' : 'asc') : $def;
    $arrow = $on ? ' <span aria-hidden="true">' . ($P['dir'] === 'asc' ? '↑' : '↓') . '</span>' : '';
    return '<a href="' . h(sd_url($P, ['o' => $k === 'D' ? null : $k, 'dir' => $dir === $def ? null : $dir])) . '">' . $label . $arrow . '</a>';
}

return [
    'csv' => function (): array {
        $P = sd_params();
        $head = ['Symbol', 'Exchange', 'Name', 'Industry', 'Date', 'Close'];
        foreach (SD_TF as $tf => [$name, $win]) {
            array_push($head, "$name distance %", "$name highest above % ($win)", "$name highest date",
                "$name lowest below % ($win)", "$name lowest date");
        }
        $out = [$head];
        $f = fn($v) => $v === null ? '' : round((float)$v, 2);
        foreach (sd_rows($P) as $r) {
            $row = [$r['symbol'], $r['exchange'], $r['name'], $r['industry'], $P['d'], $f($r['close'])];
            foreach (array_keys(SD_TF) as $tf) {
                $a = $r[$tf];
                array_push($row, $f($a['now'] ?? null), $f($a['hi'] ?? null), $a['hi_d'] ?? '', $f($a['lo'] ?? null), $a['lo_d'] ?? '');
            }
            $out[] = $row;
        }
        return $out;
    },

    'render' => function (): string {
        $P = sd_params();
        $rows = sd_rows($P);
        $cell = function (?float $v, ?string $d = null, bool $strong = false): string {
            if ($v === null) return '<td class="n na">–</td>';
            return '<td class="n ' . tone($v) . ($strong ? ' strong' : '') . '">' . pct($v, 1)
                . ($d ? '<span class="sub">' . h(nice_date($d, 'j M y')) . '</span>' : '') . '</td>';
        };
        ob_start(); ?>
<section class="rep-head">
  <div>
    <h1>50 SMA distance</h1>
    <p class="rule">How far the close is from its 50 SMA (distance % = (close − 50 SMA) ÷ 50 SMA), now and at its peaks:
      daily over 3 months, weekly over 6 months, monthly over 24 months. “Highest” = furthest above the 50 SMA,
      “Lowest” = furthest below. Weekly and monthly use the running week / month as of the date.</p>
  </div>
  <form method="get" class="rep-controls">
    <input type="hidden" name="r" value="sma_dist">
    <label>Universe <?= universe_select($P['indices'], $P['u']) ?></label>
    <label>Date <input type="date" name="d" value="<?= h($P['d']) ?>" onchange="this.form.submit()"></label>
    <?php if ($P['o'] !== 'D'): ?><input type="hidden" name="o" value="<?= h($P['o']) ?>"><?php endif; ?>
    <?php if ($P['dir'] === 'asc' && $P['o'] !== 'sym'): ?><input type="hidden" name="dir" value="asc"><?php endif; ?>
    <noscript><button>Show</button></noscript>
    <a class="btn" href="<?= h(sd_url($P, ['csv' => 1])) ?>">Download CSV</a>
  </form>
</section>
<p class="rep-scope"><?= count($rows) ?> stocks in <?= h($P['sel']['name'] ?? '') ?> on <?= h(nice_date($P['d'], 'j M Y')) ?>.
  Sorted by <?= h(SD_SORTS[$P['o']]) ?>, <?= $P['dir'] === 'asc' ? ($P['o'] === 'sym' ? 'A to Z' : 'lowest first') : 'highest first' ?>;
  click a heading to sort, click again to reverse.</p>
<?php if (!$rows): ?>
  <p class="empty">No prices on this day.</p>
<?php else: ?>
<div class="scroll">
<table class="sd">
  <thead>
    <tr><th scope="col" rowspan="2" class="stk"><?= sd_th($P, 'sym', 'Stock') ?></th><th scope="col" rowspan="2" class="n">Close</th>
      <?php foreach (SD_TF as $tf => [$name, $win]): ?><th scope="colgroup" colspan="3" class="grp"><?= $name ?> <span class="sub">peaks over <?= $win ?></span></th><?php endforeach; ?></tr>
    <tr><?php foreach (array_keys(SD_TF) as $tf): ?><th scope="col" class="n first"><?= sd_th($P, $tf, 'Now') ?></th><th scope="col" class="n">Highest</th><th scope="col" class="n">Lowest</th><?php endforeach; ?></tr>
  </thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <th scope="row" class="stk"><a href="<?= h(stock_url($r['symbol'], $r['exchange'])) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], $P['d'], $r['name'], true, $r['exchange']) ?>
        <span class="ind"><?= h($r['industry'] ?: $r['name']) ?></span></th>
      <td class="n"><?= num($r['close']) ?></td>
      <?php foreach (array_keys(SD_TF) as $tf): $a = $r[$tf]; ?>
        <?= str_replace('<td class="n', '<td class="n first', $cell($a['now'] ?? null, null, true)) ?>
        <?= $cell($a['hi'] ?? null, $a['hi_d'] ?? null) ?>
        <?= $cell($a['lo'] ?? null, $a['lo_d'] ?? null) ?>
      <?php endforeach; ?>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
</div>
<?php endif; ?>
<p class="foot-note">Distances use closing prices (split and bonus adjusted). Peaks include the current value. “–” = not enough history
  for a 50 SMA (50 sessions, 50 weeks or 50 months). Weekly / monthly peaks use completed weeks / months plus the running one.</p>
<?php
        return ob_get_clean();
    },
];
