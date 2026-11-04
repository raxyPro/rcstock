<?php
// Reports module. reports.php = list of reports; reports.php?r=<code> = one report (files in web/reports/).
declare(strict_types=1);
require __DIR__ . '/lib.php';
const RC_REPORTS = true;
require __DIR__ . '/reports/_registry.php';

$code = (string)($_GET['r'] ?? '');
$meta = REPORTS[$code] ?? null;
$rep = $meta ? require __DIR__ . '/reports/' . $meta['file'] : null;

if ($rep && isset($_GET['csv']) && !empty($rep['csv'])) {
    $rows = ($rep['csv'])();
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename="' . $code . '_' . date('Ymd') . '.csv"');
    $out = fopen('php://output', 'w');
    fwrite($out, "\xEF\xBB\xBF");                       // BOM so Excel reads UTF-8
    foreach ($rows as $r) fputcsv($out, $r, ',', '"', '');      // explicit escape: PHP 8.4 warns otherwise
    exit;
}
$body = $rep ? ($rep['render'])() : '';
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= $meta ? h($meta['title']) . ' | ' : '' ?>Reports | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./">rcstock market</a>
  <?= main_nav('reports') ?>
</header>
<main class="wrap reports">
  <?php if (!$meta): ?>
    <section class="rep-intro">
      <h1>Reports</h1>
      <?php if ($code !== ''): ?><p class="flash">No report called “<?= h($code) ?>”.</p><?php endif; ?>
      <ul class="rep-list">
        <?php foreach (REPORTS as $k => $m): ?>
          <li><a href="reports.php?r=<?= h($k) ?>"><span class="nm"><?= h($m['title']) ?></span><span class="bl"><?= h($m['blurb']) ?></span></a></li>
        <?php endforeach; ?>
      </ul>
    </section>
  <?php else: ?>
    <nav class="rep-crumb" aria-label="Reports"><a href="reports.php">Reports</a> /</nav>
    <?= $body ?>
  <?php endif; ?>
</main>
<?= page_scripts() ?>
</body>
</html>
