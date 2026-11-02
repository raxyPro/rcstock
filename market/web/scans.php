<?php
declare(strict_types=1);
require __DIR__ . '/lib.php';

const VARIANT = ['HIGH_3M' => '3M', 'HIGH_6M' => '6M', 'HIGH_12M' => '12M', 'HIGH_ALL' => 'All-time',
                 'RSI_GFS' => 'M>60 W>60 D<40', 'RSI_D80' => 'D>80', 'SMA50_ALIGN' => ''];
const TF_NAME = ['D' => 'Daily', 'W' => 'Weekly', 'M' => 'Monthly'];
// sections folded away until clicked (the choice is remembered per browser): "In more than one scan" and these priorities
const FOLDED_PRIORITIES = [6];

$hasTables = (int)q1("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'scan_result'");
if (!$hasTables) fail_page('No scans yet', 'Run <code>market init-db</code> and then <code>market scans</code>, then reload this page.');

$runs = q('SELECT scan_date, run_at, securities, hits FROM scan_run ORDER BY scan_date');
if (!$runs) fail_page('No scans stored yet', 'Run <code>market scans</code> for the latest day, or <code>market scans --date 2026-10-16</code> for any day.');
$runDates = array_column($runs, 'scan_date');
$runBy = array_column($runs, null, 'scan_date');
$lastRun = end($runDates);

// snapshot day: the requested day if scanned, else the last scanned day on or before it
$req = $_GET['d'] ?? '';
$d = $lastRun;
$missing = null;
if ($req && preg_match('/^\d{4}-\d{2}-\d{2}$/', $req)) {
    $snapped = snap_date($req);
    if (isset($runBy[$snapped])) {
        $d = $snapped;
    } else {
        $missing = $snapped;
        $before = array_values(array_filter($runDates, fn($x) => $x <= $snapped));
        $d = $before ? end($before) : $runDates[0];
    }
}
$i = array_search($d, $runDates, true);
$prev = $i > 0 ? $runDates[$i - 1] : null;
$next = $i < count($runDates) - 1 ? $runDates[$i + 1] : null;

$indices = indices();
[$u, $sel, $members] = universe_pick($indices, $_GET['u'] ?? '');

$defs = q('SELECT * FROM scan_definition ORDER BY priority, sort_order');
$defBy = array_column($defs, null, 'scan_code');
$prioName = [1 => 'New highs', 2 => '50 SMA support', 3 => 'RSI',
             4 => '50 SMA alignment', 5 => '50 SMA cross', 6 => 'Hammer'];

