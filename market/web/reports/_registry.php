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
    'ath' => [
        'file'  => 'ath.php',
        'title' => 'ATH candidates',
        'blurb' => 'Stocks closing within 10% (5-20%) of their all-time high: close, each of the last 5 months\' % gain, '
                 . '5-month gain, the all-time high and its date, and the distance from it. Any universe and date; CSV.',
    ],
    'indices' => [
        'file'  => 'indices.php',
        'title' => 'Indices',
        'blurb' => 'Every tracked index incl. India VIX, Nifty Next 50, Fin Nifty, factor / thematic indices, Sensex and Bankex: '
                 . 'returns 1D to 1Y, distance from the 50 / 200 SMA, RSI and from the 52-week high / low. Sortable; CSV.',
    ],
    'sma_dist' => [
        'file'  => 'sma_dist.php',
        'title' => '50 SMA distance',
        'blurb' => 'How far each stock closes from its 50 SMA now, and its highest above / lowest below: daily over 3 months, '
                 . 'weekly over 6 months, monthly over 24 months (running week / month). Any universe and date; CSV.',
    ],
    'sma50' => [
        'file'  => 'sma50.php',
        'title' => '50 SMA cross trades',
        'blurb' => 'Pick a stock: every trade from a 50 SMA bullish cross to the next bearish cross on the daily, weekly and '
                 . 'monthly charts, the top run, and how the big winners looked at the cross. Saved by date; Refresh to recalculate.',
    ],
];
