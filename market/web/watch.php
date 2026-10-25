<?php
declare(strict_types=1);
require __DIR__ . '/lib.php';

if (!has_table('watchlist')) fail_page('Watchlists are not set up yet', 'Run <code>market init-db</code> once, then reload this page.');
$latest = latest_date();
if (!$latest) fail_page('No prices loaded yet', 'Run <code>market backfill</code> and <code>market bars</code>, then reload this page.');

$lists = watchlists();
$byCode = array_column($lists, null, 'code');
$w = strtoupper((string)($_GET['w'] ?? ''));
$wl = $byCode[$w] ?? ($lists[0] ?? null);
$d = snap_date($_GET['d'] ?? '');
$keep = ['d' => $d === $latest ? null : $d];

const SORTS = ['sym' => 'Stock', 'since' => 'Since', 'c1d' => '1D', 'c1m' => '1M', 'c3m' => '3M', 'c1y' => '1Y', 'hi' => 'From high', 'added' => 'Added', 'listed' => 'Listed'];

/** One row per stock in the list, measured as of $d. */
function watch_rows(int $wid, string $d): array
{
    $rows = q("SELECT s.security_id, s.exchange, s.symbol, s.name, s.industry, w.added_on, w.added_via, w.note,
                      li.listing_date, li.board, st.last_date
               FROM watchlist_item w JOIN security s USING (security_id)
               LEFT JOIN listing li ON li.exchange = s.exchange AND li.symbol = s.symbol
               LEFT JOIN sync_state st ON st.security_id = s.security_id
               WHERE w.watchlist_id = ? AND w.removed_on IS NULL", [$wid]);
    if (!$rows) return [];
    $out = [];
    foreach ($rows as $r) $out[(int)$r['security_id']] = $r + ['close' => null, 'on' => null];
    $ids = implode(',', array_keys($out));
    $set = function (string $sql, array $p, callable $f) use (&$out) {
        foreach (q($sql, $p) as $x) if (isset($out[(int)$x['security_id']])) $f($out[(int)$x['security_id']], $x);
    };
    // last close on or before d
    $set("SELECT p.security_id, p.trade_date, p.close, i.rsi14, i.sma50 FROM price_daily p
          JOIN (SELECT security_id, MAX(trade_date) AS t FROM price_daily WHERE security_id IN ($ids) AND trade_date <= ? GROUP BY security_id) m
            ON m.security_id = p.security_id AND m.t = p.trade_date
          LEFT JOIN indicator_daily i ON i.security_id = p.security_id AND i.trade_date = p.trade_date", [$d],
        function (&$o, $x) { $o['on'] = $x['trade_date']; $o['close'] = (float)$x['close']; $o['rsi_d'] = $x['rsi14']; $o['sma50_d'] = $x['sma50']; });
    foreach (['c1d' => 1, 'c1m' => 21, 'c3m' => 63, 'c1y' => 252] as $k => $n) {
        $b = sessions_back($d, $n);
        if (!$b) continue;
        $set("SELECT p.security_id, p.close FROM price_daily p
              JOIN (SELECT security_id, MAX(trade_date) AS t FROM price_daily WHERE security_id IN ($ids) AND trade_date <= ?
                    GROUP BY security_id) m ON m.security_id = p.security_id AND m.t = p.trade_date", [$b],
            function (&$o, $x) use ($k) { $o[$k . '_base'] = (float)$x['close']; });
    }
    // first close (listing day for new listings), close on the day it was added, highs
    $set("SELECT p.security_id, p.trade_date, p.close FROM price_daily p
          JOIN (SELECT security_id, MIN(trade_date) AS t FROM price_daily WHERE security_id IN ($ids) GROUP BY security_id) m
            ON m.security_id = p.security_id AND m.t = p.trade_date", [],
        function (&$o, $x) { $o['first_day'] = $x['trade_date']; $o['first_close'] = (float)$x['close']; });
    $set("SELECT p.security_id, p.close FROM price_daily p
          JOIN (SELECT w.security_id, MIN(x.trade_date) AS t FROM watchlist_item w
                JOIN price_daily x ON x.security_id = w.security_id AND x.trade_date >= w.added_on
                WHERE w.watchlist_id = ? AND w.removed_on IS NULL GROUP BY w.security_id) m
            ON m.security_id = p.security_id AND m.t = p.trade_date", [$wid],
        function (&$o, $x) { $o['added_close'] = (float)$x['close']; });
    $b252 = sessions_back($d, 252) ?? '1900-01-01';
    $set("SELECT security_id, MAX(high) AS hi FROM price_daily WHERE security_id IN ($ids) AND trade_date > ? AND trade_date <= ? GROUP BY security_id",
        [$b252, $d], function (&$o, $x) { $o['hi52'] = (float)$x['hi']; });
    // weekly / monthly bar holding d
    $set("SELECT p.security_id, p.close, i.sma50, i.rsi14 FROM price_weekly p LEFT JOIN indicator_weekly i USING (security_id, week_start)
          WHERE p.security_id IN ($ids) AND p.week_start = ? - INTERVAL WEEKDAY(?) DAY", [$d, $d],
        function (&$o, $x) { $o['w'] = $x; });
    $set("SELECT p.security_id, p.close, i.sma50, i.rsi14 FROM price_monthly p LEFT JOIN indicator_monthly i USING (security_id, month_start)
          WHERE p.security_id IN ($ids) AND p.month_start = DATE_FORMAT(?, '%Y-%m-01')", [$d],
        function (&$o, $x) { $o['m'] = $x; });
    // scan hits over the last 5 scanned days up to d
    if (has_table('scan_run')) {
        $days = array_column(q('SELECT scan_date FROM scan_run WHERE scan_date <= ? ORDER BY scan_date DESC LIMIT 5', [$d]), 'scan_date');
        if ($days) {
            $set("SELECT r.security_id, r.scan_date, d.priority, d.name FROM scan_result r JOIN scan_definition d USING (scan_code)
                  WHERE r.security_id IN ($ids) AND r.scan_date >= ? AND r.scan_date <= ? ORDER BY d.priority, r.scan_date DESC",
                [end($days), $d], function (&$o, $x) { $o['scans'][(int)$x['priority']][] = $x['scan_date'] . ': ' . $x['name']; });
        }
    }
    foreach ($out as &$o) {
        $c = $o['close'];
        foreach (['c1d', 'c1m', 'c3m', 'c1y'] as $k) $o[$k] = ($c && !empty($o[$k . '_base'])) ? ($c / $o[$k . '_base'] - 1) * 100 : null;
        $o['since_listing'] = ($c && !empty($o['first_close'])) ? ($c / $o['first_close'] - 1) * 100 : null;
        $o['since_added'] = ($c && !empty($o['added_close'])) ? ($c / $o['added_close'] - 1) * 100 : null;
        $o['from_hi'] = ($c && !empty($o['hi52'])) ? ($c / $o['hi52'] - 1) * 100 : null;
        $o['trend'] = [
            'D' => $o['sma50_d'] ?? null ? $c > (float)$o['sma50_d'] : null,
            'W' => isset($o['w']['sma50']) ? (float)$o['w']['close'] > (float)$o['w']['sma50'] : null,
            'M' => isset($o['m']['sma50']) ? (float)$o['m']['close'] > (float)$o['m']['sma50'] : null,
        ];
    }
    unset($o);
    return $out;
}

$rows = $wl ? watch_rows((int)$wl['watchlist_id'], $d) : [];
$isIpo = $wl && $wl['kind'] === 'IPO';
$sinceKey = $isIpo ? 'since_listing' : 'since_added';
$o = array_key_exists($_GET['o'] ?? '', SORTS) ? $_GET['o'] : ($isIpo ? 'since' : 'c1m');
$val = fn(array $r) => match ($o) {
    'sym' => $r['symbol'], 'since' => $r[$sinceKey], 'c1d' => $r['c1d'], 'c1m' => $r['c1m'], 'c3m' => $r['c3m'],
    'c1y' => $r['c1y'], 'hi' => $r['from_hi'], 'added' => $r['added_on'], 'listed' => $r['listing_date'] ?? $r['first_day'] ?? '',
};
usort($rows, function ($a, $b) use ($val, $o) {
    $x = $val($a); $y = $val($b);
    if ($x === null && $y === null) return strcmp($a['symbol'], $b['symbol']);
    if ($x === null) return 1;
    if ($y === null) return -1;
    return $o === 'sym' ? strcmp($x, $y) : ($y <=> $x);
});
$waiting = array_filter($rows, fn($r) => $r['close'] === null);
$priced = count($rows) - count($waiting);
$up = count(array_filter($rows, fn($r) => ($r['c1d'] ?? 0) > 0));
$down = count(array_filter($rows, fn($r) => ($r['c1d'] ?? 0) < 0));
$aboveM = count(array_filter($rows, fn($r) => $r['trend']['M'] === true));
$link = fn(array $over) => 'watch.php' . url(array_merge(['w' => $wl['code'] ?? null, 'd' => $keep['d'], 'o' => $_GET['o'] ?? null], $over));
$here = $link([]);
$manuals = array_filter($lists, fn($l) => $l['kind'] === 'MANUAL');

function rule_text(array $wl): string
{
    if ($wl['kind'] === 'IPO') {
        $since = date('j M Y', strtotime('-' . (int)$wl['ipo_years'] . ' years'));
        return 'Every stock listed on NSE since ' . $since . ($wl['ipo_sme'] ? ', main board and SME' : ', main board')
            . '. Recalculated by market master' . ($wl['refreshed_at'] ? ', last on ' . date('j M Y H:i', strtotime($wl['refreshed_at'])) : '')
            . '; stocks older than ' . (int)$wl['ipo_years'] . ' years leave the list.';
    }
    if ($wl['code'] === 'SEARCHED') return 'Stocks you looked up with the search box that were not tracked yet.';
    return 'Your list: add stocks below, remove them with ×.';
}
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= $wl ? h($wl['name']) . ' | ' : '' ?>Watchlists | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./<?= url($keep) ?>">rcstock market</a>
  <?= main_nav('watch', $keep) ?>
</header>
<main class="wrap watch">
  <?= flash() ?>
  <nav class="wl-tabs" aria-label="Watchlists">
    <?php foreach ($lists as $l): ?>
      <a href="watch.php<?= url(['w' => $l['code'], 'd' => $keep['d']]) ?>"<?= $wl && $l['code'] === $wl['code'] ? ' aria-current="page"' : '' ?>>
        <?= h($l['name']) ?><span class="ct"><?= (int)$l['members'] ?></span><?php if ($l['kind'] === 'IPO'): ?><span class="kind">auto</span><?php endif; ?></a>
    <?php endforeach; ?>
    <details class="new">
      <summary>New list</summary>
      <form method="post" action="act.php" class="newform">
        <input type="hidden" name="act" value="create">
        <fieldset>
          <legend>Kind</legend>
          <label><input type="radio" name="kind" value="MANUAL" checked> Stocks I pick</label>
          <label><input type="radio" name="kind" value="IPO"> IPOs listed in the last <input type="number" name="years" value="3" min="1" max="15" aria-label="years"> years</label>
          <label class="sub-opt"><input type="checkbox" name="sme" value="1"> include NSE SME listings</label>
        </fieldset>
        <label>Name <input type="text" name="name" maxlength="80" placeholder="e.g. Multibagger ideas"></label>
        <button type="submit" class="btn primary">Create</button>
      </form>
    </details>
  </nav>

  <?php if (!$wl): ?>
    <section class="intro">
      <h1>No watchlists yet</h1>
      <p>Stocks in a watchlist become part of the universe: <code>market all</code> loads their prices, builds bars and indicators and runs the scans on them, and every page can show them.</p>
      <ul>
        <li>Create a list of your own with <b>New list</b>, or an automatic one of recent IPOs.</li>
        <li>Search any NSE or BSE stock in the box at the top. One that isn't tracked yet goes into <b>My searches</b>.</li>
        <li>From the command line: <code>market watch ipo --years 3</code> or <code>market watch add IDEAS TCS,INFY</code>.</li>
      </ul>
    </section>
  <?php else: ?>
  <section class="wl-head">
    <div>
      <h1><?= h($wl['name']) ?></h1>
      <p class="rule"><?= h(rule_text($wl)) ?></p>
      <p class="facts">
        <span><b><?= count($rows) ?></b> stocks</span>
        <?php if ($priced): ?><span><b class="up"><?= $up ?></b> up, <b class="down"><?= $down ?></b> down on <?= h(nice_date($d, 'j M')) ?></span>
          <span><b><?= $aboveM ?></b> above the monthly 50 SMA</span><?php endif; ?>
        <?php if ($waiting): ?><span class="wait"><b><?= count($waiting) ?></b> waiting for prices</span><?php endif; ?>
        <span><a href="./<?= url(['u' => 'wl:' . $wl['code'], 'd' => $keep['d']]) ?>">Gainers and losers</a> · <a href="scans.php<?= url(['u' => 'wl:' . $wl['code'], 'd' => $keep['d']]) ?>">Scans</a> for this list</span>
      </p>
    </div>
    <div class="wl-tools">
      <?php if ($wl['kind'] === 'MANUAL'): ?>
        <form method="post" action="act.php" class="addform">
          <input type="hidden" name="act" value="add"><input type="hidden" name="w" value="<?= h($wl['code']) ?>"><input type="hidden" name="back" value="<?= h($here) ?>">
          <label for="add-syms">Add stocks</label>
          <div class="row"><input id="add-syms" type="text" name="symbols" placeholder="TCS, INFY, BSE:WPIL, 543210" required autocomplete="off">
          <button type="submit" class="btn primary">Add</button></div>
          <p class="hint">NSE symbols, BSE scrip ids (BSE:XYZ) or BSE scrip codes, separated by commas.</p>
        </form>
      <?php else: ?>
        <form method="post" action="act.php"><input type="hidden" name="act" value="refresh"><input type="hidden" name="w" value="<?= h($wl['code']) ?>">
          <button type="submit" class="btn">Recalculate now</button></form>
      <?php endif; ?>
      <details class="danger">
        <summary>Delete list</summary>
        <form method="post" action="act.php"><input type="hidden" name="act" value="drop"><input type="hidden" name="w" value="<?= h($wl['code']) ?>">
          <p>Removes the list. Stocks stay in the database but stop updating unless an index or another list holds them.</p>
          <button type="submit" class="btn warn">Delete <?= h($wl['name']) ?></button></form>
      </details>
    </div>
  </section>

  <?php if (!$rows): ?>
    <p class="empty"><?= $isIpo ? 'No stocks yet. Run market master to load NSE listing dates, then Recalculate.' : 'No stocks in this list yet. Add some above, or search for a stock at the top of the page.' ?></p>
  <?php else: ?>
  <div class="scroll">
  <table class="wl">
    <thead><tr>
      <?php
      $th = function (string $k, string $label, string $cls = '', string $title = '') use ($o, $link) {
          $on = $o === $k;
          echo '<th scope="col" class="' . $cls . '"' . ($title ? ' title="' . h($title) . '"' : '') . ($on ? ' aria-sort="' . ($k === 'sym' ? 'ascending' : 'descending') . '"' : '') . '>'
              . '<a href="' . h($link(['o' => $k])) . '">' . h($label) . ($on ? ' <span aria-hidden="true">' . ($k === 'sym' ? '↑' : '↓') . '</span>' : '') . '</a></th>';
      };
      $th('sym', 'Stock');
      $isIpo ? $th('listed', 'Listed', '', 'Date of listing on NSE') : $th('added', 'Added');
      echo '<th scope="col" class="n">Close</th>';
      $th('c1d', '1D', 'n'); $th('c1m', '1M', 'n'); $th('c3m', '3M', 'n'); $th('c1y', '1Y', 'n');
      $th('since', $isIpo ? 'Since listing' : 'Since added', 'n', $isIpo ? 'Close now vs the close on the first trading day' : 'Close now vs the close on the day it was added');
      $th('hi', 'From 52w high', 'n', 'Distance from the highest high of the last 252 sessions');
      ?>
      <th scope="col" class="n" title="RSI 14: daily / weekly / monthly">RSI D·W·M</th>
      <th scope="col" title="Close above the 50 SMA on the daily, weekly and monthly bar">Above 50 SMA</th>
      <th scope="col" title="Scan hits over the last 5 scanned days">Scans</th>
      <?php if ($wl['kind'] === 'MANUAL'): ?><th scope="col"><span class="sr-only">Remove</span></th><?php endif; ?>
    </tr></thead>
    <tbody>
    <?php foreach ($rows as $r): $stock = stock_url($r['symbol'], $r['exchange'], ['d' => $keep['d']]); ?>
      <tr<?= $r['close'] === null ? ' class="waiting"' : '' ?>>
        <td class="sym"><a href="<?= h($stock) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], $d, $r['name'], $r['close'] !== null, $r['exchange']) ?>
          <?php if ($r['exchange'] === 'BSE'): ?><span class="exb" title="Only listed on BSE">BSE</span><?php endif; ?>
          <?php if ($r['board'] === 'SME'): ?><span class="exb" title="NSE SME (Emerge)">SME</span><?php endif; ?>
          <span class="ind"><?= h($r['name']) ?><?= $r['industry'] ? ', ' . h($r['industry']) : '' ?></span>
          <?php if (!empty($r['note'])): ?><span class="rmk" title="<?= h($r['note']) ?>"><?= h($r['note']) ?></span><?php endif; ?></td>
        <td class="dt"><?= h(nice_date($isIpo ? ($r['listing_date'] ?? $r['first_day'] ?? null) : $r['added_on'], 'j M y')) ?></td>
        <?php if ($r['close'] === null): ?>
          <td class="n wait" colspan="10"><?= $r['last_date'] ? 'No prices on or before this date' : 'Waiting for prices: run market all or market watch load' ?></td>
        <?php else: ?>
          <td class="n"><?= num($r['close']) ?><?php if ($r['on'] !== $d): ?><span class="sub"><?= h(nice_date($r['on'], 'j M')) ?></span><?php endif; ?></td>
          <?php foreach (['c1d', 'c1m', 'c3m', 'c1y'] as $k): ?><td class="n <?= tone($r[$k]) ?>"><?= pct($r[$k], 1) ?></td><?php endforeach; ?>
          <td class="n strong <?= tone($r[$sinceKey]) ?>"><?= pct($r[$sinceKey], 1) ?></td>
          <td class="n <?= $r['from_hi'] !== null && $r['from_hi'] > -3 ? 'near' : '' ?>"><?= $r['from_hi'] === null ? '–' : ($r['from_hi'] > -0.05 ? 'at high' : pct($r['from_hi'], 1)) ?></td>
          <td class="n rsi"><?php foreach ([$r['rsi_d'] ?? null, $r['w']['rsi14'] ?? null, $r['m']['rsi14'] ?? null] as $i => $v): ?><?= $i ? '<span class="sep">·</span>' : '' ?><span class="<?= $v !== null && (float)$v >= 60 ? 'hi' : '' ?>"><?= num($v, 0) ?></span><?php endforeach; ?></td>
          <td class="trend"><?php foreach ($r['trend'] as $tf => $v): ?><span class="tdot <?= $v === null ? 'na' : ($v ? 'yes' : 'no') ?>" title="<?= ['D' => 'Daily', 'W' => 'Weekly', 'M' => 'Monthly'][$tf] ?>: <?= $v === null ? 'not enough history' : ($v ? 'above' : 'below') . ' the 50 SMA' ?>"><?= $tf ?></span><?php endforeach; ?></td>
          <td class="sc"><?php foreach ($r['scans'] ?? [] as $p => $hits): ?><a class="pchip" href="scans.php<?= url(['u' => 'wl:' . $wl['code'], 'd' => $keep['d']]) ?>#p<?= $p ?>" title="<?= h(implode("\n", $hits)) ?>"><?= $p ?></a><?php endforeach; ?></td>
        <?php endif; ?>
        <?php if ($wl['kind'] === 'MANUAL'): ?>
          <td class="rm"><form method="post" action="act.php"><input type="hidden" name="act" value="remove"><input type="hidden" name="w" value="<?= h($wl['code']) ?>">
            <input type="hidden" name="sid" value="<?= (int)$r['security_id'] ?>"><input type="hidden" name="back" value="<?= h($here) ?>">
            <button type="submit" class="ico" title="Remove <?= h($r['symbol']) ?> from this list" aria-label="Remove <?= h($r['symbol']) ?>">×</button></form></td>
        <?php endif; ?>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table>
  </div>
  <?php endif; ?>
  <?php endif; ?>
</main>
<footer class="wrap foot">
  Measured at the close on <?= h(nice_date($d)) ?><?= $keep['d'] ? ' (<a href="' . h(url(['w' => $wl['code'] ?? null])) . '">back to latest</a>)' : '' ?>.
  <?= $isIpo ? 'Since listing compares with the first stored close, which is the listing day for stocks listed within the 8 years of history.' : 'Since added compares with the close on the day the stock joined the list.' ?>
  Weekly and monthly values are for the bar that holds this day.
</footer>
<?= page_scripts() ?>
</body>
</html>
