<?php
// Every change made from the folio pages (POST only). Redirects back with a message.
declare(strict_types=1);
require __DIR__ . '/lib.php';
require __DIR__ . '/report_lib.php';
folio_ready();

if ($_SERVER['REQUEST_METHOD'] !== 'POST') redirect('./');
$act = (string)($_POST['act'] ?? '');
$P = fn(string $k, $def = null) => isset($_POST[$k]) && trim((string)$_POST[$k]) !== '' ? trim((string)$_POST[$k]) : $def;

function valid_date(?string $d): ?string
{
    return ($d && preg_match('/^\d{4}-\d{2}-\d{2}$/', $d) && strtotime($d)) ? $d : null;
}

function posnum(?string $v): ?float
{
    if ($v === null) return null;
    $v = str_replace([',', '₹', ' '], '', $v);
    return is_numeric($v) && (float)$v > 0 ? (float)$v : null;
}

try {
    switch ($act) {
        // ------------------------------------------------------------ clients
        case 'client_save': {
            $id = (int)$P('client_id', 0);
            $name = $P('name');
            if (!$name) redirect(back_to('./'), 'A client needs a name.');
            $email = $P('email');
            if ($email && !filter_var($email, FILTER_VALIDATE_EMAIL)) redirect(back_to('./'), "“$email” doesn't look like an email address.");
            $rel = array_key_exists((string)$P('relation'), RELATIONS) ? $P('relation') : 'CLIENT';
            $vals = [$name, $email, $P('phone'), $rel, $P('notes')];
            if ($id) {
                q('UPDATE folio_client SET name = ?, email = ?, phone = ?, relation = ?, notes = ? WHERE client_id = ?', array_merge($vals, [$id]));
                redirect('client.php?c=' . $id, 'Saved.');
            }
            q('INSERT INTO folio_client (name, email, phone, relation, notes) VALUES (?, ?, ?, ?, ?)', $vals);
            $id = (int)db()->lastInsertId();
            q('INSERT INTO folio_portfolio (client_id, name) VALUES (?, ?)', [$id, $P('portfolio', 'Main portfolio')]);
            redirect('client.php?c=' . $id, "$name added with an empty portfolio. Add holdings to it below.");
        }
        case 'client_archive': {
            $id = (int)$P('client_id', 0);
            q('UPDATE folio_client SET active = 0 WHERE client_id = ?', [$id]);
            redirect('./', 'Client archived. Their portfolios and history are kept.');
        }
        case 'client_restore': {
            $id = (int)$P('client_id', 0);
            q('UPDATE folio_client SET active = 1 WHERE client_id = ?', [$id]);
            redirect('client.php?c=' . $id, 'Client restored.');
        }

        // ------------------------------------------------------------ portfolios
        case 'pf_save': {
            $id = (int)$P('portfolio_id', 0);
            $cid = (int)$P('client_id', 0);
            $name = $P('name');
            if (!$name) redirect(back_to('client.php?c=' . $cid), 'A portfolio needs a name.');
            if ($id) {
                q('UPDATE folio_portfolio SET name = ?, purpose = ? WHERE portfolio_id = ?', [$name, $P('purpose'), $id]);
                redirect('folio.php?p=' . $id, 'Saved.');
            }
            if (!client($cid)) redirect('./', 'Client not found.');
            q('INSERT INTO folio_portfolio (client_id, name, purpose) VALUES (?, ?, ?)', [$cid, $name, $P('purpose')]);
            redirect('folio.php?p=' . db()->lastInsertId(), "Portfolio “{$name}” created.");
        }
        case 'pf_archive': {
            $id = (int)$P('portfolio_id', 0);
            $pf = portfolio($id);
            q('UPDATE folio_portfolio SET active = 0 WHERE portfolio_id = ?', [$id]);
            redirect('client.php?c=' . (int)($pf['client_id'] ?? 0), 'Portfolio archived.');
        }
        case 'pf_delete': {
            $id = (int)$P('portfolio_id', 0);
            $pf = portfolio($id);
            if (!$pf) redirect('./');
            $sids = array_column(q("SELECT DISTINCT security_id FROM folio_holding WHERE portfolio_id = ? AND asset_type = 'EQ'", [$id]), 'security_id');
            db()->beginTransaction();
            q('DELETE FROM folio_holding WHERE portfolio_id = ?', [$id]);
            q('DELETE FROM folio_note WHERE portfolio_id = ?', [$id]);
            q('DELETE FROM folio_portfolio WHERE portfolio_id = ?', [$id]);
            db()->commit();
            foreach ($sids as $sid) folio_list_sync((int)$sid);
            redirect('client.php?c=' . $pf['client_id'], "Portfolio “{$pf['name']}” and its holdings deleted.");
        }

        // ------------------------------------------------------------ holdings (lots)
        case 'lot_add': {
            $pid = (int)$P('portfolio_id', 0);
            $back = back_to('folio.php?p=' . $pid);
            if (!portfolio($pid)) redirect('./', 'Portfolio not found.');
            $type = $P('asset_type') === 'MF' ? 'MF' : 'EQ';
            $date = valid_date($P('buy_date'));
            $qty = posnum($P('qty'));
            $price = posnum($P('price'));
            if (!$date || $date > date('Y-m-d')) redirect($back, 'Give the buy date (not in the future).');
            if (!$qty || !$price) redirect($back, 'Quantity and price must be numbers above zero.');
            $hint = '';
            if ($type === 'EQ') {
                $hit = resolve_stock((string)$P('asset', ''));
                if (!$hit) redirect($back, 'Stock “' . $P('asset', '') . '” not found on NSE or BSE. Pick it from the suggestions.');
                [$id, $label] = $hit;
                $name = str_replace(["NSE:", "BSE:"], ["", "BSE "], $label);
            } else {
                $id = (int)$P('asset', 0);
                $sch = q('SELECT name FROM folio_mf_scheme WHERE scheme_code = ?', [$id])[0] ?? null;
                if (!$sch) redirect($back, 'Fund not found. Pick it from the suggestions (run `folio mf` once to load the fund list).');
                $name = $sch['name'];
            }
            $lot = next_lot($pid, $type, $id);
            q('INSERT INTO folio_holding (portfolio_id, asset_type, security_id, scheme_code, lot_no, buy_date, qty, price, remark)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                [$pid, $type, $type === 'EQ' ? $id : null, $type === 'MF' ? $id : null, $lot, $date, $qty, $price, $P('remark')]);
            if ($type === 'EQ') {
                folio_list_sync($id);
                if (!has_prices($id)) $hint = ' ' . LOAD_HINT;
            } elseif (!q1('SELECT 1 FROM folio_mf_nav WHERE scheme_code = ? LIMIT 1', [$id])) {
                $hint = ' Run `folio mf` to load its NAV history, or enter a NAV by hand on the Funds page.';
            }
            redirect($back, "$name lot $lot added." . $hint);
        }
        case 'lot_save': {
            $hid = (int)$P('holding_id', 0);
            $l = q('SELECT * FROM folio_holding WHERE holding_id = ?', [$hid])[0] ?? null;
            if (!$l) redirect('./');
            $back = back_to('folio.php?p=' . $l['portfolio_id']);
            $date = valid_date($P('buy_date'));
            $qty = posnum($P('qty'));
            $price = posnum($P('price'));
            if (!$date || !$qty || !$price) redirect($back, 'Date, quantity and price are needed (numbers above zero).');
            q('UPDATE folio_holding SET buy_date = ?, qty = ?, price = ?, remark = ? WHERE holding_id = ?', [$date, $qty, $price, $P('remark'), $hid]);
            redirect($back, 'Lot ' . $l['lot_no'] . ' updated.');
        }
        case 'lot_delete': {
            $hid = (int)$P('holding_id', 0);
            $l = q('SELECT * FROM folio_holding WHERE holding_id = ?', [$hid])[0] ?? null;
            if (!$l) redirect('./');
            q('DELETE FROM folio_holding WHERE holding_id = ?', [$hid]);
            if ($l['asset_type'] === 'EQ') folio_list_sync((int)$l['security_id']);
            redirect(back_to('folio.php?p=' . $l['portfolio_id']), 'Lot ' . $l['lot_no'] . ' deleted (other lots keep their numbers).');
        }

        // ------------------------------------------------------------ notes
        case 'note_add': {
            $cid = (int)$P('client_id', 0);
            $back = back_to('client.php?c=' . $cid);
            $body = $P('body');
            if (!$body || !client($cid)) redirect($back, 'Write something in the note first.');
            $type = in_array($P('asset_type'), ['EQ', 'MF'], true) ? $P('asset_type') : null;
            $aid = (int)$P('asset_id', 0);
            $verdict = array_key_exists((string)$P('verdict'), VERDICTS) ? $P('verdict') : null;
            q('INSERT INTO folio_note (client_id, portfolio_id, asset_type, security_id, scheme_code, note_date, verdict, body, in_report)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                [$cid, (int)$P('portfolio_id', 0) ?: null, $type, $type === 'EQ' ? $aid : null, $type === 'MF' ? $aid : null,
                 valid_date($P('note_date')) ?? date('Y-m-d'), $verdict, $body, $P('in_report') ? 1 : 0]);
            redirect($back, 'Note saved.');
        }
        case 'note_save': {
            $nid = (int)$P('note_id', 0);
            $verdict = array_key_exists((string)$P('verdict'), VERDICTS) ? $P('verdict') : null;
            if (!$P('body')) redirect(back_to('./'), 'A note can\'t be empty - use Delete to remove it.');
            q('UPDATE folio_note SET body = ?, note_date = ?, verdict = ?, in_report = ? WHERE note_id = ?',
                [$P('body'), valid_date($P('note_date')) ?? date('Y-m-d'), $verdict, $P('in_report') ? 1 : 0, $nid]);
            redirect(back_to('./'), 'Note updated.');
        }
        case 'note_delete': {
            q('DELETE FROM folio_note WHERE note_id = ?', [(int)$P('note_id', 0)]);
            redirect(back_to('./'), 'Note deleted.');
        }

        // ------------------------------------------------------------ fund NAV by hand
        case 'nav_add': {
            $code = (int)$P('scheme_code', 0);
            $d = valid_date($P('nav_date'));
            $nav = posnum($P('nav'));
            if (!$code || !$d || !$nav) redirect(back_to('mf.php'), 'Scheme, date and NAV are needed.');
            q("INSERT INTO folio_mf_nav (scheme_code, nav_date, nav, source) VALUES (?, ?, ?, 'manual')
               ON DUPLICATE KEY UPDATE nav = VALUES(nav), source = 'manual'", [$code, $d, $nav]);
            redirect(back_to('mf.php'), 'NAV saved.');
        }
        case 'mf_add': {
            $code = (int)$P('scheme_code', 0);
            $name = $P('name');
            if (!$code || !$name) redirect(back_to('mf.php'), 'Scheme code and name are needed.');
            q('INSERT INTO folio_mf_scheme (scheme_code, name, amc, category) VALUES (?, ?, ?, ?)
               ON DUPLICATE KEY UPDATE name = VALUES(name), amc = COALESCE(VALUES(amc), amc), category = COALESCE(VALUES(category), category)',
                [$code, $name, $P('amc'), $P('category')]);
            redirect(back_to('mf.php'), "Fund $code saved.");
        }

        // ------------------------------------------------------------ reports
        case 'report_save':
        case 'report_send': {
            $cid = (int)$P('client_id', 0);
            $c = client($cid);
            if (!$c) redirect('./');
            $opts = report_options($_POST);
            if (!$opts['pids']) redirect('report.php?' . http_build_query(['c' => $cid]), 'Pick at least one portfolio.');
            $html = report_html($c, $opts);
            q('INSERT INTO folio_report (client_id, as_of, title, intro, portfolio_ids, options, html) VALUES (?, ?, ?, ?, ?, ?, ?)',
                [$cid, $opts['d'], $opts['title'], $opts['intro'], implode(',', $opts['pids']),
                 json_encode(['review' => $opts['review'], 'lots' => $opts['lots'], 'notes_since' => $opts['notes_since']]), $html]);
            $rid = (int)db()->lastInsertId();
            if ($act === 'report_save') redirect('reports.php?r=' . $rid, 'Report saved as a draft.');
            $to = $P('to', $c['email']);
            [$ok, $err] = report_send($rid, (string)$to, $P('cc'));
            redirect('reports.php?r=' . $rid, $ok ? "Report sent to $to." : "Not sent: $err The report is saved as a draft - fix the mail settings and press Send again.");
        }
        case 'report_resend': {
            $rid = (int)$P('report_id', 0);
            [$ok, $err] = report_send($rid, (string)$P('to', ''), $P('cc'));
            redirect('reports.php?r=' . $rid, $ok ? 'Report sent to ' . $P('to') . '.' : "Not sent: $err");
        }
        case 'report_delete': {
            $rid = (int)$P('report_id', 0);
            q("DELETE FROM folio_report WHERE report_id = ? AND status <> 'SENT'", [$rid]);
            redirect('reports.php', 'Draft deleted.');
        }
    }
} catch (PDOException $e) {
    if (db()->inTransaction()) db()->rollBack();
    redirect(back_to('./'), 'Database error: ' . $e->getMessage());
}
redirect('./', 'Unknown action.');
