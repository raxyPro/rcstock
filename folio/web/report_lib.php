<?php
// Client report: built from the same valuation + review data as the pages, written as
// email-safe HTML (tables, inline styles), saved in folio_report and sent by SMTP.
declare(strict_types=1);

/** Report choices from a form (GET for preview, POST for save / send). */
function report_options(array $in): array
{
    $cid = (int)($in['c'] ?? $in['client_id'] ?? 0);
    $own = array_map('intval', array_column(portfolios_of($cid), 'portfolio_id'));
    $pids = array_values(array_intersect(array_map('intval', (array)($in['pids'] ?? [])), $own));
    $d = snap_date($in['d'] ?? '') ?? date('Y-m-d');
    $since = (string)($in['notes_since'] ?? '');
    if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $since)) {
        $last = q1("SELECT MAX(as_of) FROM folio_report WHERE client_id = ? AND status = 'SENT'", [$cid]);
        $since = $last ? date('Y-m-d', strtotime($last . ' +1 day')) : date('Y-m-d', strtotime($d . ' -90 days'));
    }
    $c = client($cid);
    $title = trim((string)($in['title'] ?? ''));
    if ($title === '') $title = 'Portfolio report – ' . ($c['name'] ?? '') . ' – ' . nice_date($d, 'j M Y');
    return [
        'cid' => $cid, 'pids' => $pids, 'd' => $d, 'notes_since' => $since, 'title' => $title,
        'intro' => trim((string)($in['intro'] ?? '')),
        'review' => !empty($in['review']), 'lots' => !empty($in['lots']),
    ];
}

