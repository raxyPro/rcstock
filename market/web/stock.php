<?php
declare(strict_types=1);
require __DIR__ . '/lib.php';

$sym = strtoupper(trim($_GET['s'] ?? ''));
$sec = $sym ? (q("SELECT * FROM security WHERE symbol = ? ORDER BY sec_type = 'EQ' DESC LIMIT 1", [$sym])[0] ?? null) : null;
if (!$sec) fail_page('Stock not found', 'No security with symbol <code>' . h($sym) . '</code>. <a href="./">Back to the dashboard</a>.', 404);
$sid = (int)$sec['security_id'];

$d = snap_date($_GET['d'] ?? '');
$d = q1('SELECT MAX(trade_date) FROM price_daily WHERE security_id = ? AND trade_date <= ?', [$sid, $d]) ?? $d;
$latest = latest_date();
$back = ['d' => ($_GET['d'] ?? '') ?: null, 'p' => $_GET['p'] ?? null, 'u' => $_GET['u'] ?? null];

$hist = q("SELECT trade_date, close, volume, sma50, sma200, rsi14 FROM v_daily_ind
           WHERE security_id = ? AND trade_date <= ? ORDER BY trade_date DESC LIMIT 250", [$sid, $d]);
$hist = array_reverse($hist);
$today = end($hist) ?: null;

$changes = [];
foreach (PERIODS as $k => $n) {
    $bd = sessions_back($d, $n);
    $bc = $bd ? q1('SELECT close FROM price_daily WHERE security_id = ? AND trade_date = ?', [$sid, $bd]) : null;
    $changes[$k] = ($bc && $today) ? ((float)$today['close'] / (float)$bc - 1) * 100 : null;
}

$tf = [
    'Daily' => q("SELECT trade_date AS bar, 0 AS is_partial, close, sma20, sma50, sma100, sma200, rsi14 FROM v_daily_ind
                  WHERE security_id = ? AND trade_date = ?", [$sid, $d])[0] ?? null,
    'Weekly' => q("SELECT week_start AS bar, is_partial, close, sma20, sma50, sma100, NULL AS sma200, rsi14 FROM v_weekly_ind
                   WHERE security_id = ? AND week_start <= ? ORDER BY week_start DESC LIMIT 1", [$sid, $d])[0] ?? null,
    'Monthly' => q("SELECT month_start AS bar, is_partial, close, sma20, sma50, NULL AS sma100, NULL AS sma200, rsi14 FROM v_monthly_ind
                    WHERE security_id = ? AND month_start <= ? ORDER BY month_start DESC LIMIT 1", [$sid, $d])[0] ?? null,
];
$tfCode = ['Daily' => 'D', 'Weekly' => 'W', 'Monthly' => 'M'];
$tfPats = [];
foreach ($tf as $name => $row) {
    $tfPats[$name] = $row ? q('SELECT pattern, direction FROM candle_pattern WHERE security_id = ? AND timeframe = ? AND bar_date = ?',
        [$sid, $tfCode[$name], $row['bar']]) : [];
}
$recent = q("SELECT bar_date, pattern, direction FROM candle_pattern
             WHERE security_id = ? AND timeframe = 'D' AND bar_date <= ? AND bar_date >= ?
             ORDER BY bar_date DESC, pattern", [$sid, $d, sessions_back($d, 30) ?? $d]);
$member = q("SELECT i.code, i.name FROM index_membership m JOIN index_master i USING (index_id)
             WHERE m.security_id = ? AND m.valid_to IS NULL AND i.active = 1 ORDER BY i.category, i.name", [$sid]);

/** Polyline points for a series inside a box. */
function line(array $vals, float $lo, float $hi, int $w, int $h, int $top = 0): string
{
    $n = count($vals);
    $pts = [];
    foreach ($vals as $i => $v) {
        if ($v === null) continue;
        $x = $n > 1 ? $i * $w / ($n - 1) : 0;
        $y = $top + $h - (((float)$v - $lo) / max($hi - $lo, 1e-9)) * $h;
        $pts[] = round($x, 1) . ',' . round($y, 1);
    }
    return implode(' ', $pts);
}

$W = 1000; $H = 260; $RH = 70;
$closes = array_column($hist, 'close');
$all = array_filter(array_merge($closes, array_column($hist, 'sma50'), array_column($hist, 'sma200')), fn($v) => $v !== null);
$lo = $all ? (float)min($all) * 0.98 : 0; $hi = $all ? (float)max($all) * 1.02 : 1;
$first = $hist[0]['trade_date'] ?? null;
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= h($sec['symbol']) ?> on <?= h(nice_date($d)) ?> | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./<?= url($back) ?>">rcstock market</a>
  <a class="back" href="./<?= url($back) ?>">Back to the market on <?= h(nice_date($d, 'j M Y')) ?></a>
</header>
<main class="wrap stock">
  <section class="head">
    <h1><?= h($sec['symbol']) ?></h1>
    <p class="nm"><?= h($sec['name']) ?><?= $sec['industry'] ? ', ' . h($sec['industry']) : '' ?></p>
    <?php if ($today): ?>
      <p class="px"><span class="lv"><?= num($today['close']) ?></span> close on <?= h(nice_date($d)) ?></p>
    <?php else: ?>
      <p class="empty">No prices for this stock on or before <?= h(nice_date($d)) ?>.</p>
    <?php endif; ?>
    <dl class="periods">
      <?php foreach ($changes as $k => $c): ?><div><dt><?= PERIOD_NAMES[$k] ?></dt><dd class="<?= tone($c) ?>"><?= pct($c) ?></dd></div><?php endforeach; ?>
    </dl>
  </section>

  <?php if (count($hist) > 1): ?>
  <figure class="chart">
    <svg viewBox="0 0 <?= $W ?> <?= $H + $RH + 24 ?>" preserveAspectRatio="none" role="img"
         aria-label="Close price with 50 and 200 day moving averages and RSI, <?= h(nice_date($first)) ?> to <?= h(nice_date($d)) ?>">
      <polyline class="s200" points="<?= line(array_column($hist, 'sma200'), $lo, $hi, $W, $H) ?>"/>
      <polyline class="s50" points="<?= line(array_column($hist, 'sma50'), $lo, $hi, $W, $H) ?>"/>
      <polyline class="px" points="<?= line($closes, $lo, $hi, $W, $H) ?>"/>
      <g transform="translate(0 <?= $H + 24 ?>)">
        <rect class="rsi-band" x="0" y="<?= $RH * 0.3 ?>" width="<?= $W ?>" height="<?= $RH * 0.4 ?>"/>
        <polyline class="rsi" points="<?= line(array_column($hist, 'rsi14'), 0, 100, $W, $RH) ?>"/>
      </g>
    </svg>
    <figcaption>
      <span class="k k-px">Close</span><span class="k k-s50">50 DMA</span><span class="k k-s200">200 DMA</span>
      <span class="k k-rsi">RSI 14, band 30 to 70</span>
      <span class="range"><?= h(nice_date($first, 'j M Y')) ?> to <?= h(nice_date($d, 'j M Y')) ?>, low <?= num(min($closes)) ?>, high <?= num(max($closes)) ?></span>
    </figcaption>
  </figure>
  <?php endif; ?>

  <section aria-labelledby="h-tf">
    <h2 id="h-tf">Trend by timeframe</h2>
    <div class="scroll">
    <table class="tf">
      <thead><tr><th scope="col">Bar</th><th class="n" scope="col">Close</th><th class="n" scope="col">SMA 20</th><th class="n" scope="col">SMA 50</th>
        <th class="n" scope="col">SMA 100</th><th class="n" scope="col">SMA 200</th><th class="n" scope="col">RSI 14</th><th scope="col">Pattern on this bar</th></tr></thead>
      <tbody>
      <?php foreach ($tf as $name => $r): if (!$r) continue; ?>
        <tr>
          <th scope="row"><?= $name ?><span class="sub"><?= $name === 'Daily' ? h(nice_date($r['bar'], 'j M')) : ($name === 'Weekly' ? 'week of ' . h(nice_date($r['bar'], 'j M')) : h(nice_date($r['bar'], 'M Y'))) ?><?= $r['is_partial'] ? ', still open' : '' ?></span></th>
          <td class="n"><?= num($r['close']) ?></td>
          <?php foreach (['sma20', 'sma50', 'sma100', 'sma200'] as $c):
              $vs = $r[$c] ? ((float)$r['close'] / (float)$r[$c] - 1) * 100 : null; ?>
            <td class="n"><?php if ($r[$c] === null): ?>–<?php else: ?><?= num($r[$c]) ?><span class="sub <?= tone($vs) ?>"><?= pct($vs, 1) ?></span><?php endif; ?></td>
          <?php endforeach; ?>
          <td class="n<?= $r['rsi14'] !== null && ((float)$r['rsi14'] >= 70 || (float)$r['rsi14'] <= 30) ? ' hot' : '' ?>"><?= num($r['rsi14'], 1) ?></td>
          <td class="pat"><?php foreach ($tfPats[$name] as $p): ?><span class="chip <?= strtolower($p['direction']) ?>"><?= h(pattern_label($p['pattern'])) ?></span><?php endforeach; ?></td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
  </section>

  <div class="pair">
    <section aria-labelledby="h-pat">
      <h2 id="h-pat">Daily patterns, last 30 sessions</h2>
      <?php if (!$recent): ?><p class="empty">No patterns in the last 30 sessions.</p><?php else: ?>
      <ul class="plist">
        <?php foreach ($recent as $p): ?>
          <li><time datetime="<?= h($p['bar_date']) ?>"><?= h(nice_date($p['bar_date'], 'D j M')) ?></time>
            <span class="chip <?= strtolower($p['direction']) ?>"><?= h(pattern_label($p['pattern'])) ?></span></li>
        <?php endforeach; ?>
      </ul>
      <?php endif; ?>
    </section>
    <section aria-labelledby="h-mem">
      <h2 id="h-mem">Member of</h2>
      <?php if (!$member): ?><p class="empty">Not in any tracked index today.</p><?php else: ?>
      <ul class="tags">
        <?php foreach ($member as $m): ?><li><a href="./<?= url(['d' => $back['d'], 'p' => $back['p'], 'u' => $m['code']]) ?>"><?= h($m['name']) ?></a></li><?php endforeach; ?>
      </ul>
      <?php endif; ?>
    </section>
  </div>
</main>
<footer class="wrap foot">Weekly and monthly rows show the bar that contains the snapshot day; for past dates that bar includes the rest of its week or month.</footer>
</body>
</html>
