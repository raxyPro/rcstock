<?php
// Mutual funds: the AMFI fund list, NAV status of funds you hold, NAV or scheme by hand.
declare(strict_types=1);
require __DIR__ . '/lib.php';
folio_ready();

$count = (int)q1('SELECT COUNT(*) FROM folio_mf_scheme');
$loaded = q1('SELECT MAX(last_seen) FROM folio_mf_scheme');
$held = q("SELECT h.scheme_code, COALESCE(m.name, CONCAT('Scheme ', h.scheme_code)) AS name, m.amc, m.category,
                  COUNT(*) AS lots, MIN(h.buy_date) AS first_buy, COUNT(DISTINCT h.portfolio_id) AS pfs,
                  (SELECT MAX(nav_date) FROM folio_mf_nav n WHERE n.scheme_code = h.scheme_code) AS last_nav_date,
                  (SELECT nav FROM folio_mf_nav n WHERE n.scheme_code = h.scheme_code ORDER BY nav_date DESC LIMIT 1) AS last_nav,
                  (SELECT MIN(nav_date) FROM folio_mf_nav n WHERE n.scheme_code = h.scheme_code) AS first_nav_date,
                  (SELECT COUNT(*) FROM folio_mf_nav n WHERE n.scheme_code = h.scheme_code) AS navs
           FROM folio_holding h LEFT JOIN folio_mf_scheme m ON m.scheme_code = h.scheme_code
           WHERE h.asset_type = 'MF' GROUP BY h.scheme_code ORDER BY name");
$q = trim((string)($_GET['q'] ?? ''));
$found = [];
if (mb_strlen($q) >= 2) {
    $w = []; $p = [];
    foreach (array_slice(array_filter(preg_split('/\s+/', $q)), 0, 6) as $x) { $w[] = 'name LIKE ?'; $p[] = '%' . str_replace(['\\', '%', '_'], ['\\\\', '\\%', '\\_'], $x) . '%'; }
    $found = q('SELECT * FROM folio_mf_scheme WHERE scheme_code = ? OR isin_growth = ? OR isin_reinv = ? OR (' . implode(' AND ', $w) . ') ORDER BY name LIMIT 60',
        array_merge([ctype_digit($q) ? (int)$q : -1, strtoupper($q), strtoupper($q)], $p));
}

echo folio_head('Funds');
echo folio_nav('mf');
?>
<main class="wrap">
  <section class="fhead"><div><h1>Mutual funds</h1>
    <p class="who"><?= $count ? number_format($count) . ' schemes in the AMFI list' . ($loaded ? ', loaded ' . h(nice_date($loaded, 'j M Y')) : '') : 'The fund list is empty' ?>.
      <code>folio mf</code> refreshes the list and NAVs; run it after <code>market all</code>.</p></div>
    <form class="search tools" method="get" role="search"><label class="sr-only" for="mq">Find a fund</label>
      <input id="mq" type="search" name="q" value="<?= h($q) ?>" placeholder="Fund name, AMFI code or ISIN"></form>
  </section>
  <?= flash() ?>

  <?php if ($q !== ''): ?>
  <section aria-labelledby="h-found"><h2 id="h-found">Funds matching “<?= h($q) ?>”</h2>
    <?php if (!$found): ?><p class="empty">No match.</p><?php else: ?>
    <div class="scroll"><table><thead><tr><th scope="col">Code</th><th scope="col">Scheme</th><th scope="col">Category</th><th scope="col" class="n">NAV</th></tr></thead><tbody>
      <?php foreach ($found as $f): ?><tr><td><?= (int)$f['scheme_code'] ?></td><td><?= h($f['name']) ?><span class="sub"><?= h($f['amc']) ?></span></td>
        <td><?= h(mf_bucket($f['category'])) ?></td><td class="n"><?= $f['last_nav'] ? num($f['last_nav'], 4) . '<span class="sub">' . h(nice_date($f['last_nav_date'], 'j M Y')) . '</span>' : '–' ?></td></tr><?php endforeach; ?>
    </tbody></table></div>
    <?php endif; ?>
  </section>
  <?php endif; ?>

  <section aria-labelledby="h-held"><h2 id="h-held">Funds held</h2>
    <?php if (!$held): ?><p class="empty">No fund lots yet. Add them on a portfolio page (choose “Mutual fund”).</p><?php else: ?>
    <div class="scroll"><table>
      <thead><tr><th scope="col">Fund</th><th scope="col" class="n">Lots</th><th scope="col">First buy</th><th scope="col" class="n">Latest NAV</th><th scope="col">NAV history</th><th scope="col">Enter a NAV</th></tr></thead>
      <tbody>
      <?php foreach ($held as $f): $short = !$f['first_nav_date'] || $f['first_nav_date'] > $f['first_buy']; ?>
        <tr><td><?= h($f['name']) ?><span class="sub"><?= (int)$f['scheme_code'] ?><?= $f['amc'] ? ' · ' . h($f['amc']) : '' ?></span></td>
          <td class="n"><?= (int)$f['lots'] ?></td>
          <td><?= h(nice_date($f['first_buy'], 'j M Y')) ?></td>
          <td class="n"><?= $f['last_nav'] ? num($f['last_nav'], 4) . '<span class="sub">' . h(nice_date($f['last_nav_date'], 'j M Y')) . '</span>' : '<span class="wait">none</span>' ?></td>
          <td><?= $f['navs'] ? number_format((int)$f['navs']) . ' days from ' . h(nice_date($f['first_nav_date'], 'j M Y')) : '' ?>
            <?= $short ? '<span class="sub wait">starts after the first buy – run folio mf</span>' : '' ?></td>
          <td><form method="post" action="act.php" class="inline navform"><input type="hidden" name="act" value="nav_add"><input type="hidden" name="scheme_code" value="<?= (int)$f['scheme_code'] ?>">
            <input type="hidden" name="back" value="mf.php"><input type="date" name="nav_date" value="<?= date('Y-m-d') ?>" aria-label="NAV date">
            <input type="text" inputmode="decimal" name="nav" placeholder="NAV" size="8" aria-label="NAV" required><button class="btn" type="submit">Save</button></form></td></tr>
      <?php endforeach; ?>
      </tbody>
    </table></div>
    <?php endif; ?>
  </section>

  <details class="edit"><summary>Add a fund by hand</summary>
    <p class="note">Only needed if <code>folio mf</code> can't download the AMFI list. The AMFI scheme code is on the fund's factsheet or amfiindia.com.</p>
    <form method="post" action="act.php" class="grid-form"><input type="hidden" name="act" value="mf_add"><input type="hidden" name="back" value="mf.php">
      <label>AMFI code <input type="text" inputmode="numeric" name="scheme_code" required></label>
      <label>Scheme name <input type="text" name="name" required></label>
      <label>AMC <input type="text" name="amc"></label>
      <label>Category <input type="text" name="category" placeholder="e.g. Equity Scheme - Mid Cap Fund"></label>
      <div class="end"><button class="btn primary" type="submit">Save fund</button></div></form>
  </details>
</main>
<?= folio_scripts() ?>
