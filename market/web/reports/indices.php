<?php
// Report: every tracked index (indices.csv ones with member lists + price-only ones from the Kite index list):
// close, returns over 1D / 1W / 1M / 3M / 1Y, distance from the 50 and 200 SMA, RSI 14, distance from the 52-week high / low.
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }

const IX_GROUPS = ['' => 'All indices', 'NSE' => 'NSE', 'BSE' => 'BSE', 'members' => 'With member lists', 'price' => 'Price only'];
const IX_COLS = ['sym' => 'Index', 'r1d' => '1D', 'r1w' => '1W', 'r1m' => '1M', 'r3m' => '3M', 'r1y' => '1Y',
                 'd50' => 'vs 50 SMA', 'd200' => 'vs 200 SMA', 'rsi' => 'RSI', 'fh' => 'From 52W high', 'fl' => 'From 52W low'];
const IX_BACK = ['r1w' => '-7 days', 'r1m' => '-1 month', 'r3m' => '-3 months', 'r1y' => '-1 year'];

function ix_params(): array
{
    $g = array_key_exists($_GET['g'] ?? '', IX_GROUPS) ? (string)($_GET['g'] ?? '') : '';
    $o = array_key_exists($_GET['o'] ?? '', IX_COLS) ? $_GET['o'] : 'r1d';
    $dir = ($_GET['dir'] ?? '') === 'asc' ? 'asc' : (($_GET['dir'] ?? '') === 'desc' ? 'desc' : ($o === 'sym' ? 'asc' : 'desc'));
    $d = snap_date($_GET['d'] ?? null);
    return compact('g', 'o', 'dir', 'd');
}

function ix_url(array $P, array $over = []): string
{
    $def = $P['o'] === 'sym' ? 'asc' : 'desc';
    return 'reports.php' . url(array_merge(['r' => 'indices', 'g' => $P['g'] ?: null, 'o' => $P['o'] === 'r1d' ? null : $P['o'],
        'dir' => $P['dir'] === $def ? null : $P['dir'], 'd' => $P['d'] === latest_date() ? null : $P['d']], $over));
}