$res = q("SELECT r.*, s.symbol, s.name, s.industry, s.exchange FROM scan_result r JOIN security s USING (security_id)
          JOIN scan_definition sd ON sd.scan_code = r.scan_code
          WHERE r.scan_date = ? ORDER BY sd.sort_order", [$d]);
$res = array_values(array_filter($res, fn($r) => isset($members[(int)$r['security_id']])));

// group: priority -> security -> row with all variants
$groups = [];
$perStock = [];
foreach ($res as $r) {
    $def = $defBy[$r['scan_code']] ?? null;
    if (!$def) continue;
    $p = (int)$def['priority'];
    $sid = (int)$r['security_id'];
    $g = &$groups[$p][$sid];
    $g ??= $r + ['variants' => [], 'details_all' => []];
    $g['variants'][] = $r['scan_code'];
    $g['details_all'][$r['scan_code']] = json_decode($r['details'] ?? '{}', true) ?: [];
    unset($g);
    $perStock[$sid]['row'] = $r;
    $perStock[$sid]['prio'][$p] = true;
}
foreach ($groups as $p => &$rowsP) {
    uasort($rowsP, fn($a, $b) => [count($b['variants']), (float)$b['vol_ratio']] <=> [count($a['variants']), (float)$a['vol_ratio']]);
}
unset($rowsP);
$multi = array_filter($perStock, fn($x) => count($x['prio']) >= 2);
uasort($multi, fn($a, $b) => count($b['prio']) <=> count($a['prio']));

function variant_label(string $code): string
{
    if (isset(VARIANT[$code])) return VARIANT[$code];
    return TF_NAME[substr($code, -1)] ?? $code;
}

function detail_text(string $code, array $x): string
{
    $n = fn($v, $dp = 2) => number_format((float)$v, $dp);
    $sgn = fn($v) => pct($v, 1);
    return match (true) {
        str_starts_with($code, 'HIGH_') => 'Previous high ' . $n($x['prev_high'] ?? 0),
        str_starts_with($code, 'SMA50_SUPPORT') => 'Low ' . $sgn($x['low_vs_sma_pct'] ?? 0) . ' from the 50 SMA (' . $n($x['sma50'] ?? 0) . ')',
        $code === 'RSI_GFS' => 'RSI monthly ' . $n($x['rsi_m'] ?? 0, 1) . ', weekly ' . $n($x['rsi_w'] ?? 0, 1)
            . ', daily ' . $n($x['rsi_d'] ?? 0, 1),
        $code === 'RSI_D80' => 'Daily RSI ' . $n($x['rsi_d'] ?? 0, 1),
        $code === 'SMA50_ALIGN' => 'Monthly ' . $sgn($x['m_close_vs_sma'] ?? 0) . ' and weekly ' . $sgn($x['w_close_vs_sma'] ?? 0)
            . ' above the 50 SMA; daily crossed ' . $n($x['d_sma50'] ?? 0),
        str_starts_with($code, 'SMA50_CROSS') => 'Closed ' . $sgn($x['close_vs_sma_pct'] ?? 0) . ' above the 50 SMA (' . $n($x['sma50'] ?? 0) . ')',
        str_starts_with($code, 'HAMMER') => (!empty($x['green']) ? 'Green' : 'Red') . ' hammer: lower shadow ' . $n($x['lower_x_body'] ?? 0, 1)
            . 'x the body, upper shadow ' . $n($x['upper_pct_of_range'] ?? 0, 0) . '% of the range; fell ' . $sgn($x['fall_pct'] ?? 0) . ' over the 5 bars before',
        default => '',
    };
}

$keep = ['d' => $d === $lastRun ? null : $d, 'u' => $u === 'NIFTY500' ? null : $u];
$link = fn(array $over) => url(array_merge($keep, $over));
$stockLink = fn(string $sym, ?string $ex = null) => stock_url($sym, $ex, ['d' => $d, 'u' => $keep['u']]);
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Scans on <?= h(nice_date($d)) ?> | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./<?= url(['d' => $keep['d'], 'u' => $keep['u']]) ?>">rcstock market</a>
  <?= main_nav('scans', $keep) ?>
  <form class="controls" method="get">
    <?php if ($keep['d']): ?><input type="hidden" name="d" value="<?= h($d) ?>"><?php endif; ?>
    <label>Universe <?= universe_select($indices, $u) ?></label>
    <noscript><button>Show</button></noscript>
  </form>
</header>

<main class="wrap">
  <section class="dial" aria-label="Scan date">
    <div class="when">
      <div class="dateline">
        <a class="step" href="<?= $prev ? $link(['d' => $prev]) : '#' ?>" aria-label="Previous scanned day"<?= $prev ? '' : ' aria-disabled="true"' ?>>‹</a>
        <h1><time datetime="<?= h($d) ?>"><span class="dow"><?= h(nice_date($d, 'D')) ?></span> <?= h(nice_date($d, 'j M Y')) ?></time></h1>
        <a class="step" href="<?= $next ? $link(['d' => $next]) : '#' ?>" aria-label="Next scanned day"<?= $next ? '' : ' aria-disabled="true"' ?>>›</a>
      </div>
      <form method="get" class="pick">
        <?php if ($keep['u']): ?><input type="hidden" name="u" value="<?= h($u) ?>"><?php endif; ?>
        <label for="d">Go to date</label>
        <input id="d" type="date" name="d" value="<?= h($d) ?>" min="<?= h($runDates[0]) ?>" max="<?= h($lastRun) ?>" onchange="this.form.submit()">
        <noscript><button>Go</button></noscript>
        <?php if ($d !== $lastRun): ?><a href="<?= $link(['d' => null]) ?>">Back to latest scan (<?= h(nice_date($lastRun, 'j M')) ?>)</a><?php endif; ?>
      </form>
      <p class="vs">
        Signals as they stood at the close on this day; weekly and monthly bars use only data up to it.
        <?= count($runDates) ?> scanned <?= count($runDates) === 1 ? 'day' : 'days' ?> stored, from <?= h(nice_date($runDates[0], 'j M Y')) ?>.
        <?php if ($missing): ?><br>No scan stored for <?= h(nice_date($missing)) ?>. Run <code>market scans --date <?= h($missing) ?></code>, showing the scan before it.<?php endif; ?>
      </p>
    </div>
    <ol class="prio-index">
      <?php foreach ($prioName as $p => $name): $n = count($groups[$p] ?? []); ?>
        <li class="<?= $n ? '' : 'none' ?>"><a href="#p<?= $p ?>"><span class="pn"><?= $p ?></span><span class="nm"><?= h($name) ?></span><span class="ct"><?= $n ?></span></a></li>
      <?php endforeach; ?>
    </ol>
  </section>

  <?php if ($multi): ?>
  <section class="confluence" aria-labelledby="h-multi">
    <details class="fold" data-fold="multi">
    <summary class="fold-sum"><h2 id="h-multi">In more than one scan</h2><span class="fold-n"><?= count($multi) ?> stocks</span><span class="fold-hint"></span></summary>
    <ul>
      <?php foreach ($multi as $sid => $m): ?>
        <li><a href="<?= h($stockLink($m['row']['symbol'], $m['row']['exchange'])) ?>"><?= h($m['row']['symbol']) ?></a><?= sym_actions($m['row']['symbol'], $d, $m['row']['name'], true, $m['row']['exchange']) ?>
          <span class="chg <?= tone($m['row']['chg_pct']) ?>"><?= pct($m['row']['chg_pct']) ?></span>
          <span class="pr"><?php foreach (array_keys($m['prio']) as $p): ?><a class="pchip" href="#p<?= $p ?>" title="<?= h($prioName[$p]) ?>"><?= $p ?></a><?php endforeach; ?></span>
        </li>
      <?php endforeach; ?>
    </ul>
    </details>
  </section>
  <?php endif; ?>

  <?php foreach ($prioName as $p => $name):
      $rowsP = $groups[$p] ?? [];
      $pdefs = array_filter($defs, fn($x) => (int)$x['priority'] === $p); ?>
  <?php $fold = in_array($p, FOLDED_PRIORITIES, true); ?>
  <section class="scan" id="p<?= $p ?>" aria-labelledby="h-p<?= $p ?>">
    <?php if ($fold): ?><details class="fold" data-fold="p<?= $p ?>"><summary class="fold-sum"><h2 id="h-p<?= $p ?>"><span class="pn"><?= $p ?></span><?= h($name) ?></h2><span class="fold-n"><?= count($rowsP) ?> stocks</span><span class="fold-hint"></span></summary><?php endif; ?>
    <div class="scan-head">
      <?php if (!$fold): ?><h2 id="h-p<?= $p ?>"><span class="pn"><?= $p ?></span><?= h($name) ?></h2><?php endif; ?>
      <p><?php foreach ($pdefs as $df): ?><span class="rule"><?= count($pdefs) > 1 ? '<b>' . h(variant_label($df['scan_code'])) . ':</b> ' : '' ?><?= h($df['description']) ?>.</span> <?php endforeach; ?></p>
    </div>
    <?php if (!$rowsP): ?>
      <p class="empty">No <?= h($sel['name']) ?> stock matched on this day.</p>
    <?php else: ?>
    <div class="scroll">
    <table>
      <thead><tr>
        <th scope="col">Stock</th><th class="n" scope="col">Change</th><th class="n" scope="col">Close</th>
        <th class="n" scope="col" title="Volume vs its 20-day average">Volume</th><th class="n" scope="col" title="Daily RSI 14">RSI</th>
        <?php if (count($pdefs) > 1): ?><th scope="col">Matched</th><?php endif; ?>
        <th scope="col">Why</th>
      </tr></thead>
      <tbody>
      <?php foreach ($rowsP as $r):
          $lead = end($r['variants']); $vx = $r['vol_ratio']; ?>
        <tr>
          <td class="sym"><a href="<?= h($stockLink($r['symbol'], $r['exchange'])) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], $d, $r['name'], true, $r['exchange']) ?><?php if ($r['industry']): ?><span class="ind"><?= h($r['industry']) ?></span><?php endif; ?></td>
          <td class="n chg <?= tone($r['chg_pct']) ?>"><?= pct($r['chg_pct']) ?></td>
          <td class="n"><?= num($r['close']) ?></td>
          <td class="n<?= $vx !== null && (float)$vx >= 2 ? ' hot' : '' ?>"><?= $vx === null ? '–' : number_format((float)$vx, 1) . '×' ?></td>
          <td class="n<?= $r['rsi_d'] !== null && ((float)$r['rsi_d'] >= 70 || (float)$r['rsi_d'] <= 30) ? ' hot' : '' ?>"><?= num($r['rsi_d'], 0) ?></td>
          <?php if (count($pdefs) > 1): ?>
            <td class="vars"><?php foreach ($pdefs as $df): $on = in_array($df['scan_code'], $r['variants'], true); ?><span class="var<?= $on ? ' on' : '' ?>"><?= h(variant_label($df['scan_code'])) ?></span><?php endforeach; ?></td>
          <?php endif; ?>
          <td class="why"><?= h(detail_text($lead, $r['details_all'][$lead] ?? [])) ?></td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
    <?php endif; ?>
    <?php if ($fold): ?></details><?php endif; ?>
  </section>
  <?php endforeach; ?>
</main>
<footer class="wrap foot">
  Showing <?= h($sel['name']) ?><?= $sel['category'] === 'WATCH' ? ' (the stocks in this watchlist today)' : (in_array($sel['category'], ['ALL', 'FNO'], true) ? ' (stocks tracked today)' : ' members (today\'s NSE lists, also used for past dates)') ?>. Scan on this day ran
  <?= h(date('j M Y H:i', strtotime($runBy[$d]['run_at']))) ?> over <?= (int)$runBy[$d]['securities'] ?> stocks.
  Rules live in <code>agents/scans.py</code>.
</footer>
<?= page_scripts() ?>
</body>
</html>
