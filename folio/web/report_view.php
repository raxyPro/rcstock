<?php
// A saved report exactly as stored (for the preview frame, printing to PDF, or download).
declare(strict_types=1);
require __DIR__ . '/lib.php';
$r = q('SELECT report_id, title, html FROM folio_report WHERE report_id = ?', [(int)($_GET['r'] ?? 0)])[0] ?? null;
if (!$r) { http_response_code(404); exit('Report not found'); }
header('Content-Type: text/html; charset=utf-8');
if (isset($_GET['dl'])) {
    $name = preg_replace('/[^A-Za-z0-9._-]+/', '_', $r['title']) . '.html';
    header('Content-Disposition: attachment; filename="' . $name . '"');
}
echo $r['html'];