/** Full HTML document for the client (also used as the email body). */
function report_html(array $c, array $o): string
{
    $d = $o['d'];
    $pfs = array_filter(portfolios_of((int)$c['client_id']), fn($p) => in_array((int)$p['portfolio_id'], $o['pids'], true));
    $all = valuation($o['pids'], $d);
    $t = $all['tot'];
    $bench = benchmark();
    $notes = notes_for((int)$c['client_id'], $o['pids'], $o['notes_since'], true);
    $notesBy = [];
    foreach ($notes as $n) $notesBy[($n['portfolio_id'] ?? 0) . '|' . note_key($n)][] = $n;
    $eqIds = [];
    foreach ($all['assets'] as $a) if ($a['type'] === 'EQ') $eqIds[] = (int)$a['security_id'];
    $hl = $o['review'] ? health($eqIds, $d, $all['assets']) : [];

    $ink = '#18212B'; $muted = '#5E6B74'; $rule = '#D3D9D2'; $accent = '#33409A'; $gain = '#0C7A55'; $loss = '#B3261E';
    $col = fn($v) => $v === null ? $ink : ((float)$v > 0.0001 ? $gain : ((float)$v < -0.0001 ? $loss : $muted));
    $td = "padding:7px 8px;border-bottom:1px solid $rule;vertical-align:top;font-size:13px;";
    $tdn = $td . 'text-align:right;white-space:nowrap;';
    $th = "padding:6px 8px;border-bottom:1px solid $rule;color:$muted;font-weight:normal;font-size:12px;text-align:left;";
    $thn = $th . 'text-align:right;';
    $firm = fenv('FIRM_NAME', '');
    $sig = fenv('REPORT_SIGNATURE', '');
    $disc = fenv('REPORT_DISCLAIMER', 'Values use exchange closing prices and AMFI NAVs as of {date}. Past performance does not indicate future returns.');
    $noteHtml = function (array $n) use ($muted): string {
        $v = $n['verdict'] ? '<b>' . h(VERDICTS[$n['verdict']] ?? $n['verdict']) . '.</b> ' : '';
        return '<div style="margin:4px 0 0;font-size:12.5px;line-height:1.45;color:#2b3640;">' . $v . nl($n['body'])
            . ' <span style="color:' . $muted . ';font-size:11.5px;">(' . h(nice_date($n['note_date'], 'j M Y')) . ')</span></div>';
    };

    $out = '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' . h($o['title']) . '</title></head>'
        . '<body style="margin:0;padding:0;background:#F2F4F1;">'
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F2F4F1;"><tr><td align="center" style="padding:20px 10px;">'
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:760px;background:#FBFCFA;border:1px solid ' . $rule . ';border-radius:10px;font-family:Arial,Helvetica,sans-serif;color:' . $ink . ';">'
        . '<tr><td style="padding:22px 24px 6px;">'
        . ($firm ? '<div style="font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:' . $muted . ';">' . h($firm) . '</div>' : '')
        . '<div style="font-size:22px;font-weight:bold;color:' . $accent . ';margin-top:4px;">Portfolio report</div>'
        . '<div style="font-size:14px;margin-top:4px;">' . h($c['name']) . ' · values as of ' . h(nice_date($d, 'j M Y')) . '</div></td></tr>';
    if ($o['intro'] !== '') {
        $out .= '<tr><td style="padding:12px 24px 0;font-size:14px;line-height:1.55;">' . nl($o['intro']) . '</td></tr>';
    }
    // totals
    $cells = [
        ['Current value', money($t['value']), $ink],
        ['Invested', money($t['priced_invested']), $ink],
        ['Gain', money($t['pnl']) . ' (' . pct($t['pnl_pct'], 1) . ')', $col($t['pnl'])],
        ['XIRR', $t['xirr'] !== null ? pct($t['xirr'], 1, false) . ' a year' : '–', $ink],
    ];
    $out .= '<tr><td style="padding:16px 24px 4px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>';
    foreach ($cells as [$k, $val, $cc]) {
        $out .= '<td style="padding:10px 10px 10px 0;vertical-align:top;width:25%;"><div style="font-size:11.5px;color:' . $muted . ';">' . $k . '</div>'
            . '<div style="font-size:17px;font-weight:bold;color:' . $cc . ';margin-top:2px;">' . $val . '</div></td>';
    }
    $out .= '</tr></table>';
    if ($bench && $t['bench_ok']) {
        $out .= '<div style="font-size:12.5px;color:' . $muted . ';">The same amounts put in ' . h($bench['name']) . ' on the same dates would be worth '
            . money($t['bench_value']) . ' (' . pct($t['bench_pnl_pct'], 1) . ($t['bench_xirr'] !== null ? ', XIRR ' . pct($t['bench_xirr'], 1, false) : '') . ').</div>';
    }
    if ($t['unpriced']) $out .= '<div style="font-size:12px;color:' . $muted . ';margin-top:4px;">' . $t['unpriced'] . ' recent purchase(s) have no price yet and are shown at cost only.</div>';
    $out .= '</td></tr>';

    foreach ($pfs as $p) {
        $pid = (int)$p['portfolio_id'];
        $v = valuation([$pid], $d);
        $pt = $v['tot'];
        if (!$v['assets']) continue;
        $out .= '<tr><td style="padding:22px 24px 0;"><div style="font-size:16px;font-weight:bold;border-bottom:2px solid ' . $accent . ';padding-bottom:5px;">' . h($p['name']) . '</div>'
            . '<div style="font-size:12.5px;color:' . $muted . ';margin:6px 0 4px;">Value ' . money($pt['value']) . ' · invested ' . money($pt['priced_invested'])
            . ' · gain <span style="color:' . $col($pt['pnl']) . ';">' . money($pt['pnl']) . ' (' . pct($pt['pnl_pct'], 1) . ')</span>'
            . ($pt['xirr'] !== null ? ' · XIRR ' . pct($pt['xirr'], 1, false) : '') . '</div>';
        $out .= '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;"><tr>'
            . '<th style="' . $th . '">Holding</th><th style="' . $thn . '">Qty</th><th style="' . $thn . '">Avg cost</th><th style="' . $thn . '">Price</th>'
            . '<th style="' . $thn . '">Value</th><th style="' . $thn . '">Gain</th><th style="' . $thn . '">Weight</th>'
            . ($o['review'] ? '<th style="' . $th . '">Trend</th>' : '') . '</tr>';
        foreach ($v['assets'] as $a) {
            $isEq = $a['type'] === 'EQ';
            $h = $isEq ? ($hl[(int)$a['security_id']] ?? null) : null;
            $name = $isEq ? '<b>' . h($a['symbol']) . '</b><div style="font-size:11.5px;color:' . $muted . ';">' . h($a['name']) . '</div>'
                          : '<b>' . h($a['name']) . '</b><div style="font-size:11.5px;color:' . $muted . ';">' . h(mf_bucket($a['mf_category'])) . '</div>';
            $hn = $notesBy[$pid . '|' . $a['key']] ?? [];
            foreach ($hn as $n) $name .= $noteHtml($n);
            $out .= '<tr><td style="' . $td . '">' . $name . '</td>'
                . '<td style="' . $tdn . '">' . qtyfmt($a['qty']) . '</td>'
                . '<td style="' . $tdn . '">' . num($a['avg']) . '</td>'
                . '<td style="' . $tdn . '">' . ($a['ltp'] !== null ? num($a['ltp'], $isEq ? 2 : 4) : '–') . '</td>'
                . '<td style="' . $tdn . '">' . money($a['value']) . '</td>'
                . '<td style="' . $tdn . 'color:' . $col($a['pnl']) . ';">' . pct($a['pnl_pct'], 1) . '<div style="font-size:11.5px;">' . money($a['pnl']) . '</div></td>'
                . '<td style="' . $tdn . '">' . ($a['weight'] !== null ? num($a['weight'], 1) . '%' : '–') . '</td>'
                . ($o['review'] ? '<td style="' . $td . 'font-size:12px;">' . ($isEq ? ($h ? h($h['label'])
                    . '<div style="font-size:11.5px;color:' . $muted . ';">RSI ' . num($h['D']['rsi14'], 0) . ' · ' . ($h['from_hi'] !== null ? pct($h['from_hi'], 0) . ' from 52w high' : '') . '</div>' : '–') : '') . '</td>' : '')
                . '</tr>';
            if ($o['lots'] && count($a['lots']) > 1) {
                foreach ($a['lots'] as $l) {
                    $out .= '<tr><td style="' . $td . 'padding-left:22px;font-size:12px;color:' . $muted . ';">Lot ' . (int)$l['lot_no'] . ' · ' . h(nice_date($l['buy_date'], 'j M Y')) . '</td>'
                        . '<td style="' . $tdn . 'font-size:12px;color:' . $muted . ';">' . qtyfmt($l['qty']) . '</td>'
                        . '<td style="' . $tdn . 'font-size:12px;color:' . $muted . ';">' . num($l['price']) . '</td><td style="' . $td . '"></td>'
                        . '<td style="' . $tdn . 'font-size:12px;color:' . $muted . ';">' . money($l['value']) . '</td>'
                        . '<td style="' . $tdn . 'font-size:12px;color:' . $col($l['pnl']) . ';">' . pct($l['pnl_pct'], 1) . '</td><td style="' . $td . '"></td>'
                        . ($o['review'] ? '<td style="' . $td . '"></td>' : '') . '</tr>';
                }
            }
        }
        $out .= '</table>';
        $pn = $notesBy[$pid . '|PF'] ?? [];
        if ($pn) {
            $out .= '<div style="margin-top:10px;padding:10px 12px;background:#EEF0F8;border-radius:6px;"><div style="font-size:12px;color:' . $muted . ';">Notes on this portfolio</div>';
            foreach ($pn as $n) $out .= $noteHtml($n);
            $out .= '</div>';
        }
        $out .= '</td></tr>';
    }
    $gen = $notesBy['0|CLIENT'] ?? [];
    if ($gen) {
        $out .= '<tr><td style="padding:20px 24px 0;"><div style="font-size:15px;font-weight:bold;">Notes</div>';
        foreach ($gen as $n) $out .= $noteHtml($n);
        $out .= '</td></tr>';
    }
    $out .= '<tr><td style="padding:22px 24px 22px;font-size:12px;color:' . $muted . ';line-height:1.5;">'
        . ($sig ? '<div style="color:' . $ink . ';font-size:13px;margin-bottom:12px;">' . nl(str_replace('\n', "\n", $sig)) . '</div>' : '')
        . h(str_replace('{date}', nice_date($d, 'j M Y'), $disc)) . '</td></tr>'
        . '</table></td></tr></table></body></html>';
    return $out;
}

