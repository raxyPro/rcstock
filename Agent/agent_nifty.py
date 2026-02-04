import agent_sql as asql
import calendar
import pandas as pd

MONTH_EXP_LIST = ["2026-01-27", "2026-02-24"]
month_exp=['2026-01-27','2026-02-24']
def _format_top_strikes(rows, n=2):
    out = []
    for i in range(n):
        if i < len(rows):
            r = rows[i]
            if isinstance(r, dict):
                out.append((r.get("stk"), r.get("oi")))
            else:
                out.append((r[0], r[1]) if len(r) >= 2 else (None, None))
        else:
            out.append((None, None))
    return out


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, (int, float)) and float(v).is_integer():
        return str(int(v))
    return str(v)


def _last_tuesday(d):
    last_day = calendar.monthrange(d.year, d.month)[1]
    cur = d.replace(day=last_day)
    while cur.weekday() != 1:
        cur = cur.replace(day=cur.day - 1)
    return cur


def _select_month_exp(d, month_exp_list):
    exp_dates = [pd.to_datetime(x).date() for x in (month_exp_list or [])]
    exp_dates = sorted(exp_dates)
    for exp in exp_dates:
        if d <= exp:
            return exp
    return exp_dates[-1] if exp_dates else _last_tuesday(d)


def _get_top_oi_monthly(conn, dt, month_exp_list=None):
    monthly_exp = _select_month_exp(dt, month_exp_list or MONTH_EXP_LIST)
    cur = conn.cursor(dictionary=True)
    sql = """
        SELECT stk, opt, SUM(oi) oi, SUM(chg_oi) chg_oi
        FROM tblfo
        WHERE dt=%s AND sym='NIFTY' AND opt IN ('CE','PE') AND expdt=%s
        GROUP BY stk, opt
        ORDER BY opt, oi DESC
    """
    cur.execute(sql, (dt, monthly_exp))
    rows = cur.fetchall()
    cur.close()

    ce_rows = [r for r in rows if r["opt"] == "CE"]
    pe_rows = [r for r in rows if r["opt"] == "PE"]

    def _max_min_chg(rws):
        if not rws:
            return (None, None), (None, None)
        max_row = max(rws, key=lambda r: float(r["chg_oi"] or 0))
        min_row = min(rws, key=lambda r: float(r["chg_oi"] or 0))
        return (max_row.get("stk"), max_row.get("chg_oi")), (min_row.get("stk"), min_row.get("chg_oi"))

    ce_gain, ce_loss = _max_min_chg(ce_rows)
    pe_gain, pe_loss = _max_min_chg(pe_rows)

    return (
        monthly_exp,
        _format_top_strikes(ce_rows, 2),
        _format_top_strikes(pe_rows, 2),
        ce_gain,
        ce_loss,
        pe_gain,
        pe_loss,
    )


