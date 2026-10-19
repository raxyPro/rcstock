<?php
declare(strict_types=1);
require __DIR__ . '/lib.php';

$latest = latest_date();
if (!$latest) {
    fail_page('No prices loaded yet', 'Run <code>market backfill</code> and <code>market bars</code>, then reload this page.');
}
$req    = $_GET['d'] ?? '';
$d      = snap_date($req);
$period = array_key_exists($_GET['p'] ?? '', PERIODS) ? $_GET['p'] : '1D';
$top    = (int)($_GET['n'] ?? 15);
$top    = in_array($top, [10, 15, 25, 50], true) ? $top : 15;
$b      = sessions_back($d, PERIODS[$period]);
$prev   = sessions_back($d, 1);
$next   = next_session($d);

$indices = indices();
$byCode = array_column($indices, null, 'code');
$u = isset($byCode[$_GET['u'] ?? '']) ? $_GET['u'] : 'NIFTY500';
$sel = $byCode[$u] ?? null;

$snap = $b ? snapshot($d, $b) : [];
$members = memberships();
$idxPx = $b ? index_prices($d, $b) : [];

// rows for the selected universe
$rows = $sel ? array_intersect_key($snap, $members[(int)$sel['index_id']] ?? []) : $snap;
$br = breadth($rows);
usort($rows, fn($x, $y) => $y['chg'] <=> $x['chg']);
$gainers = array_slice(array_filter($rows, fn($r) => $r['chg'] > 0), 0, $top);
$losers = array_slice(array_reverse(array_filter($rows, fn($r) => $r['chg'] < 0)), 0, $top);

// sector tiles: index price change if the index has prices, else equal-weight average of members
$tiles = [];
foreach ($indices as $ix) {
    $mem = array_intersect_key($snap, $members[(int)$ix['index_id']] ?? []);
    if (!$mem) continue;
    $s = breadth($mem);
    $own = $idxPx[(int)$ix['security_id']] ?? null;
    $avg = array_sum(array_column($mem, 'chg')) / count($mem);
    $tiles[] = $ix + ['chg' => $own ? (float)$own['chg'] : $avg, 'level' => $own['close'] ?? null,
                      'from_members' => !$own, 'adv' => $s['adv'], 'dec' => $s['dec'], 'count' => count($mem)];
}
const HERO = ['NIFTY50', 'NIFTY500'];
const CAP_ORDER = ['NIFTYMIDCAP50', 'NIFTYMIDCAP100', 'NIFTYMIDCAP150', 'NIFTYSMLCAP50', 'NIFTYSMLCAP100', 'NIFTYSMLCAP250', 'NIFTYMICROCAP250'];
$broad = array_values(array_filter($tiles, fn($t) => in_array($t['code'], HERO, true)));
$caps = array_values(array_filter($tiles, fn($t) => $t['category'] === 'BROAD' && !in_array($t['code'], HERO, true)));
usort($caps, fn($x, $y) => [array_search($x['code'], CAP_ORDER, true) === false ? 99 : array_search($x['code'], CAP_ORDER, true), $x['name']]
                         <=> [array_search($y['code'], CAP_ORDER, true) === false ? 99 : array_search($y['code'], CAP_ORDER, true), $y['name']]);
$sectors = array_values(array_filter($tiles, fn($t) => $t['category'] !== 'BROAD'));
usort($sectors, fn($x, $y) => $y['chg'] <=> $x['chg']);

$keep = ['d' => $d === $latest ? null : $d, 'p' => $period === '1D' ? null : $period, 'u' => $u === 'NIFTY500' ? null : $u,
         'n' => $top === 15 ? null : $top];
$link = fn(array $over) => url(array_merge($keep, $over));
$showIndustry = !$sel || $sel['category'] === 'BROAD';
$tot = max(1, $br['adv'] + $br['dec'] + $br['unch']);