/** Plain-text part of the email (from the HTML). */
function html_to_text(string $html): string
{
    $t = preg_replace(['~<(br|/tr|/div|/p)[^>]*>~i', '~</t[dh]>~i'], ["\n", "  "], $html);
    $t = html_entity_decode(strip_tags($t), ENT_QUOTES, 'UTF-8');
    $t = preg_replace("/[ \t]+/", ' ', $t);
    return trim(preg_replace("/\n\s*\n+/", "\n\n", $t));
}

/** Send a saved report. Returns [ok, error]. */
function report_send(int $rid, string $to, ?string $cc): array
{
    $r = q('SELECT * FROM folio_report WHERE report_id = ?', [$rid])[0] ?? null;
    if (!$r) return [false, 'report not found.'];
    $toList = array_values(array_filter(array_map('trim', preg_split('/[,;]/', $to))));
    $ccList = array_values(array_filter(array_map('trim', preg_split('/[,;]/', (string)$cc))));
    foreach (array_merge($toList, $ccList) as $e) {
        if (!filter_var($e, FILTER_VALIDATE_EMAIL)) return [false, "“$e” is not an email address."];
    }
    if (!$toList) return [false, 'the client has no email address - add one on the client page.'];
    $bcc = array_values(array_filter(array_map('trim', preg_split('/[,;]/', fenv('MAIL_BCC', '') ?? ''))));
    [$ok, $err] = smtp_send($toList, $ccList, $bcc, $r['title'], $r['html'], html_to_text($r['html']));
    if ($ok) {
        q("UPDATE folio_report SET status = 'SENT', sent_at = NOW(), sent_to = ?, error = NULL WHERE report_id = ?",
            [implode(', ', array_merge($toList, $ccList)), $rid]);
    } else {
        q("UPDATE folio_report SET status = IF(status = 'SENT', 'SENT', 'FAILED'), error = ? WHERE report_id = ?", [mb_substr((string)$err, 0, 500), $rid]);
    }
    return [$ok, $err];
}

