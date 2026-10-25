<?php
// Serves market's dashboard assets (style, chart script) to folio pages, so the two always look and chart alike.
declare(strict_types=1);
$f = (string)($_GET['f'] ?? '');
$allowed = ['style.css' => 'text/css', 'app.js' => 'text/javascript',
            'vendor/lightweight-charts.standalone.production.js' => 'text/javascript'];
$path = __DIR__ . '/../../market/web/assets/' . $f;
if (!isset($allowed[$f]) || !is_file($path)) { http_response_code(404); exit; }
$mtime = filemtime($path);
header('Content-Type: ' . $allowed[$f] . '; charset=utf-8');
header('Cache-Control: max-age=300');
header('Last-Modified: ' . gmdate('D, d M Y H:i:s', $mtime) . ' GMT');
if (($_SERVER['HTTP_IF_MODIFIED_SINCE'] ?? '') && strtotime($_SERVER['HTTP_IF_MODIFIED_SINCE']) >= $mtime) { http_response_code(304); exit; }
readfile($path);
