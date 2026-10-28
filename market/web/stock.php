<?php
declare(strict_types=1);
require __DIR__ . '/lib.php';
require __DIR__ . '/journal_lib.php';

$sym = strtoupper(trim($_GET['s'] ?? ''));
$exReq = ($_GET['ex'] ?? '') === 'BSE' ? 'BSE' : null;
$sec = find_security($sym, $exReq);
if (!$sec) {
    $lst = has_table('listing') && $sym !== ''
        ? (q("SELECT * FROM listing WHERE symbol = ? AND (exchange = 'NSE' OR on_nse = 0) ORDER BY exchange = ? DESC LIMIT 1", [$sym, $exReq ?? 'NSE'])[0] ?? null)
        : null;
    if (!$lst) fail_page('Stock not found', 'No NSE or BSE stock with symbol <code>' . h($sym) . '</code>. <a href="search.php' . h(url(['q' => $sym])) . '">Search for it</a> or go <a href="./">back to the dashboard</a>.', 404);
    fail_page($lst['symbol'] . ' is not tracked yet',
        h($lst['name']) . ' (' . h($lst['exchange']) . ($lst['board'] === 'SME' ? ' SME' : '') . ($lst['listing_date'] ? ', listed ' . h(nice_date($lst['listing_date'], 'j M Y')) : '') . ').'
        . '<form method="post" action="act.php" class="trackform"><input type="hidden" name="act" value="track">'
        . '<input type="hidden" name="ex" value="' . h($lst['exchange']) . '"><input type="hidden" name="sym" value="' . h($lst['symbol']) . '">'
        . '<button type="submit" class="btn primary">Track ' . h($lst['symbol']) . '</button></form>'
        . 'Tracking adds it to My searches, so <code>market all</code> loads its prices and includes it in the scans.', 200);
}
$sid = (int)$sec['security_id'];
$ex = $sec['exchange'];
$tracked = (bool)q1('SELECT 1 FROM v_universe WHERE security_id = ?', [$sid]);
$hasWatch = has_table('watchlist');
$myLists = $hasWatch ? q("SELECT l.code, l.name, l.kind, w.added_on, w.note FROM watchlist_item w JOIN watchlist l USING (watchlist_id)
                          WHERE w.security_id = ? AND w.removed_on IS NULL AND l.active = 1 ORDER BY l.name", [$sid]) : [];
$manualLists = array_filter(watchlists(), fn($l) => $l['kind'] === 'MANUAL' && !in_array($l['code'], array_column($myLists, 'code'), true));
$listing = has_table('listing') ? (q('SELECT * FROM listing WHERE exchange = ? AND symbol = ?', [$ex, $sec['symbol']])[0] ?? null) : null;
$pricedAny = has_prices($sid);
$firstPrice = $pricedAny ? q1('SELECT MIN(trade_date) FROM price_daily WHERE security_id = ?', [$sid]) : null;
// prices long before the listing date = traded elsewhere first (e.g. NSE SME, then migrated to the main board)
$earlier = $firstPrice && !empty($listing['listing_date']) && $firstPrice < date('Y-m-d', strtotime($listing['listing_date'] . ' -30 days'));
$self = stock_url($sec['symbol'], $ex, ['d' => ($_GET['d'] ?? '') ?: null]);
$hasJournal = journal_ready();
if ($hasJournal) journal_settle();
$notes = $hasJournal ? stock_notes($sid) : [];
$myTrades = $hasJournal ? journal_trades(null, $sid) : [];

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
    // last close on or before the base day (thinly traded stocks don't trade every session)
    $bc = $bd ? q1('SELECT close FROM price_daily WHERE security_id = ? AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1', [$sid, $bd]) : null;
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
$hasScans = (int)q1("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'scan_result'");
$scanHits = $hasScans ? q("SELECT r.scan_date, d.priority, d.name FROM scan_result r JOIN scan_definition d USING (scan_code)
                          WHERE r.security_id = ? AND r.scan_date <= ? AND r.scan_date >= ?
                          ORDER BY r.scan_date DESC, d.sort_order", [$sid, $d, sessions_back($d, 30) ?? $d]) : [];
$member = q("SELECT i.code, i.name FROM index_membership m JOIN index_master i USING (index_id)
             WHERE m.security_id = ? AND m.valid_to IS NULL AND i.active = 1 ORDER BY i.category, i.name", [$sid]);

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
  <?= main_nav('', $back) ?>
</header>
<main class="wrap stock">
  <?= flash() ?>
  <?php if (!$tracked): ?>
    <div class="note-box">
      <p><b><?= h($sec['symbol']) ?> is not in the universe any more</b>, so its prices are not updated. Track it to bring it back.</p>
      <form method="post" action="act.php"><input type="hidden" name="act" value="track"><input type="hidden" name="ex" value="<?= h($ex) ?>">
        <input type="hidden" name="sym" value="<?= h($sec['symbol']) ?>"><button type="submit" class="btn primary">Track <?= h($sec['symbol']) ?></button></form>
    </div>
  <?php elseif (!$pricedAny && empty($_GET['msg'])): ?>
    <div class="note-box"><p><b>Waiting for prices.</b> <?= h(LOAD_HINT) ?></p></div>
  <?php endif; ?>
  <section class="head">
    <h1><?= h($sec['symbol']) ?><?= sym_actions($sec['symbol'], $d, $sec['name'], false) ?></h1>
    <p class="nm"><?= h($sec['name']) ?><?= $sec['industry'] ? ', ' . h($sec['industry']) : '' ?>
      <span class="exch"><?= h($ex) ?><?= ($listing['board'] ?? '') === 'SME' ? ' SME' : '' ?><?= $ex === 'BSE' ? ' only' : '' ?><?= !empty($listing['listing_date']) ? ($earlier ? ', main board since ' : ', listed ') . h(nice_date($listing['listing_date'], 'j M Y')) : '' ?><?= $earlier ? '; prices from ' . h(nice_date($firstPrice, 'M Y')) . ' (traded before that, e.g. on NSE SME)' : '' ?></span>
      <?php if ($sec['sec_type'] === 'EQ'): ?><a class="ext" href="<?= h(screener_url($sec['symbol'], $ex)) ?>" target="_blank" rel="noopener" title="Fundamentals on screener.in (opens a new tab)">Screener ↗</a><?php endif; ?>
      <?php if ($pricedAny): ?><a class="ext" href="reports.php<?= h(url(['r' => 'sma50', 'sym' => $sec['symbol'], 'ex' => $ex === 'BSE' ? 'BSE' : null])) ?>" title="Every 50 SMA cross trade for this stock">50 SMA trades</a><?php endif; ?></p>
    <?php if (!$pricedAny): ?>
      <p class="empty">No prices loaded yet.</p>
    <?php elseif ($today): ?>
      <p class="px"><span class="lv"><?= num($today['close']) ?></span> close on <?= h(nice_date($d)) ?></p>
    <?php else: ?>
      <p class="empty">No prices for this stock on or before <?= h(nice_date($d)) ?>.</p>
    <?php endif; ?>
    <?php if ($pricedAny): ?><dl class="periods">
      <?php foreach ($changes as $k => $c): ?><div><dt><?= PERIOD_NAMES[$k] ?></dt><dd class="<?= tone($c) ?>"><?= pct($c) ?></dd></div><?php endforeach; ?>
    </dl><?php endif; ?>
    <?php if ($hasJournal): ?>
    <details class="tradebox"<?= isset($_GET['trade']) ? ' open' : '' ?>>
      <summary class="btn primary">Trade</summary>
      <div class="pop"><h3>Buy <?= h($sec['symbol']) ?></h3><?= journal_trade_form($sec, $self . '#h-trades') ?></div>
    </details>
    <?php endif; ?>
  </section>

  <?php if ($pricedAny): ?>
  <section class="chart-wrap" aria-label="Price chart">
    <?= chart_view('data-inline data-sym="' . h($sec['symbol']) . '" data-d="' . h($d) . '"' . ($ex === 'BSE' ? ' data-ex="BSE"' : '')) ?>
  </section>
  <?php endif; ?>

  <?php if ($hasJournal): ?>
  <div class="pair notes-trades">
    <section aria-labelledby="h-notes">
      <h2 id="h-notes">Notes</h2>
      <form method="post" action="act.php" class="noteform">
        <input type="hidden" name="act" value="note_add"><input type="hidden" name="sid" value="<?= $sid ?>"><input type="hidden" name="back" value="<?= h($self) ?>#h-notes">
        <label class="sr-only" for="note-new">New note</label>
        <textarea id="note-new" name="note" rows="3" required placeholder="Your view on <?= h($sec['symbol']) ?>: thesis, levels, results, news, what to watch..."></textarea>
        <button type="submit" class="btn primary">Add note</button>
      </form>
      <?php if (!$notes): ?><p class="empty">No notes yet.</p><?php else: ?>
      <ul class="notes">
        <?php foreach ($notes as $n): ?>
          <li>
            <div class="nhead"><time datetime="<?= h($n['created_at']) ?>"><?= h(date('j M Y, H:i', strtotime($n['created_at']))) ?></time>
              <?= $n['updated_at'] ? '<span class="sub">edited ' . h(date('j M', strtotime($n['updated_at']))) . '</span>' : '' ?></div>
            <div class="ntext"><?= nl2br(h($n['note'])) ?></div>
            <details class="nedit"><summary>Edit</summary>
              <form method="post" action="act.php" class="noteform">
                <input type="hidden" name="act" value="note_edit"><input type="hidden" name="nid" value="<?= (int)$n['note_id'] ?>"><input type="hidden" name="back" value="<?= h($self) ?>#h-notes">
                <textarea name="note" rows="4" required><?= h($n['note']) ?></textarea>
                <button type="submit" class="btn">Save</button>
              </form>
              <form method="post" action="act.php">
                <input type="hidden" name="act" value="note_delete"><input type="hidden" name="nid" value="<?= (int)$n['note_id'] ?>"><input type="hidden" name="back" value="<?= h($self) ?>#h-notes">
                <button type="submit" class="btn warn">Delete note</button>
              </form>
            </details>
          </li>
        <?php endforeach; ?>
      </ul>
      <?php endif; ?>
    </section>
    <section aria-labelledby="h-trades">
      <h2 id="h-trades">My trades in <?= h($sec['symbol']) ?></h2>
      <?php if (!$myTrades): ?><p class="empty">None yet. Use the <b>Trade</b> button above.</p><?php else: ?>
      <ul class="mytrades">
        <?php foreach ($myTrades as $t): ?>
          <li class="st-<?= strtolower(h($t['status'])) ?>">
            <span class="badge"><?= h(ucfirst(strtolower($t['status']))) ?></span>
            <span><?= $t['status'] === 'PLANNED' ? 'Buy ' . money($t['amount']) . ' at the open of ' . h(nice_date($t['entry_date'], 'j M y'))
                : number_format((int)$t['qty']) . ' @ ' . num($t['entry_price']) . ' on ' . h(nice_date($t['entry_date'], 'j M y'))
                  . ($t['status'] === 'CLOSED' ? ', sold @ ' . num($t['exit_price']) . ' on ' . h(nice_date($t['exit_date'], 'j M y')) : '') ?></span>
            <?php if ($t['pnl'] !== null): ?><span class="<?= tone($t['pnl']) ?> strong"><?= signed_money($t['pnl']) ?> (<?= pct($t['pnl_pct'], 1) ?>)</span><?php endif; ?>
            <?php if ($t['status'] === 'OPEN'): ?><span class="sub">SL <?= num($t['stop_loss']) ?> · target <?= num($t['target']) ?><?= $t['sl_hit'] ? ' · <b class="down">stop loss hit</b>' : '' ?><?= $t['tgt_hit'] ? ' · <b class="up">target hit</b>' : '' ?></span><?php endif; ?>
          </li>
        <?php endforeach; ?>
      </ul>
      <p><a href="journal.php">Manage in the journal</a></p>
      <?php endif; ?>
    </section>
  </div>
  <?php endif; ?>

  <?php if ($pricedAny): ?>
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

  <?php endif; ?>
  <div class="pair">
    <?php if ($pricedAny): ?>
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
    <section aria-labelledby="h-scan">
      <h2 id="h-scan">Scan hits, last 30 sessions</h2>
      <?php if (!$scanHits): ?><p class="empty"><?= $hasScans ? 'No scan matched this stock in the last 30 scanned sessions.' : 'No scans stored yet. Run market scans.' ?></p><?php else: ?>
      <ul class="hits">
        <?php $byDay = []; foreach ($scanHits as $hit) $byDay[$hit['scan_date']][] = $hit;
        foreach ($byDay as $day => $hits): ?>
          <li><time datetime="<?= h($day) ?>"><?= h(nice_date($day, 'D j M')) ?></time>
            <span><?php foreach ($hits as $hit): ?><a class="hit" href="scans.php<?= url(['d' => $day, 'u' => $back['u']]) ?>#p<?= (int)$hit['priority'] ?>"><span class="pchip"><?= (int)$hit['priority'] ?></span><?= h($hit['name']) ?></a><?php endforeach; ?></span></li>
        <?php endforeach; ?>
      </ul>
      <?php endif; ?>
    </section>
    <?php endif; ?>
    <section aria-labelledby="h-mem">
      <h2 id="h-mem">Member of</h2>
      <?php if (!$member): ?><p class="empty">Not in any tracked index today.</p><?php else: ?>
      <ul class="tags">
        <?php foreach ($member as $m): ?><li><a href="./<?= url(['d' => $back['d'], 'p' => $back['p'], 'u' => $m['code']]) ?>"><?= h($m['name']) ?></a></li><?php endforeach; ?>
      </ul>
      <?php endif; ?>
      <?php if ($hasWatch): ?>
      <h2 id="h-wl" class="h-wl">Watchlists</h2>
      <?php if ($myLists): ?>
      <ul class="wl-mem">
        <?php foreach ($myLists as $l): ?>
          <li>
            <div class="wl-row"><a class="wl-name" href="watch.php<?= url(['w' => $l['code']]) ?>"><?= h($l['name']) ?></a>
              <span class="sub">since <?= h(nice_date($l['added_on'], 'j M y')) ?><?= $l['kind'] === 'IPO' ? ', automatic' : '' ?></span>
              <?php if ($l['kind'] === 'MANUAL'): ?><form method="post" action="act.php" class="rm">
                <input type="hidden" name="act" value="remove"><input type="hidden" name="w" value="<?= h($l['code']) ?>"><input type="hidden" name="sid" value="<?= $sid ?>"><input type="hidden" name="back" value="<?= h($self) ?>#h-wl">
                <button type="submit" class="x" title="Remove from <?= h($l['name']) ?>" aria-label="Remove from <?= h($l['name']) ?>">×</button></form><?php endif; ?></div>
            <?php if ($l['note']): ?><p class="rmk"><?= nl2br(h($l['note'])) ?></p><?php endif; ?>
            <details class="nedit"><summary><?= $l['note'] ? 'Edit remark' : 'Add remark' ?></summary>
              <form method="post" action="act.php" class="noteform">
                <input type="hidden" name="act" value="wl_note"><input type="hidden" name="w" value="<?= h($l['code']) ?>"><input type="hidden" name="sid" value="<?= $sid ?>"><input type="hidden" name="back" value="<?= h($self) ?>#h-wl">
                <textarea name="note" rows="2" maxlength="255" placeholder="Why it is on this list"><?= h($l['note'] ?? '') ?></textarea>
                <button type="submit" class="btn">Save remark</button>
              </form>
            </details>
          </li>
        <?php endforeach; ?>
      </ul>
      <?php else: ?><p class="empty">In no watchlist.</p><?php endif; ?>
      <form method="post" action="act.php" class="addto-form" data-newlist>
        <input type="hidden" name="act" value="add"><input type="hidden" name="symbols" value="<?= h($ex . ':' . $sec['symbol']) ?>"><input type="hidden" name="back" value="<?= h($self) ?>#h-wl">
        <label>Add to watchlist
          <select name="w">
            <?php foreach ($manualLists as $l): ?><option value="<?= h($l['code']) ?>"><?= h($l['name']) ?></option><?php endforeach; ?>
            <option value="__new"<?= $manualLists ? '' : ' selected' ?>>+ New watchlist…</option>
          </select></label>
        <label class="newname">New watchlist name <input type="text" name="new_name" maxlength="80" placeholder="e.g. Breakout candidates"></label>
        <label>Remark <textarea name="note" rows="2" maxlength="255" placeholder="Why I am adding <?= h($sec['symbol']) ?>"></textarea></label>
        <button type="submit" class="btn primary">Add</button>
      </form>
      <?php endif; ?>
    </section>
  </div>
</main>
<footer class="wrap foot">Weekly and monthly rows show the bar that contains the snapshot day; for past dates that bar includes the rest of its week or month.</footer>
<?= page_scripts() ?>
</body>
</html>
