import sys
from pathlib import Path

root = Path(sys.argv[1])


def rep(text, old, new, count=1):
    n = text.count(old)
    if n != count:
        raise SystemExit(f"expected {count} match(es), found {n}:\n{old[:200]}")
    return text.replace(old, new)


# ---------------------------------------------------------------- tradedb.py
p = root / "tradedb.py"
s = p.read_text(encoding="utf-8")

s = rep(s, "  tcode           your trade codes: type, status, notes\n",
        "  tcode           your trade codes: type, status, notes\n"
        "                  (each trade row also has its own free-text remark, entered on the Trades tab)\n")

# schema: remark column on both trade tables + pending_tag
s = rep(s, "    order_type      TEXT,\n    tcode           TEXT,\n    raw             TEXT,",
        "    order_type      TEXT,\n    tcode           TEXT,\n    remark          TEXT,                   -- your own note on this trade\n    raw             TEXT,",
        count=1)
s = rep(s, "    settlement_code TEXT,\n    tcode           TEXT,\n",
        "    settlement_code TEXT,\n    tcode           TEXT,\n    remark          TEXT,                   -- your own note on this trade\n")
s = rep(s, "    tcode       TEXT NOT NULL,\n    added_at    TEXT,",
        "    tcode       TEXT NOT NULL,              -- '' when only a remark is waiting\n    remark      TEXT,\n    added_at    TEXT,")

# migration for existing databases
s = rep(s, """            c.executescript(SCHEMA)
""", """            c.executescript(SCHEMA)
            for t in ("ic_trade_fo", "ic_trade_cash", "pending_tag"):     # databases made before remarks existed
                if "remark" not in {r[1] for r in c.execute(f"PRAGMA table_info({t})")}:
                    c.execute(f"ALTER TABLE {t} ADD COLUMN remark TEXT")
""")

# save_trades: apply a pending (imported) tcode and/or remark
s = rep(s, """                    pend = c.execute("SELECT tcode, segment FROM pending_tag WHERE order_id = ? AND segment IN (?, '')",
                                     (r["order_id"], seg)).fetchone()
                    if pend:                                # a tag restored from an export before this trade was fetched
                        c.execute(f"UPDATE {table} SET tcode = ? WHERE order_id = ?", (pend["tcode"], r["order_id"]))
                        c.execute("DELETE FROM pending_tag WHERE order_id = ?", (r["order_id"],))
                        out["tagged_from_import"] = out.get("tagged_from_import", 0) + 1""",
"""                    pend = c.execute("SELECT tcode, remark, segment FROM pending_tag WHERE order_id = ? AND segment IN (?, '')",
                                     (r["order_id"], seg)).fetchone()
                    if pend:                                # a tag / remark restored from an export before this trade was fetched
                        c.execute(f"UPDATE {table} SET tcode = COALESCE(NULLIF(?, ''), tcode), remark = COALESCE(NULLIF(?, ''), remark) "
                                  "WHERE order_id = ?", (pend["tcode"] or "", pend["remark"] or "", r["order_id"]))
                        c.execute("DELETE FROM pending_tag WHERE order_id = ?", (r["order_id"],))
                        if pend["tcode"]:
                            out["tagged_from_import"] = out.get("tagged_from_import", 0) + 1
                        if pend["remark"]:
                            out["remarks_from_import"] = out.get("remarks_from_import", 0) + 1""")

# set_remark method after assign()
s = rep(s, """                n += c.execute(f"UPDATE {t} SET tcode = ?, updated_at = ? WHERE order_id = ?", (code, ts, oid)).rowcount
        self.backup()
        return n
""", """                n += c.execute(f"UPDATE {t} SET tcode = ?, updated_at = ? WHERE order_id = ?", (code, ts, oid)).rowcount
        self.backup()
        return n

    def set_remark(self, segment: str, order_id: str, remark: str | None) -> str | None:
        \"\"\"Save your remark on one trade ('' / None clears it). Returns the saved text.\"\"\"
        remark = " ".join(str(remark or "").split()) or None           # one line, no stray spaces
        if remark and len(remark) > 1000:
            raise ValueError("remark is too long (max 1000 characters)")
        t = "ic_trade_fo" if segment == "fo" else "ic_trade_cash"
        with self.conn() as c:
            if not c.execute(f"UPDATE {t} SET remark = ?, updated_at = ? WHERE order_id = ?",
                             (remark, now(), str(order_id))).rowcount:
                raise ValueError(f"trade {order_id} is not saved")
        self.backup()
        return remark
""")

# export_mapping: include remark, and trades that have only a remark
s = rep(s, """                for r in c.execute(f"SELECT order_id, tcode, trade_date, {inst} AS instrument, action, quantity, price "
                                   f"FROM {t} WHERE tcode IS NOT NULL AND tcode <> '' ORDER BY trade_date, order_id"):""",
"""                for r in c.execute(f"SELECT order_id, tcode, remark, trade_date, {inst} AS instrument, action, quantity, price "
                                   f"FROM {t} WHERE (tcode IS NOT NULL AND tcode <> '') OR (remark IS NOT NULL AND remark <> '') "
                                   "ORDER BY trade_date, order_id"):""")
s = rep(s, """            pending = [dict(r) for r in c.execute("SELECT segment, order_id, tcode FROM pending_tag")]""",
        """            pending = [dict(r) for r in c.execute("SELECT segment, order_id, tcode, remark FROM pending_tag")]""")