function ix_rows(array $P): array
{
    if (!$P['d']) return [];
    $has_ip = has_table('index_price');
    $list = q("SELECT s.security_id, s.symbol, s.exchange, s.name, m.code AS ix_code, m.members_count
               FROM v_universe u JOIN security s ON s.security_id = u.security_id AND s.sec_type = 'INDEX'
               LEFT JOIN index_master m ON m.security_id = s.security_id AND m.active = 1");
    $rows = [];
    foreach ($list as $r) {
        $members = $r['ix_code'] !== null;
        if ($P['g'] === 'NSE' && $r['exchange'] !== 'NSE') continue;
        if ($P['g'] === 'BSE' && $r['exchange'] !== 'BSE') continue;
        if ($P['g'] === 'members' && !$members) continue;
        if ($P['g'] === 'price' && $members) continue;
        $rows[(int)$r['security_id']] = $r + ['members' => $members];
    }
    if (!$rows) return [];
    $ids = implode(',', array_keys($rows));
    $from = date('Y-m-d', strtotime($P['d'] . ' -1 year -10 days'));
    $px = [];
    foreach (q("SELECT security_id, trade_date, high, low, close FROM price_daily
                WHERE security_id IN ($ids) AND trade_date BETWEEN ? AND ? ORDER BY security_id, trade_date", [$from, $P['d']]) as $b) {
        $px[(int)$b['security_id']][] = $b;
    }
    $ind = [];
    foreach (q("SELECT security_id, sma50, sma200, rsi14 FROM indicator_daily WHERE security_id IN ($ids) AND trade_date = ?", [$P['d']]) as $i) {
        $ind[(int)$i['security_id']] = $i;
    }
    $out = [];
    $y1 = date('Y-m-d', strtotime($P['d'] . ' -1 year'));
    foreach ($rows as $sid => $r) {
        $bars = $px[$sid] ?? [];
        $last = end($bars);
        if (!$last || $last['trade_date'] !== $P['d']) continue;              // no price on this day
        $c = (float)$last['close'];
        $ret = fn(?array $b) => $b ? ($c / (float)$b['close'] - 1) * 100 : null;
        $r['close'] = $c;
        $r['r1d'] = $ret($bars[count($bars) - 2] ?? null);
        foreach (IX_BACK as $k => $back) {                                   // last close on or before that day
            $t = date('Y-m-d', strtotime($P['d'] . ' ' . $back));
            $hit = null;
            foreach ($bars as $b) { if ($b['trade_date'] > $t) break; $hit = $b; }
            $r[$k] = ($hit && $hit['trade_date'] >= date('Y-m-d', strtotime($t . ' -10 days'))) ? $ret($hit) : null;
        }
        $yr = array_filter($bars, fn($b) => $b['trade_date'] > $y1);
        $hi = $yr ? max(array_map(fn($b) => (float)$b['high'], $yr)) : null;
        $lo = $yr ? min(array_map(fn($b) => (float)$b['low'], $yr)) : null;
        $r['fh'] = $hi ? ($c / $hi - 1) * 100 : null;
        $r['fl'] = $lo ? ($c / $lo - 1) * 100 : null;
        $i = $ind[$sid] ?? [];
        $r['d50'] = !empty($i['sma50']) ? ($c / (float)$i['sma50'] - 1) * 100 : null;
        $r['d200'] = !empty($i['sma200']) ? ($c / (float)$i['sma200'] - 1) * 100 : null;
        $r['rsi'] = isset($i['rsi14']) ? (float)$i['rsi14'] : null;
        $out[] = $r;
    }
    $o = $P['o'];
    $sgn = $P['dir'] === 'asc' ? 1 : -1;
    usort($out, function ($a, $b) use ($o, $sgn) {
        if ($o === 'sym') return $sgn * strcmp($a['symbol'], $b['symbol']);
        if ($a[$o] === null || $b[$o] === null) return ($a[$o] === null) <=> ($b[$o] === null);   // missing last
        return $sgn * ($a[$o] <=> $b[$o]);
    });
    return $out;
}

function ix_th(array $P, string $k, string $label, string $cls = 'n'): string
{
    $on = $P['o'] === $k;
    $def = $k === 'sym' ? 'asc' : 'desc';
    $dir = $on ? ($P['dir'] === 'asc' ? 'desc' : 'asc') : $def;
    $arrow = $on ? ' <span aria-hidden="true">' . ($P['dir'] === 'asc' ? '↑' : '↓') . '</span>' : '';
    return '<th scope="col" class="' . $cls . '"' . ($on ? ' aria-sort="' . ($P['dir'] === 'asc' ? 'ascending' : 'descending') . '"' : '') . '>'
        . '<a href="' . h(ix_url($P, ['o' => $k === 'r1d' ? null : $k, 'dir' => $dir === $def ? null : $dir])) . '">' . $label . $arrow . '</a></th>';
}

return [
    'csv' => function (): array {
        $P = ix_params();
        $out = [['Index', 'Exchange', 'Type', 'Date', 'Close', '1D %', '1W %', '1M %', '3M %', '1Y %', 'vs 50 SMA %', 'vs 200 SMA %', 'RSI 14',
                 'From 52W high %', 'From 52W low %']];
        $f = fn($v) => $v === null ? '' : round((float)$v, 2);
        foreach (ix_rows($P) as $r) {
            $out[] = [$r['symbol'], $r['exchange'], $r['members'] ? 'members' : 'price only', $P['d'], $f($r['close']), $f($r['r1d']), $f($r['r1w']),
                $f($r['r1m']), $f($r['r3m']), $f($r['r1y']), $f($r['d50']), $f($r['d200']), $f($r['rsi']), $f($r['fh']), $f($r['fl'])];
        }
        return $out;
    },

    'render' => function (): string {
        $P = ix_params();
        $rows = ix_rows($P);
        $pc = fn(?float $v, bool $strong = false) => $v === null ? '<td class="n na">–</td>'
            : '<td class="n ' . tone($v) . ($strong ? ' strong' : '') . '">' . pct($v, 1) . '</td>';
        ob_start(); ?>
<section class="rep-head">
  <div>
    <h1>Indices</h1>
    <p class="rule">Every tracked index: the ones with member lists (Market page) and the price-only ones from Kite's index list
      (India VIX, Nifty Next 50, Fin Nifty, factor and thematic indices, Sensex, Bankex). Returns, distance from the
      50 and 200 day SMA, RSI 14 and distance from the 52-week high / low. Click an index for its chart page.</p>
  </div>
  <form method="get" class="rep-controls">
    <input type="hidden" name="r" value="indices">
    <label>Show <select name="g" onchange="this.form.submit()"><?php foreach (IX_GROUPS as $k => $v): ?><option value="<?= h($k) ?>"<?= $k === $P['g'] ? ' selected' : '' ?>><?= h($v) ?></option><?php endforeach; ?></select></label>
    <label>Date <input type="date" name="d" value="<?= h($P['d']) ?>" onchange="this.form.submit()"></label>
    <?php if ($P['o'] !== 'r1d'): ?><input type="hidden" name="o" value="<?= h($P['o']) ?>"><?php endif; ?>
    <?php if ($P['dir'] !== ($P['o'] === 'sym' ? 'asc' : 'desc')): ?><input type="hidden" name="dir" value="<?= h($P['dir']) ?>"><?php endif; ?>
    <noscript><button>Show</button></noscript>
    <a class="btn" href="<?= h(ix_url($P, ['csv' => 1])) ?>">Download CSV</a>
  </form>
</section>
<p class="rep-scope"><?= count($rows) ?> indices on <?= h(nice_date($P['d'], 'j M Y')) ?>, sorted by <?= h(IX_COLS[$P['o']]) ?>
  (<?= $P['dir'] === 'asc' ? 'lowest first' : 'highest first' ?>); click a heading to sort, again to reverse.</p>
<?php if (!$rows): ?>
  <p class="empty">No index prices on this day<?= has_table('index_price') ? '' : ' - run <code>market init-db</code> then <code>market fetch</code>' ?>.</p>
<?php else: ?>
<div class="scroll">
<table class="ixr">
  <thead><tr>
    <?= ix_th($P, 'sym', 'Index', 'stk') ?><th scope="col" class="n">Close</th>
    <?php foreach (['r1d', 'r1w', 'r1m', 'r3m', 'r1y', 'd50', 'd200', 'rsi', 'fh', 'fl'] as $k) echo ix_th($P, $k, IX_COLS[$k]); ?>
  </tr></thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <th scope="row" class="stk"><a href="<?= h(stock_url($r['symbol'], $r['exchange'])) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], $P['d'], $r['name'], true, $r['exchange']) ?>
        <span class="ind"><?= h($r['exchange']) ?> · <?= $r['members'] ? h((int)$r['members_count'] . ' members') : 'price only' ?></span></th>
      <td class="n strong"><?= num($r['close']) ?></td>
      <?= $pc($r['r1d'], true) ?><?= $pc($r['r1w']) ?><?= $pc($r['r1m']) ?><?= $pc($r['r3m']) ?><?= $pc($r['r1y']) ?>
      <?= $pc($r['d50']) ?><?= $pc($r['d200']) ?>
      <td class="n<?= $r['rsi'] === null ? ' na' : ($r['rsi'] >= 70 ? ' up' : ($r['rsi'] <= 30 ? ' down' : '')) ?>"><?= $r['rsi'] === null ? '–' : number_format($r['rsi'], 0) ?></td>
      <?= $pc($r['fh']) ?><?= $pc($r['fl']) ?>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
</div>
<?php endif; ?>
<p class="foot-note">Returns compare the close on the date with the last close on or before 1 week / 1 month / 3 months / 1 year earlier;
  1D is the previous session. 52-week high / low use daily highs and lows. India VIX is a volatility index: high means fear, not gains.
  Price-only indices are added automatically by <code>market master</code> (part of <code>market fetch</code>).</p>
<?php
        return ob_get_clean();
    },
];
