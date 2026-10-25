<?php
// Reports module: one file per report in this folder, listed here. reports.php shows the list and runs one.
// A report file returns ['render' => fn(): string (HTML), 'csv' => fn(): array (rows, first = header) | null].
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }

const REPORTS = [
    'monthly' => [
        'file'  => 'monthly.php',
        'title' => 'Monthly performance',
        'blurb' => 'Every stock\'s move in each month, as a heatmap. Shows which stocks make big monthly moves '
                 . 'either way, how often, and in which calendar months: a shortlist for long straddles. F&O filter.',
    ],
    'trades' => [
        'file'  => 'trades.php',
        'title' => 'Trades',
        'blurb' => 'Every trade you created in the journal: status, entry, stop loss, target, exit, P&L, R, days held and '
                 . 'your reasons, with totals and win rate. Filter by status, dates and stock; CSV download.',
    ],
];
