<?php
/**
 * Shared helpers for the oc/ pages (option chain, backtest, live, orders).
 *
 * Settings come from autotrader\.env (the first source for every autotrade module):
 *   DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME      the main database (rcstock) - backtest trades are saved here
 *   FO_DB_NAME                                       where the NSE F&O bhavcopy table tblfo lives (default: stockdata)
 *   FO_DB_USER, FO_DB_PASS                           only if that database needs a different login
 * A table is looked up by name in FO_DB_NAME first, then DB_NAME, so oc_live / ictradefo are found wherever they are.
 * An old oc\app.config (DB_DSN / DB_USER / DB_PASS) is still read as a last resort.
 */
declare(strict_types=1);

const OC_DIR = __DIR__;

function oc_env(): array
{
    static $env = null;
    if ($env !== null) {
        return $env;
    }
    $env = [];
    $read = static function (string $file) use (&$env): void {
        if (!is_file($file)) {
            return;
        }
        foreach (file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
            $line = trim($line);
            if ($line === '' || $line[0] === '#' || stripos($line, 'REM ') === 0 || strpos($line, '::') === 0) {
                continue;
            }
            if (stripos($line, 'SET ') === 0) {
                $line = trim(substr($line, 4));
            }
            if (strpos($line, '=') === false) {
                continue;
            }
            [$k, $v] = explode('=', $line, 2);
            $k = trim($k);
            $v = trim($v);
            if (strlen($v) >= 2 && ($v[0] === '"' || $v[0] === "'") && substr($v, -1) === $v[0]) {
                $v = substr($v, 1, -1);
            }
            if ($k !== '' && $v !== '' && !isset($env[$k])) {      // first file that has a value wins
                $env[$k] = $v;
            }
        }
    };
    $autotrade = dirname(OC_DIR);
    $read($autotrade . DIRECTORY_SEPARATOR . '.env');                                        // autotrader\.env first
    $read(dirname($autotrade) . DIRECTORY_SEPARATOR . 'market' . DIRECTORY_SEPARATOR . '.env');
    // last resort: the old oc\app.config
    $cfg = OC_DIR . DIRECTORY_SEPARATOR . 'app.config';
    if (is_file($cfg)) {
        $ini = parse_ini_file($cfg, false, INI_SCANNER_RAW) ?: [];
        foreach (['DB_USER', 'DB_PASS'] as $k) {
            if (!isset($env[$k]) && trim((string)($ini[$k] ?? '')) !== '') {
                $env[$k] = trim((string)$ini[$k]);
            }
        }
        if (!empty($ini['DB_DSN']) && preg_match('/host=([^;]+)/i', (string)$ini['DB_DSN'], $m) && !isset($env['DB_HOST'])) {
            $env['DB_HOST'] = $m[1];
        }
    }
    return $env;
}

function oc_setting(string $k, string $default = ''): string
{
    $e = oc_env();
    return (string)($e[$k] ?? $default);
}

class OcDbError extends RuntimeException {}

/** One server connection (no default database): tables are always written database.table. */
function oc_pdo(bool $fo = false): PDO
{
    static $pool = [];
    $user = $fo && oc_setting('FO_DB_USER') !== '' ? oc_setting('FO_DB_USER') : oc_setting('DB_USER', 'raxst');
    $pass = $fo && oc_setting('FO_DB_USER') !== '' ? oc_setting('FO_DB_PASS') : oc_setting('DB_PASS');
    $key = $user;
    if (isset($pool[$key])) {
        return $pool[$key];
    }
    if (!extension_loaded('pdo_mysql')) {
        throw new OcDbError("PHP's pdo_mysql extension is off: in php.ini remove the ; in front of extension=pdo_mysql, then start oc.bat again.");
    }
    $dsn = sprintf('mysql:host=%s;port=%s;charset=utf8mb4', oc_setting('DB_HOST', 'localhost'), oc_setting('DB_PORT', '3306'));
    try {
        $pool[$key] = new PDO($dsn, $user, $pass, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES => false,
        ]);
    } catch (PDOException $e) {
        throw new OcDbError('Cannot connect to MySQL at ' . oc_setting('DB_HOST', 'localhost') . ' as ' . $user . ': '
            . $e->getMessage() . ' - check DB_HOST / DB_USER / DB_PASS in autotrader\\.env and that MySQL (XAMPP) is running.');
    }
    return $pool[$key];
}

function oc_main_db(): string
{
    return oc_setting('DB_NAME', 'rcstock');
}

/** `database`.`table` for a table, looked up in FO_DB_NAME (default stockdata) then DB_NAME. */
function oc_table(string $table, bool $required = true): ?string
{
    static $found = [];
    if (array_key_exists($table, $found)) {
        return $found[$table];
    }
    $dbs = array_values(array_unique(array_filter([oc_setting('FO_DB_NAME', 'stockdata'), oc_main_db()])));
    $in = implode(',', array_fill(0, count($dbs), '?'));
    $st = oc_pdo(true)->prepare("SELECT table_schema FROM information_schema.tables WHERE table_name = ? AND table_schema IN ($in)");
    $st->execute(array_merge([$table], $dbs));
    $have = $st->fetchAll(PDO::FETCH_COLUMN);
    $schema = null;
    foreach ($dbs as $db) {                                   // keep the preference order
        if (in_array($db, $have, true)) {
            $schema = $db;
            break;
        }
    }
    if ($schema === null && $required) {
        throw new OcDbError("Table $table not found in database " . implode(' or ', $dbs)
            . ' (or this login cannot see it). Set FO_DB_NAME in autotrader\\.env to the database that has it'
            . ' (and FO_DB_USER / FO_DB_PASS if it needs another login).');
    }
    return $found[$table] = ($schema === null ? null : "`$schema`.`$table`");
}

function oc_q(string $sql, array $p = [], bool $fo = true): array
{
    $st = oc_pdo($fo)->prepare($sql);
    $st->execute($p);
    return $st->fetchAll();
}

function oc_q1(string $sql, array $p = [], bool $fo = true)
{
    $st = oc_pdo($fo)->prepare($sql);
    $st->execute($p);
    $v = $st->fetchColumn();
    return $v === false ? null : $v;
}

function h($s): string
{
    return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8');
}

function oc_error_box(string $msg): string
{
    return '<div style="margin:16px;padding:12px 14px;border-radius:8px;background:#ffeef0;border:1px solid #f3bec4;color:#8f1a28;'
        . 'font:600 14px system-ui,sans-serif">' . h($msg) . '</div>';
}

if (!function_exists('mb_substr')) {                    // XAMPP without mbstring
    function mb_substr(string $s, int $start, ?int $len = null): string
    {
        return $len === null ? substr($s, $start) : substr($s, $start, $len);
    }
}
