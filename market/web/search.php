<?php
// Stock search over the tracked universe and every NSE / BSE listed stock.
//   search.php?q=..&json=1  suggestions for the search box
//   search.php?q=..         results page; an exact symbol that isn't tracked yet is added to "My searches"
declare(strict_types=1);
require __DIR__ . '/lib.php';

$q = trim((string)($_GET['q'] ?? ''));
$rows = mb_strlen($q) >= 1 ? search_stocks($q, isset($_GET['json']) ? 10 : 60) : [];

if (isset($_GET['json'])) {
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode(array_map(fn($r) => [
        'sym' => $r['symbol'], 'ex' => $r['exchange'], 'name' => $r['name'], 'industry' => $r['industry'],
        'tracked' => $r['tracked'], 'board' => $r['board'], 'listed' => $r['listing_date'],
        'href' => $r['tracked'] ? stock_url($r['symbol'], $r['exchange']) : null,
    ], $rows), JSON_UNESCAPED_UNICODE);
    exit;
}

// Enter on an exact symbol: open it (tracked) or start tracking it (not tracked yet)
$up = strtoupper($q);
$exact = array_values(array_filter($rows, fn($r) => strtoupper($r['symbol']) === $up || ($r['scrip_code'] ?? null) === $up));
if (count($exact) >= 1 && ($exact[0]['tracked'] || count($exact) === 1)) {
    $r = $exact[0];
    if ($r['tracked']) {
        header('Location: ' . stock_url($r['symbol'], $r['exchange']), true, 303);
        exit;
    }
    if (has_table('watchlist') && ($hit = resolve_stock($r['exchange'] . ':' . $r['symbol']))) {
        [$sid, $label] = $hit;
        $new = wl_put(searched_list_id(), $sid, 'search');
        [$ex, $sym] = explode(':', $label, 2);
        $msg = $new ? "$sym added to My searches, so it is now part of the universe." . (has_prices($sid) ? '' : ' ' . LOAD_HINT) : null;
        header('Location: ' . stock_url($sym, $ex, ['msg' => $msg]), true, 303);
        exit;
    }
}
$hasListing = has_table('listing') && q1('SELECT 1 FROM listing LIMIT 1');
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= $q !== '' ? 'Search: ' . h($q) : 'Search' ?> | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./">rcstock market</a>
  <?= main_nav('') ?>
</header>
<main class="wrap results">
  <h1><?= $q === '' ? 'Search stocks' : 'Stocks matching “' . h($q) . '”' ?></h1>
  <?= flash() ?>
  <?php if (!$hasListing): ?>
    <p class="note">Only stocks already tracked can be found. Run <code>market master</code> once to load every NSE, NSE SME and BSE stock, then any of them can be searched and added.</p>
  <?php endif; ?>
  <?php if ($q !== '' && !$rows): ?>
    <p class="empty">Nothing on NSE or BSE matches “<?= h($q) ?>”. Try part of the company name or the BSE scrip code.</p>
  <?php elseif ($rows): ?>
  <div class="scroll">
  <table class="res">
    <thead><tr><th scope="col">Stock</th><th scope="col">Company</th><th scope="col">Exchange</th><th scope="col">Listed on NSE</th><th scope="col"></th></tr></thead>
    <tbody>
    <?php foreach ($rows as $r): ?>
      <tr>
        <td class="sym"><?php if ($r['tracked']): ?><a href="<?= h(stock_url($r['symbol'], $r['exchange'])) ?>"><?= h($r['symbol']) ?></a><?= sym_actions($r['symbol'], null, $r['name']) ?><?php else: ?><b><?= h($r['symbol']) ?></b><?= sym_actions($r['symbol'], null, null, false) ?><?php endif; ?></td>
        <td><?= h($r['name']) ?><?php if ($r['industry']): ?><span class="ind"><?= h($r['industry']) ?></span><?php endif; ?></td>
        <td><?= h($r['exchange']) ?><?= $r['board'] === 'SME' ? ' SME' : '' ?><?= $r['exchange'] === 'BSE' ? '<span class="ind">not on NSE</span>' : '' ?></td>
        <td><?= $r['listing_date'] ? h(nice_date($r['listing_date'], 'j M Y')) : '' ?></td>
        <td class="act">
          <?php if ($r['tracked']): ?><span class="tracked">Tracked</span>
          <?php else: ?>
            <form method="post" action="act.php"><input type="hidden" name="act" value="track">
              <input type="hidden" name="ex" value="<?= h($r['exchange']) ?>"><input type="hidden" name="sym" value="<?= h($r['symbol']) ?>">
              <button type="submit" class="btn">Track</button></form>
          <?php endif; ?>
        </td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table>
  </div>
  <p class="note">Track adds a stock to <a href="watch.php<?= url(['w' => 'SEARCHED']) ?>">My searches</a>, which makes it part of the universe: <code>market all</code> loads its prices, builds its bars and indicators and includes it in the scans.</p>
  <?php endif; ?>
</main>
<?= page_scripts() ?>
</body>
</html>
