<?php
// "Open stock page" in the chart dialog -> the stock page in the market dashboard.
declare(strict_types=1);
require __DIR__ . '/lib.php';
$base = rtrim(fenv('MARKET_URL', 'http://localhost:8085'), '/');
header('Location: ' . $base . '/stock.php?' . http_build_query(array_intersect_key($_GET, ['s' => 1, 'ex' => 1, 'd' => 1])), true, 302);