function mover_table(array $list, string $title, string $kind, bool $showIndustry, string $d, array $keep): void
{ ?>
    <section class="movers <?= $kind ?>" aria-labelledby="h-<?= $kind ?>">
      <h2 id="h-<?= $kind ?>"><?= h($title) ?></h2>
      <?php if (!$list): ?>
        <p class="empty"><?= $kind === 'gainers' ? 'No stock closed higher over this period.' : 'No stock closed lower over this period.' ?></p>
      <?php else: ?>
      <div class="scroll">
      <table>
        <thead><tr>
          <th class="rank" scope="col">#</th><th scope="col">Stock</th>
          <th class="n" scope="col">Change</th><th class="n" scope="col">Close</th>
          <th class="n" scope="col" title="Volume vs its 20-day average">Volume</th>
          <th class="n" scope="col" title="RSI 14, daily">RSI</th>
          <th class="n" scope="col" title="Distance from the 200-day moving average">200 DMA</th>
        </tr></thead>
        <tbody>
        <?php foreach ($list as $i => $r):
            $vx = $r['avg_vol'] ? (float)$r['volume'] / (float)$r['avg_vol'] : null;
            $v200 = $r['sma200'] ? ((float)$r['close'] / (float)$r['sma200'] - 1) * 100 : null; ?>
          <tr>
            <td class="rank"><?= $i + 1 ?></td>
            <td class="sym">
              <a href="stock.php<?= url(['s' => $r['symbol'], 'd' => $keep['d'], 'p' => $keep['p'], 'u' => $keep['u']]) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], $d, $r['name']) ?>
              <?php if ($showIndustry && $r['industry']): ?><span class="ind"><?= h($r['industry']) ?></span><?php endif; ?>
              <?php if ($r['patterns']): ?><span class="pats"><?php foreach ($r['patterns'] as $p): ?><span class="chip <?= strtolower($p['direction']) ?>"><?= h(pattern_label($p['pattern'])) ?></span><?php endforeach; ?></span><?php endif; ?>
            </td>
            <td class="n chg <?= tone($r['chg']) ?>"><?= pct($r['chg']) ?></td>
            <td class="n"><?= num($r['close']) ?></td>
            <td class="n<?= $vx !== null && $vx >= 2 ? ' hot' : '' ?>" title="<?= vol($r['volume']) ?> shares"><?= $vx === null ? '–' : number_format($vx, 1) . '×' ?></td>
            <td class="n<?= $r['rsi14'] !== null && ((float)$r['rsi14'] >= 70 || (float)$r['rsi14'] <= 30) ? ' hot' : '' ?>"><?= num($r['rsi14'], 0) ?></td>
            <td class="n <?= tone($v200) ?>"><?= pct($v200, 1) ?></td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
      </div>
      <?php endif; ?>
    </section>
<?php }
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Market on <?= h(nice_date($d)) ?> | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./">rcstock market</a>
  <nav class="main" aria-label="Pages">
    <a href="./<?= url(['d' => $keep['d'], 'u' => $keep['u']]) ?>" aria-current="page">Market</a>
    <a href="scans.php<?= url(['d' => $keep['d'], 'u' => $keep['u']]) ?>">Scans</a>
  </nav>
  <form class="controls" method="get">
    <?php if ($keep['d']): ?><input type="hidden" name="d" value="<?= h($d) ?>"><?php endif; ?>
    <label>Universe
      <select name="u" onchange="this.form.submit()">
        <?php foreach (['BROAD' => 'Broad market', 'SECTORAL' => 'Sector', 'THEMATIC' => 'Theme'] as $cat => $label):
            $opts = array_filter($indices, fn($x) => $x['category'] === $cat); if (!$opts) continue; ?>
          <optgroup label="<?= $label ?>">
            <?php foreach ($opts as $o): ?><option value="<?= h($o['code']) ?>"<?= $o['code'] === $u ? ' selected' : '' ?>><?= h($o['name']) ?></option><?php endforeach; ?>
          </optgroup>
        <?php endforeach; ?>
      </select>
    </label>
    <?php if ($keep['p']): ?><input type="hidden" name="p" value="<?= h($period) ?>"><?php endif; ?>
    <noscript><button>Show</button></noscript>
  </form>
  <nav class="seg" aria-label="Change over">
    <?php foreach (PERIODS as $k => $_): ?>
      <a href="<?= $link(['p' => $k === '1D' ? null : $k]) ?>"<?= $k === $period ? ' aria-current="true"' : '' ?>><?= $k ?></a>
    <?php endforeach; ?>
  </nav>
</header>