// ---------------------------------------------------------------- minimal SMTP client (STARTTLS / SSL, AUTH LOGIN)
function smtp_send(array $to, array $cc, array $bcc, string $subject, string $html, string $text): array
{
    $host = fenv('SMTP_HOST');
    if (!$host) return [false, 'mail is not set up: fill SMTP_HOST, SMTP_USER, SMTP_PASS and MAIL_FROM in folio/.env.'];
    $port = (int)fenv('SMTP_PORT', '587');
    $secure = strtolower(fenv('SMTP_SECURE', $port === 465 ? 'ssl' : 'tls'));
    $user = fenv('SMTP_USER', '');
    $pass = fenv('SMTP_PASS', '');
    $from = fenv('MAIL_FROM', $user);
    $fromName = fenv('MAIL_FROM_NAME', fenv('FIRM_NAME', ''));
    if (!$from) return [false, 'MAIL_FROM is empty in folio/.env.'];
    if ($secure !== 'none' && !extension_loaded('openssl')) return [false, 'PHP openssl extension is off: enable extension=openssl in php.ini.'];

    $ctx = stream_context_create(['ssl' => ['verify_peer' => true, 'verify_peer_name' => true, 'SNI_enabled' => true, 'peer_name' => $host]]);
    $addr = ($secure === 'ssl' ? 'ssl://' : 'tcp://') . $host . ':' . $port;
    $fp = @stream_socket_client($addr, $errno, $errstr, 20, STREAM_CLIENT_CONNECT, $ctx);
    if (!$fp) return [false, "can't reach $host:$port ($errstr)."];
    stream_set_timeout($fp, 30);
    $read = function () use ($fp): array {
        $data = '';
        while (($line = fgets($fp, 1024)) !== false) {
            $data .= $line;
            if (strlen($line) < 4 || $line[3] === ' ') break;
        }
        return [(int)substr($data, 0, 3), trim($data)];
    };
    $cmd = function (string $c, array $okCodes) use ($fp, $read): void {
        fwrite($fp, $c . "\r\n");
        [$code, $msg] = $read();
        if (!in_array($code, $okCodes, true)) {
            $shown = str_starts_with($c, 'AUTH') || strlen($c) > 60 ? strtok($c, ' ') : $c;
            throw new RuntimeException("server refused $shown: $msg");
        }
    };
    try {
        [$code, $msg] = $read();
        if ($code !== 220) throw new RuntimeException("unexpected greeting: $msg");
        $me = gethostname() ?: 'localhost';
        $cmd("EHLO $me", [250]);
        if ($secure === 'tls') {
            $cmd('STARTTLS', [220]);
            if (!stream_socket_enable_crypto($fp, true, STREAM_CRYPTO_METHOD_TLSv1_2_CLIENT | STREAM_CRYPTO_METHOD_TLSv1_3_CLIENT)) {
                throw new RuntimeException('TLS handshake failed.');
            }
            $cmd("EHLO $me", [250]);
        }
        if ($user !== '') {
            $cmd('AUTH LOGIN', [334]);
            $cmd(base64_encode($user), [334]);
            $cmd(base64_encode($pass), [235]);
        }
        $cmd('MAIL FROM:<' . $from . '>', [250]);
        foreach (array_merge($to, $cc, $bcc) as $rcpt) $cmd('RCPT TO:<' . $rcpt . '>', [250, 251]);
        $cmd('DATA', [354]);
        $b = 'b' . bin2hex(random_bytes(12));
        $enc = fn($s) => '=?UTF-8?B?' . base64_encode($s) . '?=';
        $headers = [
            'Date: ' . date('r'),
            'From: ' . ($fromName ? $enc($fromName) . ' ' : '') . '<' . $from . '>',
            'To: ' . implode(', ', $to),
        ];
        if ($cc) $headers[] = 'Cc: ' . implode(', ', $cc);
        $domain = substr(strrchr($from, '@') ?: '@localhost', 1);
        array_push($headers, 'Subject: ' . $enc($subject), 'Message-ID: <' . bin2hex(random_bytes(10)) . '@' . $domain . '>',
            'MIME-Version: 1.0', 'Content-Type: multipart/alternative; boundary="' . $b . '"');
        $body = implode("\r\n", $headers) . "\r\n\r\n"
            . "--$b\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" . chunk_split(base64_encode($text))
            . "--$b\r\nContent-Type: text/html; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" . chunk_split(base64_encode($html))
            . "--$b--\r\n";
        fwrite($fp, $body . "\r\n.\r\n");
        [$code, $msg] = $read();
        if ($code !== 250) throw new RuntimeException("message refused: $msg");
        @fwrite($fp, "QUIT\r\n");
        fclose($fp);
        return [true, null];
    } catch (RuntimeException $e) {
        @fclose($fp);
        return [false, $e->getMessage()];
    }
}