def nifty_fo_today(dt, conn):
    cur = conn.cursor(dictionary=True)

    # -------------------------
    # 1. NIFTY SPOT (tblyahoo)
    # -------------------------
    cur.execute(
        """
        SELECT dt, opn, hgh, low, cls
        FROM tblyahoo
        WHERE sym='NIFTY' AND dt=%s
        """,
        (dt,),
    )
    nifty = cur.fetchone()

    if not nifty:
        cur.close()
        return f"No NIFTY data available for {dt}"

    opn, hgh, low, cls = nifty["opn"], nifty["hgh"], nifty["low"], nifty["cls"]

    # Previous close
    cur.execute(
        """
        SELECT cls FROM tblyahoo
        WHERE sym='NIFTY' AND dt < %s
        ORDER BY dt DESC LIMIT 1
        """,
        (dt,),
    )
    prev = cur.fetchone()
    pcls = prev["cls"] if prev else None

    # --- Gap analysis ---
    gap_text = "flat open"
    gap_pct = None
    if pcls:
        gap_pct = ((opn - pcls) / pcls) * 100
        if gap_pct > 0.3:
            gap_text = "gap-up opening"
        elif gap_pct < -0.3:
            gap_text = "gap-down opening"

    # --- Intraday behaviour ---
    range_pct = ((hgh - low) / opn) * 100
    if range_pct > 1.2:
        day_type = "highly volatile session"
    elif abs(cls - opn) / opn > 0.5 / 100:
        day_type = "directional trending day"
    else:
        day_type = "range-bound session"

    bias = "bullish"
    if cls < opn:
        bias = "bearish"

    # -------------------------
    # 2. Nifty summary (top section)
    # -------------------------
    open_line = f"Nifty Open: {gap_text}"
    if gap_pct is not None and pcls is not None:
        open_line += f" | Open {opn:.2f} vs Prev Close {pcls:.2f} ({gap_pct:+.2f}%)"
    else:
        open_line += f" | Open {opn:.2f}"

    movement_line = (
        f"Nifty Movement: {day_type} | Range {low:.2f} to {hgh:.2f} "
        f"({range_pct:.2f}%)"
    )

    close_chg = cls - opn
    close_pct = (close_chg / opn) * 100 if opn else 0
    final_line = (
        f"Final Movement: Close {cls:.2f} vs Open {opn:.2f} "
        f"({close_chg:+.2f}, {close_pct:+.2f}%) | Bias {bias}"
    )

    summary = "\n".join([open_line, movement_line, final_line])

    # -------------------------
    # 3. OPTION OI (tblfo) per expiry (daily df)
    # -------------------------
    cur.execute(
        """
        SELECT expdt, stk, opt, SUM(oi) oi, SUM(chg_oi) chg_oi
        FROM tblfo
        WHERE dt=%s AND sym='NIFTY' AND opt IN ('CE','PE')
        GROUP BY expdt, stk, opt
        ORDER BY expdt ASC
        """,
        (dt,),
    )
    oi_rows = cur.fetchall()
    cur.close()

    by_exp = {}
    for r in oi_rows:
        exp = r["expdt"]
        opt = r["opt"]
        by_exp.setdefault(exp, {"CE": [], "PE": []})
        by_exp[exp][opt].append(r)

    df_cols = [
        "exp",
        "ce_top",
        "pe_top",
        "ce_top_2",
        "pe_top_2",
        "ce_gn",
        "ce_ls",
        "pe_gn",
        "pe_ls",
    ]
    df_rows = []
    kept_exps = []
    for exp in sorted(by_exp.keys()):
        ce_rows = sorted(by_exp[exp]["CE"], key=lambda r: float(r["oi"] or 0), reverse=True)
        pe_rows = sorted(by_exp[exp]["PE"], key=lambda r: float(r["oi"] or 0), reverse=True)
        ce_top_oi = float(ce_rows[0]["oi"] or 0) if ce_rows else 0.0
        pe_top_oi = float(pe_rows[0]["oi"] or 0) if pe_rows else 0.0
        if ce_top_oi <= 100000 or pe_top_oi <= 100000:
            continue
        kept_exps.append(exp)
        ce_top = _format_top_strikes(ce_rows, 2)
        pe_top = _format_top_strikes(pe_rows, 2)

        def _max_min_chg(rws):
            if not rws:
                return (None, None), (None, None)
            max_row = max(rws, key=lambda r: float(r["chg_oi"] or 0))
            min_row = min(rws, key=lambda r: float(r["chg_oi"] or 0))
            return (max_row.get("stk"), max_row.get("chg_oi")), (min_row.get("stk"), min_row.get("chg_oi"))

        ce_gain, ce_loss = _max_min_chg(ce_rows)
        pe_gain, pe_loss = _max_min_chg(pe_rows)

        row = {
            "exp": exp.strftime("%Y-%m-%d") if hasattr(exp, "strftime") else str(exp),
            "ce_top": _fmt(ce_top[0][0]),
            "pe_top": _fmt(pe_top[0][0]),
            "ce_top_2": _fmt(ce_top[1][0]),
            "pe_top_2": _fmt(pe_top[1][0]),
            "ce_gn": _fmt(ce_gain[0]),
            "ce_ls": _fmt(ce_loss[0]),
            "pe_gn": _fmt(pe_gain[0]),
            "pe_ls": _fmt(pe_loss[0]),
        }
        df_rows.append(row)

    df = pd.DataFrame(df_rows, columns=df_cols)

    # -------------------------
    # 4. Top performers by PL (per expiry, OTM only)
    # -------------------------
    performers = []
    if kept_exps:
        cur2 = conn.cursor(dictionary=True)
        cur2.execute(
            """
            SELECT expdt, cont, opt, stk, pl
            FROM tblfo
            WHERE dt=%s AND sym='NIFTY' AND expdt IN ({})
            """.format(",".join(["%s"] * len(kept_exps))),
            (dt, *kept_exps),
        )
        perf_rows = cur2.fetchall()
        cur2.close()

        by_exp_pl = {}
        for r in perf_rows:
            exp = r["expdt"]
            by_exp_pl.setdefault(exp, []).append(r)

        for exp in kept_exps:
            rows = [r for r in by_exp_pl.get(exp, []) if r.get("pl") is not None]
            if not rows:
                continue

            cash_open = opn
            ce_rows = [r for r in rows if (r.get("opt") == "CE")]
            pe_rows = [r for r in rows if (r.get("opt") == "PE")]

            if cash_open is not None:
                ce_rows = [r for r in ce_rows if r.get("stk") is not None and float(r["stk"]) > float(cash_open)]
                pe_rows = [r for r in pe_rows if r.get("stk") is not None and float(r["stk"]) < float(cash_open)]

            ce_top3 = sorted(ce_rows, key=lambda r: float(r["pl"] or 0), reverse=True)[:3]
            ce_bot3 = sorted(ce_rows, key=lambda r: float(r["pl"] or 0))[:3]
            pe_top3 = sorted(pe_rows, key=lambda r: float(r["pl"] or 0), reverse=True)[:3]
            pe_bot3 = sorted(pe_rows, key=lambda r: float(r["pl"] or 0))[:3]

            def _fmt_contract(r):
                stk = _fmt(r.get("stk"))
                opt = r.get("opt") or ""
                pl = float(r.get("pl") or 0)
                return f"{stk}{opt}({pl:+.0f})"

            exp_txt = exp.strftime("%Y-%m-%d") if hasattr(exp, "strftime") else str(exp)
            performers.append(f"Expiry {exp_txt}")
            performers.append("Top 3 OTM CE by PL:")
            for i, r in enumerate(ce_top3, 1):
                performers.append(f"{i}. {_fmt_contract(r)}")
            performers.append("Bottom 3 OTM CE by PL:")
            for i, r in enumerate(ce_bot3, 1):
                performers.append(f"{i}. {_fmt_contract(r)}")
            performers.append("Top 3 OTM PE by PL:")
            for i, r in enumerate(pe_top3, 1):
                performers.append(f"{i}. {_fmt_contract(r)}")
            performers.append("Bottom 3 OTM PE by PL:")
            for i, r in enumerate(pe_bot3, 1):
                performers.append(f"{i}. {_fmt_contract(r)}")

    performers_text = "\n".join(performers) if performers else "No PL data available for top performers"
    return summary, df, performers_text