<main class="wrap">
  <section class="dial" aria-label="Snapshot date">
    <div class="when">
      <div class="dateline">
        <a class="step" href="<?= $prev ? $link(['d' => $prev]) : '#' ?>" aria-label="Previous trading day"<?= $prev ? '' : ' aria-disabled="true"' ?>>‹</a>
        <h1><time datetime="<?= h($d) ?>"><span class="dow"><?= h(nice_date($d, 'D')) ?></span> <?= h(nice_date($d, 'j M Y')) ?></time></h1>
        <a class="step" href="<?= $next ? $link(['d' => $next]) : '#' ?>" aria-label="Next trading day"<?= $next ? '' : ' aria-disabled="true"' ?>>›</a>
      </div>
      <form method="get" class="pick">
        <?php foreach (['p' => $keep['p'], 'u' => $keep['u'], 'n' => $keep['n']] as $k => $v): if ($v): ?><input type="hidden" name="<?= $k ?>" value="<?= h((string)$v) ?>"><?php endif; endforeach; ?>
        <label for="d">Go to date</label>
        <input id="d" type="date" name="d" value="<?= h($d) ?>" max="<?= h($latest) ?>" onchange="this.form.submit()">
        <noscript><button>Go</button></noscript>
        <?php if ($d !== $latest): ?><a href="<?= $link(['d' => null]) ?>">Back to latest (<?= h(nice_date($latest, 'j M')) ?>)</a><?php endif; ?>
      </form>
      <p class="vs">
        <?php if ($b): ?>Change over <?= PERIOD_NAMES[$period] ?>, since the close on <?= h(nice_date($b)) ?>.<?php else: ?>Not enough history before this date for a <?= PERIOD_NAMES[$period] ?> change.<?php endif; ?>
        <?php if ($req && $req !== $d): ?><br>No trading on <?= h(nice_date($req)) ?>, showing the session before it.<?php endif; ?>
      </p>
    </div>
    <div class="broad">
      <?php foreach ($broad as $t): ?>
        <a href="<?= $link(['u' => $t['code'] === 'NIFTY500' ? null : $t['code']]) ?>" class="<?= $t['code'] === $u ? 'on' : '' ?>">
          <span class="nm"><?= h($t['name']) ?></span>
          <span class="lv"><?= $t['level'] ? num($t['level']) : $t['count'] . ' stocks' ?></span>
          <span class="chg <?= tone($t['chg']) ?>"><?= pct($t['chg']) ?></span>
        </a>
      <?php endforeach; ?>
    </div>
  </section>

  <section class="breadth" aria-label="Market breadth">
    <div class="split" role="img" aria-label="<?= $br['adv'] ?> advancing, <?= $br['dec'] ?> declining, <?= $br['unch'] ?> unchanged">
      <span class="a" style="flex-grow: <?= $br['adv'] / $tot ?>"></span><span class="u" style="flex-grow: <?= $br['unch'] / $tot ?>"></span><span class="d" style="flex-grow: <?= $br['dec'] / $tot ?>"></span>
    </div>
    <dl>
      <div><dt>Advancing</dt><dd class="up"><?= $br['adv'] ?></dd></div>
      <div><dt>Declining</dt><dd class="down"><?= $br['dec'] ?></dd></div>
      <div><dt>Median move</dt><dd class="<?= tone($br['median']) ?>"><?= pct($br['median']) ?></dd></div>
      <div><dt>Above 50 DMA</dt><dd><?= pct($br['pct50'], 0, false) ?></dd></div>
      <div><dt>Above 200 DMA</dt><dd><?= pct($br['pct200'], 0, false) ?></dd></div>
      <div><dt>Bull / bear patterns</dt><dd><span class="up"><?= $br['bull'] ?></span> / <span class="down"><?= $br['bear'] ?></span></dd></div>
    </dl>
    <p class="scope"><?= h($sel['name'] ?? 'All stocks') ?>, <?= $br['n'] ?> stocks with prices on this day.</p>
  </section>

  <?php if ($caps): ?>
  <section class="sectors caps" aria-labelledby="h-caps">
    <h2 id="h-caps">Market cap</h2>
    <ul>
      <?php foreach ($caps as $t): $tn = tone($t['chg']); ?>
        <li style="--t: <?= tint($t['chg'], $period) ?>%" class="<?= $tn ?><?= $t['code'] === $u ? ' on' : '' ?>">
          <a href="<?= $link(['u' => $t['code']]) ?>">
            <span class="nm"><?= h(preg_replace('/^Nifty\s*/', '', $t['name'])) ?></span>
            <span class="chg"><?= pct($t['chg']) ?></span>
            <span class="ad"><?= $t['adv'] ?> up, <?= $t['dec'] ?> down<?= $t['from_members'] ? '; members average' : '' ?></span>
          </a>
        </li>
      <?php endforeach; ?>
    </ul>
  </section>
  <?php endif; ?>

  <section class="sectors" aria-labelledby="h-sectors">
    <h2 id="h-sectors">Sectors</h2>
    <ul>
      <?php foreach ($sectors as $t): $tn = tone($t['chg']); ?>
        <li style="--t: <?= tint($t['chg'], $period) ?>%" class="<?= $tn ?><?= $t['code'] === $u ? ' on' : '' ?>">
          <a href="<?= $link(['u' => $t['code']]) ?>">
            <span class="nm"><?= h(preg_replace('/^Nifty\s*/', '', $t['name'])) ?></span>
            <span class="chg"><?= pct($t['chg']) ?></span>
            <span class="ad"><?= $t['adv'] ?> up, <?= $t['dec'] ?> down<?= $t['from_members'] ? '; members average' : '' ?></span>
          </a>
        </li>
      <?php endforeach; ?>
    </ul>
  </section>

  <div class="pair">
    <?php mover_table($gainers, 'Top gainers', 'gainers', $showIndustry, $d, $keep); ?>
    <?php mover_table($losers, 'Top losers', 'losers', $showIndustry, $d, $keep); ?>
  </div>
  <p class="more">Show
    <?php foreach ([10, 15, 25, 50] as $n): ?>
      <a href="<?= $link(['n' => $n === 15 ? null : $n]) ?>"<?= $n === $top ? ' aria-current="true"' : '' ?>><?= $n ?></a>
    <?php endforeach; ?> per list</p>
</main>
<footer class="wrap foot">
  Prices are split and bonus adjusted. Index members are today's NSE lists, also used for past dates.
  Volume is shown against the stock's 20-day average; RSI 14 and the 200 DMA are as of the snapshot day.
</footer>
<?= page_scripts() ?>
</body>
</html>