# import_mapping
s = rep(s, """        res = {"tcodes_created": 0, "tagged": 0, "same": 0, "conflicts": 0, "overwritten": 0, "pending": 0, "bad_rows": 0}""",
        """        res = {"tcodes_created": 0, "tagged": 0, "same": 0, "conflicts": 0, "overwritten": 0, "pending": 0, "bad_rows": 0,
               "remarks": 0, "remark_conflicts": 0}""")
s = rep(s, """                oid, code = str(row.get("order_id") or "").strip(), str(row.get("tcode") or "").strip()
                if not oid or not code:
                    res["bad_rows"] += 1
                    continue
                code = ensure(code)""",
"""                oid, code = str(row.get("order_id") or "").strip(), str(row.get("tcode") or "").strip()
                remark = " ".join(str(row.get("remark") or "").split())
                if not oid or not (code or remark):
                    res["bad_rows"] += 1
                    continue
                code = ensure(code) if code else ''""")
s = rep(s, """                for t in tables:
                    r = c.execute(f"SELECT tcode FROM {t} WHERE order_id = ?", (oid,)).fetchone()
                    if r is not None:
                        hit = (t, r["tcode"])
                        break
                if hit is None:
                    c.execute("INSERT INTO pending_tag(segment, order_id, tcode, added_at) VALUES (?,?,?,?) "
                              "ON CONFLICT(segment, order_id) DO UPDATE SET tcode = excluded.tcode", (seg, oid, code, ts))
                    res["pending"] += 1
                    continue
                t, cur = hit
                if (cur or "").lower() == code.lower():""",
"""                for t in tables:
                    r = c.execute(f"SELECT tcode, remark FROM {t} WHERE order_id = ?", (oid,)).fetchone()
                    if r is not None:
                        hit = (t, r["tcode"], r["remark"])
                        break
                if hit is None:
                    c.execute("INSERT INTO pending_tag(segment, order_id, tcode, remark, added_at) VALUES (?,?,?,?,?) "
                              "ON CONFLICT(segment, order_id) DO UPDATE SET tcode = COALESCE(NULLIF(excluded.tcode, ''), tcode), "
                              "remark = COALESCE(NULLIF(excluded.remark, ''), remark)", (seg, oid, code, remark or None, ts))
                    res["pending"] += 1
                    continue
                t, cur, cur_rm = hit
                if remark and remark != (cur_rm or ""):
                    if cur_rm and not overwrite:
                        res["remark_conflicts"] += 1
                    else:
                        c.execute(f"UPDATE {t} SET remark = ?, updated_at = ? WHERE order_id = ?", (remark, ts, oid))
                        res["remarks"] += 1
                if not code:
                    continue
                if (cur or "").lower() == code.lower():""")

# export_text
s = rep(s, """    EXPORT_COLS = ["order_id", "segment", "tcode", "trade_date", "instrument", "action", "quantity", "price",
                   "tcode_type", "tcode_status", "tcode_notes"]""",
        """    EXPORT_COLS = ["order_id", "segment", "tcode", "trade_date", "instrument", "action", "quantity", "price",
                   "tcode_type", "tcode_status", "tcode_notes", "remark"]""")
s = rep(s, """        rows += [{"order_id": p["order_id"], "segment": p["segment"], "tcode": p["tcode"], "instrument": "(not fetched yet)"}
                 for p in m["pending"]]""",
        """        rows += [{"order_id": p["order_id"], "segment": p["segment"], "tcode": p["tcode"], "remark": p.get("remark") or "",
                  "instrument": "(not fetched yet)"} for p in m["pending"]]""")
s = rep(s, """                     "# order_id<TAB>tcode<TAB>segment<TAB>trade_date<TAB>instrument  - import reads the first three columns",""",
        """                     "# order_id<TAB>tcode<TAB>segment<TAB>trade_date<TAB>instrument<TAB>remark  - import reads columns 1-3 and 6",""")
s = rep(s, """            lines += [f"{r['order_id']}\\t{r['tcode']}\\t{r.get('segment', '')}\\t{r.get('trade_date', '')}\\t{r.get('instrument', '')}"
                      for r in rows]""",
        """            lines += [f"{r['order_id']}\\t{r.get('tcode') or ''}\\t{r.get('segment', '')}\\t{r.get('trade_date', '')}\\t{r.get('instrument', '')}"
                      f"\\t{' '.join(str(r.get('remark') or '').split())}" for r in rows]""")

# parse_mapping (txt)
s = rep(s, """                if len(parts) >= 2:
                    trades.append({"order_id": parts[0], "tcode": parts[1], "segment": parts[2] if len(parts) > 2 else ""})""",
        """                if len(parts) >= 2:
                    trades.append({"order_id": parts[0], "tcode": parts[1], "segment": parts[2] if len(parts) > 2 else "",
                                   "remark": parts[5] if len(parts) > 5 and "\\t" in line else ""})""")

p.write_text(s, encoding="utf-8")

# ---------------------------------------------------------------- app.py
p = root / "app.py"
s = p.read_text(encoding="utf-8")
s = rep(s, """# ------------------------------------------------------------------ trade analysis (tcodes)""",
        """@app.post("/api/trades/remark")
def trade_remark():
    b = body()
    if not b.get("order_id"):
        raise ApiError("order_id is required")
    return done({"remark": svc.db.set_remark(str(b.get("segment") or "fo"), str(b["order_id"]), b.get("remark"))})


# ------------------------------------------------------------------ trade analysis (tcodes)""")
p.write_text(s, encoding="utf-8")
print("backend patched")
