import agent_sql as asql


def analyze_nifty_day(dt, conn):
    cur = conn.cursor(dictionary=True)

    # -------------------------
    # 1. NIFTY SPOT (tblyahoo)
    # -------------------------
    cur.execute("""
        SELECT dt, opn, hgh, low, cls
        FROM tblyahoo
        WHERE sym='NIFTY' AND dt=%s
    """, (dt,))
    nifty = cur.fetchone()

    if not nifty:
        return f"No NIFTY data available for {dt}"

    opn, hgh, low, cls = nifty["opn"], nifty["hgh"], nifty["low"], nifty["cls"]

    # Previous close
    cur.execute("""
        SELECT cls FROM tblyahoo
        WHERE sym='NIFTY' AND dt < %s
        ORDER BY dt DESC LIMIT 1
    """, (dt,))
    prev = cur.fetchone()
    pcls = prev["cls"] if prev else None

    # --- Gap analysis ---
    gap_text = "flat open"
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
    # 2. OPTION OI (tblfo)
    # -------------------------
    cur.execute("""
        SELECT stk, opt, SUM(oi) oi
        FROM tblfo
        WHERE dt=%s AND sym='NIFTY'
        GROUP BY stk, opt
        ORDER BY oi DESC
        LIMIT 5
    """, (dt,))
    oi_rows = cur.fetchall()

    call_oi = [r for r in oi_rows if r["opt"] == "CE"]
    put_oi  = [r for r in oi_rows if r["opt"] == "PE"]

    max_ce = call_oi[0] if call_oi else None
    max_pe = put_oi[0] if put_oi else None

    # Sentiment
    sentiment = "neutral"
    if max_ce and max_pe:
        if max_pe["oi"] > max_ce["oi"] * 1.2:
            sentiment = "bullish (strong put writing)"
        elif max_ce["oi"] > max_pe["oi"] * 1.2:
            sentiment = "bearish (heavy call writing)"

    cur.close()

    # -------------------------
    # 3. English Summary
    # -------------------------
    summary = f"""
📈 **NIFTY Daily Market Summary – {dt}**

NIFTY opened with a **{gap_text}**, starting the session near {opn:.2f}.
The index traded between **{low:.2f} and {hgh:.2f}**, indicating a **{day_type}**.
The market closed at **{cls:.2f}**, ending the day with a **{bias} bias**.

📊 **Options Market Insight**
"""

    if max_ce:
        summary += f"- Highest Call OI was seen at **{int(max_ce['stk'])} CE**, indicating resistance near that level.\n"
    if max_pe:
        summary += f"- Highest Put OI was concentrated at **{int(max_pe['stk'])} PE**, suggesting support around this strike.\n"

    summary += f"""
Overall option positioning reflects a **{sentiment} sentiment** for the day,
with traders actively positioning around these key strike levels.
"""

    return summary.strip()
if __name__=="__main__":
    conn = asql.getConn()
    print(analyze_nifty_day("2026-02-02", conn))
