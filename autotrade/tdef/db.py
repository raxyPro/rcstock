"""
Trade definitions in the rcstock database (MariaDB / MySQL) - shared by the trader app and the dealer.

Tables (created on first use, safe to re-run):
  td_trade    one row per tcode: description, definition JSON, the command for the dealer, state,
              and the execution JSON the dealer writes back
  td_event    everything the trader and the dealer did, per tcode (the activity log)
  td_dealer   heartbeat of the running dealer (pid, mode, last beat, phase, broker logins)
  td_control  switches the trader sets for the dealer: pause, stop, interval, wake

Connection settings, first found wins: environment DB_HOST / DB_PORT / DB_NAME / DB_USER / DB_PASS,
then rcstock/market/.env (the same file the market system uses).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import socket
import sys
from contextlib import contextmanager
from pathlib import Path

AUTOTRADE = Path(__file__).resolve().parents[1]
RCSTOCK = AUTOTRADE.parent
sys.path.insert(0, str(AUTOTRADE))
from envfile import MAIN_ENV, read as read_env  # noqa: E402  (autotrade\.env - the first source)

OLD_ENV_FILES = [RCSTOCK / "market" / ".env", AUTOTRADE / "terminal" / ".env"]   # still read, after everything else
ENV_FILES = [MAIN_ENV] + OLD_ENV_FILES

COMMANDS = ("new", "verify", "enter", "stop", "exit")
STATES = ("draft", "verified", "invalid", "entering", "in_position", "exiting", "closed", "failed")
# which command the trader may send in each state
ALLOWED = {
    "draft": {"new", "verify", "enter"},
    "invalid": {"new", "verify", "enter"},
    "verified": {"new", "verify", "enter"},
    "failed": {"new", "verify", "enter"},
    "entering": {"exit"},
    "in_position": {"exit"},
    "exiting": set(),
    "closed": set(),
}
EDITABLE = {"draft", "invalid", "verified", "failed"}          # definition JSON can be changed
DELETABLE = {"draft", "invalid", "verified", "failed", "closed"}


class DBError(Exception):
    pass


# ------------------------------------------------------------------ settings / credentials
def _read_env_file(path: Path) -> dict[str, str]:
    out = {}
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith(("#", "::")) or line[:4].upper() == "REM ":
                continue
            if line[:4].upper() == "SET ":
                line = line[4:].strip()
            k, sep, v = line.partition("=")
            if sep and k.strip():
                out[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return out


def _windows_var(name: str) -> str:
    """User / system environment variable straight from the registry (set with setx or System Properties)."""
    if sys.platform != "win32":
        return ""
    import winreg
    for root, sub in ((winreg.HKEY_CURRENT_USER, r"Environment"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, sub) as k:
                v, _ = winreg.QueryValueEx(k, name)
                if str(v).strip():
                    return os.path.expandvars(str(v).strip())
        except OSError:
            continue
    return ""


def setting(name: str, default: str = "") -> str:
    """autotrade/.env FIRST -> environment -> Windows user/system variable -> market/.env -> terminal/.env.
    Read again on every call, so an edit to the .env file is picked up without a restart."""
    v = read_env(MAIN_ENV).get(name, "") or os.environ.get(name, "").strip() or _windows_var(name)
    if v:
        return v
    for f in OLD_ENV_FILES:
        v = _read_env_file(f).get(name, "")
        if v:
            return v
    return default


BREEZE_VARS = ("BREEZE_API_KEY", "BREEZE_API_SECRET", "BREEZE_SESSION_TOKEN")


def breeze_credentials(db: "DB | None" = None) -> dict:
    """The freshest ICICI login for a process that runs all day (the dealer). Read again every time.

    Session token, first found wins:
      1. a token pasted in the Trader today        (td_control breeze_token; yesterday's is ignored)
      2. autotrade/.env                            (the main settings file)
      3. Windows user / system variable            (setx - read live from the registry)
      4. market/.env, terminal/.env                (older files)
      5. this process's environment                (a SET typed before the dealer started - may be old)
    Key and secret: 2 to 5 in the same order.
    """
    out = {}
    main = read_env(MAIN_ENV)
    files = [("market/.env" if f.parent.name == "market" else "terminal/.env", _read_env_file(f)) for f in OLD_ENV_FILES]
    for var in BREEZE_VARS:
        val, src = "", ""
        if var == "BREEZE_SESSION_TOKEN" and db is not None:
            try:
                ctl = db.control()
                at = ctl.get("breeze_token_at") or ""
                if ctl.get("breeze_token") and at[:10] == dt.date.today().isoformat():
                    val, src = ctl["breeze_token"], f"trader ({at[11:16]})"
            except Exception:  # noqa: BLE001
                pass
        if not val and main.get(var):
            val, src = main[var], "autotrade/.env"
        if not val:
            v = _windows_var(var)
            if v:
                val, src = v, "Windows variable"
        if not val:
            for name, vals in files:
                if vals.get(var):
                    val, src = vals[var], name
                    break
        if not val and os.environ.get(var, "").strip():
            val, src = os.environ[var].strip(), "environment (from start-up)"
        out[var] = (val, src)
    return {"key": out["BREEZE_API_KEY"][0], "secret": out["BREEZE_API_SECRET"][0],
            "token": out["BREEZE_SESSION_TOKEN"][0], "token_source": out["BREEZE_SESSION_TOKEN"][1],
            "key_source": out["BREEZE_API_KEY"][1]}


def mask(v: str) -> str:
    return "" if not v else ("…" + v[-3:] if len(v) > 4 else "•" * len(v))


def db_config() -> dict:
    return {"host": setting("DB_HOST", "localhost"), "port": int(setting("DB_PORT", "3306")),
            "user": setting("DB_USER", "raxst"), "password": setting("DB_PASS", ""),
            "database": setting("DB_NAME", "rcstock")}


def now() -> dt.datetime:
    return dt.datetime.now().replace(microsecond=0)


def jdump(v) -> str | None:
    return None if v is None else json.dumps(v, default=str, ensure_ascii=False)


def jload(s):
    if s in (None, ""):
        return None
    return json.loads(s) if isinstance(s, str) else s


SCHEMA = [
    """CREATE TABLE IF NOT EXISTS td_trade (
      tcode           VARCHAR(40)   NOT NULL PRIMARY KEY,
      description     TEXT          NOT NULL COMMENT 'what you typed - kept as entered',
      account         VARCHAR(8)    NOT NULL DEFAULT 'ic' COMMENT 'ic (ICICI) | dhan',
      def_json        LONGTEXT      NOT NULL COMMENT 'trade definition the dealer reads; editable until the trade is entered',
      exec_json       LONGTEXT      NULL     COMMENT 'written by the dealer: verify, entry orders, position, exit',
      command         VARCHAR(8)    NOT NULL DEFAULT 'new' COMMENT 'new | verify | enter | stop | exit',
      command_status  VARCHAR(8)    NOT NULL DEFAULT 'done' COMMENT 'pending | working | done | failed',
      state           VARCHAR(12)   NOT NULL DEFAULT 'draft' COMMENT 'draft | verified | invalid | entering | in_position | exiting | closed | failed',
      message         VARCHAR(500)  NULL     COMMENT 'last word from the dealer',
      mode            VARCHAR(6)    NULL     COMMENT 'dealer mode that entered it: sim | paper | live',
      pnl             DECIMAL(14,2) NULL     COMMENT 'realised P&L once closed, open P&L while in position',
      def_rev         INT UNSIGNED  NOT NULL DEFAULT 1 COMMENT '+1 on every definition edit',
      command_at      DATETIME      NULL,
      command_done_at DATETIME      NULL,
      created_at      DATETIME      DEFAULT CURRENT_TIMESTAMP,
      updated_at      DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
      KEY ix_td_state (state),
      KEY ix_td_cmd (command_status)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS td_event (
      id       BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
      tcode    VARCHAR(40)  NULL,
      at       DATETIME(3)  NOT NULL,
      source   VARCHAR(8)   NOT NULL COMMENT 'trader | dealer',
      kind     VARCHAR(12)  NOT NULL COMMENT 'create | edit | command | verify | order | fill | exit | info | warn | error',
      message  TEXT         NOT NULL,
      data     LONGTEXT     NULL,
      KEY ix_tde_tcode (tcode, id),
      KEY ix_tde_at (at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS td_dealer (
      dealer_id   VARCHAR(20)  NOT NULL PRIMARY KEY,
      pid         INT          NULL,
      host        VARCHAR(60)  NULL,
      mode        VARCHAR(6)   NULL,
      interval_s  INT          NULL,
      started_at  DATETIME     NULL,
      beat_at     DATETIME     NULL,
      stopped_at  DATETIME     NULL,
      phase       VARCHAR(20)  NULL,
      cycle       BIGINT       NULL,
      brokers     VARCHAR(300) NULL COMMENT 'JSON: login state per broker',
      message     VARCHAR(500) NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS td_snapshot (
      name        VARCHAR(30)  NOT NULL PRIMARY KEY COMMENT 'pos_icici | pos_dhan',
      data        LONGTEXT     NULL COMMENT 'JSON written by the dealer: {at, ok, error, rows}',
      at          DATETIME     NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS td_control (
      ckey        VARCHAR(20)  NOT NULL PRIMARY KEY,
      cval        VARCHAR(100) NULL,
      updated_at  DATETIME     NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


class DB:
    def __init__(self, cfg: dict | None = None):
        self.cfg = cfg or db_config()
        self._inited = False

    # -------------------------------------------------------------- plumbing
    def connect(self):
        try:
            import mysql.connector
        except ImportError as e:
            raise DBError("mysql-connector-python is not installed: pip install mysql-connector-python") from e
        kw = dict(self.cfg, autocommit=False, charset="utf8mb4", use_pure=setting("DB_USE_PURE", "1") != "0",
                  connection_timeout=10)
        try:
            return mysql.connector.connect(**kw)
        except mysql.connector.Error as e:
            if getattr(e, "errno", None) in (1273, 1115) or "collation" in str(e).lower():   # MariaDB 10.4
                return mysql.connector.connect(**kw, collation="utf8mb4_general_ci")
            raise DBError(f"cannot connect to {self.cfg['database']} on {self.cfg['host']}:{self.cfg['port']} "
                          f"as {self.cfg['user']}: {e}") from e

    @contextmanager
    def cur(self, commit=True):
        if not self._inited:
            self._inited = True
            self.init_schema()
        cn = self.connect()
        c = cn.cursor(dictionary=True, buffered=True)
        try:
            yield c
            if commit:
                cn.commit()
        except Exception:
            cn.rollback()
            raise
        finally:
            c.close()
            cn.close()

    def init_schema(self):
        cn = self.connect()
        try:
            c = cn.cursor()
            for s in SCHEMA:
                c.execute(s)
            cn.commit()
        finally:
            cn.close()

    # -------------------------------------------------------------- events
    def event(self, tcode: str | None, source: str, kind: str, message: str, data=None, c=None):
        sql = "INSERT INTO td_event (tcode, at, source, kind, message, data) VALUES (%s,%s,%s,%s,%s,%s)"
        args = (tcode, dt.datetime.now(), source, kind, message[:5000], jdump(data))
        if c is not None:
            c.execute(sql, args)
            return
        with self.cur() as c2:
            c2.execute(sql, args)

    def events(self, tcode: str | None = None, after_id: int = 0, limit: int = 200) -> list[dict]:
        with self.cur(commit=False) as c:
            if tcode:
                c.execute("SELECT * FROM td_event WHERE tcode = %s AND id > %s ORDER BY id DESC LIMIT %s",
                          (tcode, after_id, limit))
            else:
                c.execute("SELECT * FROM td_event WHERE id > %s ORDER BY id DESC LIMIT %s", (after_id, limit))
            rows = c.fetchall()
        for r in rows:
            r["data"] = jload(r["data"])
            r["at"] = r["at"].strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] if r["at"] else None
        return rows

    # -------------------------------------------------------------- trades (trader side)
    @staticmethod
    def _row(r: dict | None) -> dict | None:
        if not r:
            return None
        r = dict(r)
        r["definition"] = jload(r.pop("def_json"))
        r["execution"] = jload(r.pop("exec_json"))
        r["pnl"] = float(r["pnl"]) if r.get("pnl") is not None else None
        for k in ("command_at", "command_done_at", "created_at", "updated_at"):
            if r.get(k):
                r[k] = r[k].strftime("%Y-%m-%d %H:%M:%S")
        r["allowed"] = sorted(ALLOWED.get(r["state"], set()))
        if r["state"] == "exiting" and r["command_status"] == "failed":
            r["allowed"] = ["exit"]                       # an exit that failed can be sent again
        if r["command_status"] in ("pending", "working"):
            # while the dealer is busy: only an exit (or cancelling a command it has not picked up yet),
            # and Stop for an entry that is waiting or placing orders
            busy = ["new"] if r["command_status"] == "pending" else []
            if r["command_status"] == "working" and (r["command"] == "enter" or r["state"] == "entering"):
                busy.append("stop")
            r["allowed"] = busy + (["exit"] if "exit" in r["allowed"] else [])
        r["editable"] = r["state"] in EDITABLE and r["command_status"] not in ("pending", "working")
        r["deletable"] = r["state"] in DELETABLE and r["command_status"] not in ("pending", "working")
        return r

    def trades(self, which: str = "active") -> list[dict]:
        sql = "SELECT * FROM td_trade"
        if which == "active":
            sql += " WHERE state <> 'closed'"
        elif which == "closed":
            sql += " WHERE state = 'closed'"
        sql += " ORDER BY updated_at DESC, tcode"
        with self.cur(commit=False) as c:
            c.execute(sql)
            return [self._row(r) for r in c.fetchall()]

    def trade(self, tcode: str) -> dict | None:
        with self.cur(commit=False) as c:
            c.execute("SELECT * FROM td_trade WHERE tcode = %s", (tcode,))
            return self._row(c.fetchone())

    def exists(self, tcode: str) -> bool:
        with self.cur(commit=False) as c:
            c.execute("SELECT 1 FROM td_trade WHERE tcode = %s", (tcode,))
            return c.fetchone() is not None

    def create(self, tcode: str, description: str, definition: dict) -> dict:
        import mysql.connector
        try:
            with self.cur() as c:
                c.execute("INSERT INTO td_trade (tcode, description, account, def_json, command, command_status, state, message)"
                          " VALUES (%s,%s,%s,%s,'new','done','draft',%s)",
                          (tcode, description, definition["account"], jdump(definition), "created - send Verify when ready"))
                self.event(tcode, "trader", "create", f"created: {description}", definition, c=c)
        except mysql.connector.IntegrityError:
            raise DBError(f"tcode {tcode} already exists - its JSON can be edited, but it cannot be generated again") from None
        return self.trade(tcode)

    def update_definition(self, tcode: str, definition: dict, rev: int) -> dict:
        with self.cur() as c:
            c.execute("SELECT state, command_status, def_rev FROM td_trade WHERE tcode = %s FOR UPDATE", (tcode,))
            r = c.fetchone()
            if not r:
                raise DBError(f"{tcode} not found")
            if r["command_status"] in ("pending", "working"):
                raise DBError(f"{tcode}: the dealer has a command {r['command_status']} - wait for it (or clear a pending one) before editing")
            if r["state"] not in EDITABLE:
                raise DBError(f"{tcode} is {r['state'].replace('_', ' ')} - its definition can no longer be changed")
            if int(rev) != int(r["def_rev"]):
                raise DBError(f"{tcode} was changed meanwhile (revision {r['def_rev']}, you edited {rev}) - reload it")
            c.execute("UPDATE td_trade SET def_json = %s, account = %s, def_rev = def_rev + 1, state = 'draft', "
                      "message = %s WHERE tcode = %s",
                      (jdump(definition), definition["account"], "definition edited - verify again", tcode))
            self.event(tcode, "trader", "edit", f"definition edited (revision {r['def_rev'] + 1}) - verify again", definition, c=c)
        return self.trade(tcode)

    def set_command(self, tcode: str, command: str) -> dict:
        if command not in COMMANDS:
            raise DBError(f"unknown command {command}")
        with self.cur() as c:
            c.execute("SELECT state, command, command_status FROM td_trade WHERE tcode = %s FOR UPDATE", (tcode,))
            r = c.fetchone()
            if not r:
                raise DBError(f"{tcode} not found")
            allowed = self._row({**r, "tcode": tcode, "def_json": "null", "exec_json": None, "pnl": None})["allowed"]
            if command not in allowed:
                raise DBError(f"{tcode} is {r['state'].replace('_', ' ')}"
                              f"{' (dealer busy: ' + r['command'] + ' ' + r['command_status'] + ')' if r['command_status'] in ('pending', 'working') else ''}"
                              f" - allowed now: {', '.join(allowed) or 'nothing'}")
            if command == "new":
                c.execute("UPDATE td_trade SET command = 'new', command_status = 'done', command_at = %s, "
                          "command_done_at = %s, message = %s WHERE tcode = %s",
                          (now(), now(), "command cleared - nothing for the dealer to do", tcode))
            else:
                c.execute("UPDATE td_trade SET command = %s, command_status = 'pending', command_at = %s, "
                          "command_done_at = NULL, message = %s WHERE tcode = %s",
                          (command, now(), f"{command} sent - waiting for the dealer", tcode))
            self.event(tcode, "trader", "command", f"command {command}", c=c)
        return self.trade(tcode)

    def delete(self, tcode: str):
        with self.cur() as c:
            c.execute("SELECT state, command_status FROM td_trade WHERE tcode = %s", (tcode,))
            r = c.fetchone()
            if not r:
                raise DBError(f"{tcode} not found")
            if r["state"] not in DELETABLE or r["command_status"] in ("pending", "working"):
                raise DBError(f"{tcode} is {r['state']} - only draft, verified, invalid, failed or closed trades can be deleted")
            c.execute("DELETE FROM td_trade WHERE tcode = %s", (tcode,))
            self.event(tcode, "trader", "delete", f"deleted (was {r['state']})", c=c)

    # -------------------------------------------------------------- dealer side
    def work(self) -> list[dict]:
        """Trades the dealer must look at: a command waiting or running, or a position to look after."""
        with self.cur(commit=False) as c:
            c.execute("SELECT * FROM td_trade WHERE command_status IN ('pending','working') "
                      "OR state IN ('entering','in_position','exiting') ORDER BY command_at, tcode")
            return [self._row(r) for r in c.fetchall()]

    def claim(self, tcode: str, command: str) -> bool:
        """pending -> working, atomically (only one dealer can pick a command up)."""
        with self.cur() as c:
            c.execute("UPDATE td_trade SET command_status = 'working' WHERE tcode = %s AND command = %s "
                      "AND command_status = 'pending'", (tcode, command))
            return c.rowcount == 1

    def dealer_save(self, tcode: str, *, def_rev: int | None = None, execution=None, state=None, message=None,
                    command_status=None, mode=None, pnl="keep", command=None) -> bool:
        """Write the dealer's view back. def_rev guards against saving a verify for a definition edited meanwhile."""
        sets, args = [], []
        for col, val in (("exec_json", jdump(execution) if execution is not None else None), ("state", state),
                         ("message", message[:500] if message else message), ("command_status", command_status),
                         ("mode", mode), ("command", command)):
            if val is not None:
                sets.append(f"{col} = %s")
                args.append(val)
        if pnl != "keep":
            sets.append("pnl = %s")
            args.append(None if pnl is None else round(float(pnl), 2))
        if command_status in ("done", "failed"):
            sets.append("command_done_at = %s")
            args.append(now())
        if not sets:
            return True
        sql = f"UPDATE td_trade SET {', '.join(sets)} WHERE tcode = %s"
        args.append(tcode)
        if def_rev is not None:
            sql += " AND def_rev = %s"
            args.append(def_rev)
        with self.cur() as c:
            c.execute(sql, args)
            return c.rowcount == 1

    # -------------------------------------------------------------- dealer heartbeat and controls
    def beat(self, dealer_id: str, **f):
        f = {k: (jdump(v) if k == "brokers" else v) for k, v in f.items()}
        f.setdefault("beat_at", now())
        cols = ["dealer_id"] + list(f)
        with self.cur() as c:
            c.execute(f"INSERT INTO td_dealer ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
                      f"ON DUPLICATE KEY UPDATE {', '.join(f'{k} = VALUES({k})' for k in f)}",
                      [dealer_id] + list(f.values()))

    def dealer_status(self, dealer_id: str = "main") -> dict | None:
        with self.cur(commit=False) as c:
            c.execute("SELECT * FROM td_dealer WHERE dealer_id = %s", (dealer_id,))
            r = c.fetchone()
        if not r:
            return None
        r["brokers"] = jload(r.get("brokers")) or {}
        age = (dt.datetime.now() - r["beat_at"]).total_seconds() if r.get("beat_at") else None
        r["beat_age"] = round(age) if age is not None else None
        stale_after = max(30, 3 * int(r.get("interval_s") or 10))
        r["running"] = bool(age is not None and age < stale_after and not r.get("stopped_at"))
        for k in ("started_at", "beat_at", "stopped_at"):
            if r.get(k):
                r[k] = r[k].strftime("%Y-%m-%d %H:%M:%S")
        return r

    def control(self) -> dict[str, str]:
        with self.cur(commit=False) as c:
            c.execute("SELECT ckey, cval FROM td_control")
            return {r["ckey"]: r["cval"] for r in c.fetchall()}

    def set_control(self, key: str, value):
        with self.cur() as c:
            c.execute("INSERT INTO td_control (ckey, cval, updated_at) VALUES (%s,%s,%s) "
                      "ON DUPLICATE KEY UPDATE cval = VALUES(cval), updated_at = VALUES(updated_at)",
                      (key, None if value is None else str(value), now()))

    def save_snapshot(self, name: str, data: dict):
        with self.cur() as c:
            c.execute("INSERT INTO td_snapshot (name, data, at) VALUES (%s,%s,%s) "
                      "ON DUPLICATE KEY UPDATE data = VALUES(data), at = VALUES(at)", (name, jdump(data), now()))

    def snapshot(self, name: str) -> dict | None:
        with self.cur(commit=False) as c:
            c.execute("SELECT data, at FROM td_snapshot WHERE name = %s", (name,))
            r = c.fetchone()
        if not r:
            return None
        d = jload(r["data"]) or {}
        d["saved_at"] = r["at"].strftime("%Y-%m-%d %H:%M:%S") if r.get("at") else None
        return d

    @staticmethod
    def host() -> str:
        return socket.gethostname()[:60]