def nifty_fo_week(dt, conn, month_exp_list=None):
    cur = conn.cursor(dictionary=True)
    cur.execute(
        """
        SELECT dt, cls
        FROM tblyahoo
        WHERE sym='NIFTY' AND dt <= %s
        ORDER BY dt DESC
        LIMIT 8
        """,
        (dt,),
    )
    rows = cur.fetchall()
    cur.close()

    if len(rows) < 2:
        return "Not enough NIFTY data to compute weekly movement"

    rows = list(reversed(rows))
    rows = rows[-8:]

    df_cols = [
        "dt",
        "exp",
        "mv",
        "ce_top",
        "pe_top",
        "ce_top_2",
        "pe_top_2",
        "ce_gn",
        "ce_ls",
        "pe_gn",
        "pe_ls",
    ]
    df_rows = []
    for i in range(1, len(rows)):
        d = rows[i]["dt"]
        prev_cls = rows[i - 1]["cls"]
        cur_cls = rows[i]["cls"]
        nifty_move = (cur_cls - prev_cls) if prev_cls is not None else None

        exp_dt, ce_top, pe_top, ce_gain, ce_loss, pe_gain, pe_loss = _get_top_oi_monthly(conn, d, month_exp_list)
        ce = _format_top_strikes(ce_top, 2)
        pe = _format_top_strikes(pe_top, 2)

        row = {
            "dt": d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d),
            "exp": exp_dt.strftime("%Y-%m-%d") if hasattr(exp_dt, "strftime") else str(exp_dt),
            "mv": f"{nifty_move:.2f}" if nifty_move is not None else "",
            "ce_top": _fmt(ce[0][0]),
            "pe_top": _fmt(pe[0][0]),
            "ce_top_2": _fmt(ce[1][0]),
            "pe_top_2": _fmt(pe[1][0]),
            "ce_gn": _fmt(ce_gain[0]),
            "ce_ls": _fmt(ce_loss[0]),
            "pe_gn": _fmt(pe_gain[0]),
            "pe_ls": _fmt(pe_loss[0]),
        }
        df_rows.append(row)

    df = pd.DataFrame(df_rows, columns=df_cols)
    return df


def analyze_nifty_day(dt, conn):
    return nifty_fo_today(dt, conn)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python agent_nifty.py <YYYY-MM-DD> <today|week>")
        raise SystemExit(1)
    dt = sys.argv[1]
    mode = sys.argv[2].lower()

    conn = asql.getConn()
    if mode == "week":
        print(nifty_fo_week(dt, conn))
    else:
        summary, df, performers_text = nifty_fo_today(dt, conn)
        print(summary)
        print(df)
        print(performers_text)
