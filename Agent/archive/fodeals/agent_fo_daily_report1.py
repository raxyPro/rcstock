import pandas as pd
import numpy as np
from datetime import datetime


# ============================================================
# HARD-CODED INPUTS
# ============================================================
sym = "NIFTY"
oc_file = "nifty_oc.csv"

output_summary_file = "nifty_smart_money_summary.csv"
output_deep_file = "nifty_deep_expiry_analysis.csv"
output_text_report = "nifty_smart_money_report.txt"


# ============================================================
# DISPLAY SETTINGS
# ============================================================
pd.set_option("display.max_columns", None)
pd.set_option("display.width", None)
pd.set_option("display.max_rows", None)


# ============================================================
# 1. READ OPTION CHAIN CSV
# ============================================================
def read_option_chain(file_name, symbol):
    df = pd.read_csv(file_name)

    required_cols = [
        "symbol", "expiry",

        "call_oi_rank",
        "call_oi_chg",
        "call_oi",
        "call_cls",
        "call_high",
        "call_low",
        "call_opn",
        "call_strike",

        "put_oi_rank",
        "put_oi_chg",
        "put_oi",
        "put_cls",
        "put_high",
        "put_low",
        "put_opn",
        "put_strike",
    ]

    missing = [c for c in required_cols if c not in df.columns]

    if missing:
        raise ValueError(f"Missing columns in option-chain CSV: {missing}")

    df = df[df["symbol"] == symbol].copy()

    if df.empty:
        raise ValueError(f"No data found for symbol {symbol}")

    df["expiry"] = pd.to_datetime(df["expiry"]).dt.strftime("%Y-%m-%d")

    numeric_cols = [
        "call_oi_rank", "call_oi_chg", "call_oi",
        "call_cls", "call_high", "call_low", "call_opn", "call_strike",

        "put_oi_rank", "put_oi_chg", "put_oi",
        "put_cls", "put_high", "put_low", "put_opn", "put_strike",
    ]

    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["call_strike", "put_strike"])

    df["strike"] = df["call_strike"]

    return df


# ============================================================
# 2. ADD DERIVED METRICS
# ============================================================
def add_derived_metrics(df):
    df = df.copy()

    df["call_price_move"] = df["call_cls"] - df["call_opn"]
    df["put_price_move"] = df["put_cls"] - df["put_opn"]

    df["call_price_move_pct"] = np.where(
        df["call_opn"] > 0,
        df["call_price_move"] / df["call_opn"] * 100,
        np.nan
    )

    df["put_price_move_pct"] = np.where(
        df["put_opn"] > 0,
        df["put_price_move"] / df["put_opn"] * 100,
        np.nan
    )

    df["call_intraday_range"] = df["call_high"] - df["call_low"]
    df["put_intraday_range"] = df["put_high"] - df["put_low"]

    df["call_close_position"] = np.where(
        df["call_intraday_range"] > 0,
        (df["call_cls"] - df["call_low"]) / df["call_intraday_range"],
        np.nan
    )

    df["put_close_position"] = np.where(
        df["put_intraday_range"] > 0,
        (df["put_cls"] - df["put_low"]) / df["put_intraday_range"],
        np.nan
    )

    df["total_oi"] = df["call_oi"] + df["put_oi"]
    df["total_oi_chg"] = df["call_oi_chg"] + df["put_oi_chg"]

    df["net_oi"] = df["put_oi"] - df["call_oi"]
    df["net_oi_chg"] = df["put_oi_chg"] - df["call_oi_chg"]

    df["pcr_oi"] = np.where(
        df["call_oi"] > 0,
        df["put_oi"] / df["call_oi"],
        np.nan
    )

    df["pcr_chg_oi"] = np.where(
        df["call_oi_chg"] != 0,
        df["put_oi_chg"] / df["call_oi_chg"],
        np.nan
    )

    df["call_buildup_type"] = df.apply(classify_call_buildup, axis=1)
    df["put_buildup_type"] = df.apply(classify_put_buildup, axis=1)

    df["strike_bias"] = df.apply(classify_strike_bias, axis=1)

    return df


# ============================================================
# 3. BUILDUP CLASSIFICATION
# ============================================================
def classify_call_buildup(row):
    price_move = row["call_price_move"]
    oi_chg = row["call_oi_chg"]

    if pd.isna(price_move) or pd.isna(oi_chg):
        return "UNKNOWN"

    if price_move > 0 and oi_chg > 0:
        return "CALL_LONG_BUILDUP"
    elif price_move < 0 and oi_chg > 0:
        return "CALL_SHORT_BUILDUP"
    elif price_move > 0 and oi_chg < 0:
        return "CALL_SHORT_COVERING"
    elif price_move < 0 and oi_chg < 0:
        return "CALL_LONG_UNWINDING"
    else:
        return "CALL_NEUTRAL"


def classify_put_buildup(row):
    price_move = row["put_price_move"]
    oi_chg = row["put_oi_chg"]

    if pd.isna(price_move) or pd.isna(oi_chg):
        return "UNKNOWN"

    if price_move > 0 and oi_chg > 0:
        return "PUT_LONG_BUILDUP"
    elif price_move < 0 and oi_chg > 0:
        return "PUT_SHORT_BUILDUP"
    elif price_move > 0 and oi_chg < 0:
        return "PUT_SHORT_COVERING"
    elif price_move < 0 and oi_chg < 0:
        return "PUT_LONG_UNWINDING"
    else:
        return "PUT_NEUTRAL"


# ============================================================
# 4. STRIKE-LEVEL SMART MONEY BIAS
# ============================================================
def classify_strike_bias(row):
    call_type = row["call_buildup_type"]
    put_type = row["put_buildup_type"]

    call_oi_chg = row["call_oi_chg"]
    put_oi_chg = row["put_oi_chg"]

    call_price_move = row["call_price_move"]
    put_price_move = row["put_price_move"]

    # Strong bearish signals:
    # Call writing + put buying
    if call_type == "CALL_SHORT_BUILDUP" and put_type == "PUT_LONG_BUILDUP":
        return "STRONG_BEARISH"

    # Strong bullish signals:
    # Put writing + call buying
    if put_type == "PUT_SHORT_BUILDUP" and call_type == "CALL_LONG_BUILDUP":
        return "STRONG_BULLISH"

    # Bearish because call writers are aggressive
    if call_type == "CALL_SHORT_BUILDUP" and call_oi_chg > abs(put_oi_chg):
        return "BEARISH_CALL_WRITING"

    # Bullish because put writers are aggressive
    if put_type == "PUT_SHORT_BUILDUP" and put_oi_chg > abs(call_oi_chg):
        return "BULLISH_PUT_WRITING"

    # Short covering on calls can be bullish
    if call_type == "CALL_SHORT_COVERING" and call_price_move > 0:
        return "BULLISH_CALL_SHORT_COVERING"

    # Short covering on puts can be bearish
    if put_type == "PUT_SHORT_COVERING" and put_price_move > 0:
        return "BEARISH_PUT_SHORT_COVERING"

    # Both sides writing generally means range-bound
    if call_type == "CALL_SHORT_BUILDUP" and put_type == "PUT_SHORT_BUILDUP":
        return "RANGE_BUILDUP_BOTH_SIDE_WRITING"

    # Both sides long generally means volatility expansion
    if call_type == "CALL_LONG_BUILDUP" and put_type == "PUT_LONG_BUILDUP":
        return "VOLATILITY_EXPANSION"

    return "NEUTRAL_OR_MIXED"


# ============================================================
# 5. EXPIRY-LEVEL ANALYSIS
# ============================================================
def analyze_expiry(exp_df):
    expiry = exp_df["expiry"].iloc[0]

    total_call_oi = exp_df["call_oi"].sum()
    total_put_oi = exp_df["put_oi"].sum()

    total_call_oi_chg = exp_df["call_oi_chg"].sum()
    total_put_oi_chg = exp_df["put_oi_chg"].sum()

    pcr_oi = total_put_oi / total_call_oi if total_call_oi else np.nan
    pcr_chg_oi = total_put_oi_chg / total_call_oi_chg if total_call_oi_chg else np.nan

    max_call_oi_row = exp_df.sort_values("call_oi", ascending=False).iloc[0]
    max_put_oi_row = exp_df.sort_values("put_oi", ascending=False).iloc[0]

    max_call_chg_row = exp_df.sort_values("call_oi_chg", ascending=False).iloc[0]
    max_put_chg_row = exp_df.sort_values("put_oi_chg", ascending=False).iloc[0]

    strongest_call_unwind_row = exp_df.sort_values("call_oi_chg", ascending=True).iloc[0]
    strongest_put_unwind_row = exp_df.sort_values("put_oi_chg", ascending=True).iloc[0]

    resistance = max_call_oi_row["call_strike"]
    support = max_put_oi_row["put_strike"]

    fresh_resistance = max_call_chg_row["call_strike"]
    fresh_support = max_put_chg_row["put_strike"]

    call_writing_df = exp_df[exp_df["call_buildup_type"] == "CALL_SHORT_BUILDUP"]
    put_writing_df = exp_df[exp_df["put_buildup_type"] == "PUT_SHORT_BUILDUP"]

    call_buying_df = exp_df[exp_df["call_buildup_type"] == "CALL_LONG_BUILDUP"]
    put_buying_df = exp_df[exp_df["put_buildup_type"] == "PUT_LONG_BUILDUP"]

    call_writing_oi = call_writing_df["call_oi_chg"].sum()
    put_writing_oi = put_writing_df["put_oi_chg"].sum()

    call_buying_oi = call_buying_df["call_oi_chg"].sum()
    put_buying_oi = put_buying_df["put_oi_chg"].sum()

    expiry_bias = classify_expiry_bias(
        pcr_oi=pcr_oi,
        pcr_chg_oi=pcr_chg_oi,
        call_writing_oi=call_writing_oi,
        put_writing_oi=put_writing_oi,
        call_buying_oi=call_buying_oi,
        put_buying_oi=put_buying_oi,
        total_call_oi_chg=total_call_oi_chg,
        total_put_oi_chg=total_put_oi_chg,
    )

    smart_money_view = explain_smart_money_view(
        expiry_bias=expiry_bias,
        resistance=resistance,
        support=support,
        fresh_resistance=fresh_resistance,
        fresh_support=fresh_support,
        pcr_oi=pcr_oi,
        pcr_chg_oi=pcr_chg_oi,
        call_writing_oi=call_writing_oi,
        put_writing_oi=put_writing_oi,
        call_buying_oi=call_buying_oi,
        put_buying_oi=put_buying_oi,
    )

    result = {
        "expiry": expiry,

        "total_call_oi": total_call_oi,
        "total_put_oi": total_put_oi,
        "total_call_oi_chg": total_call_oi_chg,
        "total_put_oi_chg": total_put_oi_chg,

        "pcr_oi": pcr_oi,
        "pcr_chg_oi": pcr_chg_oi,

        "max_call_oi_strike_resistance": resistance,
        "max_call_oi": max_call_oi_row["call_oi"],

        "max_put_oi_strike_support": support,
        "max_put_oi": max_put_oi_row["put_oi"],

        "fresh_call_oi_added_strike": fresh_resistance,
        "fresh_call_oi_added": max_call_chg_row["call_oi_chg"],

        "fresh_put_oi_added_strike": fresh_support,
        "fresh_put_oi_added": max_put_chg_row["put_oi_chg"],

        "strongest_call_unwind_strike": strongest_call_unwind_row["call_strike"],
        "strongest_call_unwind": strongest_call_unwind_row["call_oi_chg"],

        "strongest_put_unwind_strike": strongest_put_unwind_row["put_strike"],
        "strongest_put_unwind": strongest_put_unwind_row["put_oi_chg"],

        "call_writing_oi": call_writing_oi,
        "put_writing_oi": put_writing_oi,

        "call_buying_oi": call_buying_oi,
        "put_buying_oi": put_buying_oi,

        "expiry_bias": expiry_bias,
        "smart_money_view": smart_money_view,
    }

    return result


# ============================================================
# 6. EXPIRY BIAS CLASSIFICATION
# ============================================================
def classify_expiry_bias(
    pcr_oi,
    pcr_chg_oi,
    call_writing_oi,
    put_writing_oi,
    call_buying_oi,
    put_buying_oi,
    total_call_oi_chg,
    total_put_oi_chg,
):
    bearish_score = 0
    bullish_score = 0
    range_score = 0
    volatile_score = 0

    # PCR interpretation
    if pd.notna(pcr_oi):
        if pcr_oi > 1.2:
            bullish_score += 1
        elif pcr_oi < 0.8:
            bearish_score += 1
        else:
            range_score += 1

    if pd.notna(pcr_chg_oi):
        if pcr_chg_oi > 1.2:
            bullish_score += 1
        elif pcr_chg_oi < 0.8:
            bearish_score += 1
        else:
            range_score += 1

    # Writing behavior
    if put_writing_oi > call_writing_oi and put_writing_oi > 0:
        bullish_score += 2

    if call_writing_oi > put_writing_oi and call_writing_oi > 0:
        bearish_score += 2

    if call_writing_oi > 0 and put_writing_oi > 0:
        range_score += 1

    # Buying behavior
    if call_buying_oi > put_buying_oi and call_buying_oi > 0:
        bullish_score += 1

    if put_buying_oi > call_buying_oi and put_buying_oi > 0:
        bearish_score += 1

    if call_buying_oi > 0 and put_buying_oi > 0:
        volatile_score += 1

    # Net fresh OI
    if total_put_oi_chg > total_call_oi_chg:
        bullish_score += 1
    elif total_call_oi_chg > total_put_oi_chg:
        bearish_score += 1

    scores = {
        "BULLISH": bullish_score,
        "BEARISH": bearish_score,
        "RANGE_BOUND": range_score,
        "VOLATILE": volatile_score,
    }

    top_bias = max(scores, key=scores.get)
    top_score = scores[top_bias]

    if top_score == 0:
        return "NEUTRAL"

    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    if len(sorted_scores) > 1 and sorted_scores[0][1] == sorted_scores[1][1]:
        return "MIXED"

    return top_bias


# ============================================================
# 7. SMART MONEY EXPLANATION
# ============================================================
def explain_smart_money_view(
    expiry_bias,
    resistance,
    support,
    fresh_resistance,
    fresh_support,
    pcr_oi,
    pcr_chg_oi,
    call_writing_oi,
    put_writing_oi,
    call_buying_oi,
    put_buying_oi,
):
    lines = []

    if expiry_bias == "BULLISH":
        lines.append("Smart money appears bullish.")
        lines.append("Put writers are more active than call writers, suggesting downside protection or support formation.")
    elif expiry_bias == "BEARISH":
        lines.append("Smart money appears bearish.")
        lines.append("Call writers are more active than put writers, suggesting upside resistance or selling pressure.")
    elif expiry_bias == "RANGE_BOUND":
        lines.append("Smart money appears range-bound.")
        lines.append("Both call and put writing are visible, suggesting premium eating and controlled movement.")
    elif expiry_bias == "VOLATILE":
        lines.append("Smart money appears positioned for volatility.")
        lines.append("Long buildup is visible on both sides, suggesting expectation of larger movement.")
    elif expiry_bias == "MIXED":
        lines.append("Smart money view is mixed.")
        lines.append("OI, price movement, and fresh buildup are not aligned clearly.")
    else:
        lines.append("Smart money view is neutral.")

    lines.append(f"Major resistance by call OI is near {resistance}.")
    lines.append(f"Major support by put OI is near {support}.")
    lines.append(f"Fresh call OI addition is strongest near {fresh_resistance}.")
    lines.append(f"Fresh put OI addition is strongest near {fresh_support}.")

    if pd.notna(pcr_oi):
        lines.append(f"OI PCR is {pcr_oi:.2f}.")

    if pd.notna(pcr_chg_oi):
        lines.append(f"Change-in-OI PCR is {pcr_chg_oi:.2f}.")

    lines.append(f"Call writing OI: {call_writing_oi:.0f}.")
    lines.append(f"Put writing OI: {put_writing_oi:.0f}.")
    lines.append(f"Call buying OI: {call_buying_oi:.0f}.")
    lines.append(f"Put buying OI: {put_buying_oi:.0f}.")

    return " ".join(lines)


# ============================================================
# 8. TOP STRIKE DETAILS PER EXPIRY
# ============================================================
def build_deep_strike_analysis(df):
    rows = []

    for expiry, exp_df in df.groupby("expiry"):
        exp_df = exp_df.copy()

        top_total_oi = exp_df.sort_values("total_oi", ascending=False).head(5)
        top_total_oi_chg = exp_df.sort_values("total_oi_chg", ascending=False).head(5)
        top_call_writing = exp_df[exp_df["call_buildup_type"] == "CALL_SHORT_BUILDUP"] \
            .sort_values("call_oi_chg", ascending=False).head(5)
        top_put_writing = exp_df[exp_df["put_buildup_type"] == "PUT_SHORT_BUILDUP"] \
            .sort_values("put_oi_chg", ascending=False).head(5)
        top_bullish = exp_df[exp_df["strike_bias"].str.contains("BULLISH", na=False)] \
            .sort_values("net_oi_chg", ascending=False).head(5)
        top_bearish = exp_df[exp_df["strike_bias"].str.contains("BEARISH", na=False)] \
            .sort_values("net_oi_chg", ascending=True).head(5)

        for tag, part in [
            ("TOP_TOTAL_OI", top_total_oi),
            ("TOP_TOTAL_OI_CHANGE", top_total_oi_chg),
            ("TOP_CALL_WRITING", top_call_writing),
            ("TOP_PUT_WRITING", top_put_writing),
            ("TOP_BULLISH_STRIKES", top_bullish),
            ("TOP_BEARISH_STRIKES", top_bearish),
        ]:
            for _, r in part.iterrows():
                rows.append({
                    "expiry": expiry,
                    "section": tag,
                    "strike": r["strike"],

                    "call_oi": r["call_oi"],
                    "call_oi_chg": r["call_oi_chg"],
                    "call_price_move": r["call_price_move"],
                    "call_buildup_type": r["call_buildup_type"],

                    "put_oi": r["put_oi"],
                    "put_oi_chg": r["put_oi_chg"],
                    "put_price_move": r["put_price_move"],
                    "put_buildup_type": r["put_buildup_type"],

                    "pcr_oi": r["pcr_oi"],
                    "pcr_chg_oi": r["pcr_chg_oi"],
                    "net_oi": r["net_oi"],
                    "net_oi_chg": r["net_oi_chg"],
                    "strike_bias": r["strike_bias"],
                })

    return pd.DataFrame(rows)


# ============================================================
# 9. TEXT REPORT
# ============================================================
def build_text_report(summary_df, deep_df):
    lines = []

    lines.append("============================================================")
    lines.append("NIFTY DEEP OPTION CHAIN SMART MONEY REPORT")
    lines.append("============================================================")
    lines.append(f"Generated at : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Input file   : {oc_file}")
    lines.append(f"Symbol       : {sym}")
    lines.append("============================================================")
    lines.append("")

    for _, row in summary_df.iterrows():
        expiry = row["expiry"]

        lines.append("")
        lines.append("------------------------------------------------------------")
        lines.append(f"EXPIRY: {expiry}")
        lines.append("------------------------------------------------------------")
        lines.append(f"Expiry Bias                  : {row['expiry_bias']}")
        lines.append(f"OI PCR                       : {row['pcr_oi']:.2f}")
        lines.append(f"Change OI PCR                : {row['pcr_chg_oi']:.2f}")
        lines.append(f"Major Resistance Call OI     : {row['max_call_oi_strike_resistance']}")
        lines.append(f"Major Support Put OI         : {row['max_put_oi_strike_support']}")
        lines.append(f"Fresh Call OI Added Strike   : {row['fresh_call_oi_added_strike']}")
        lines.append(f"Fresh Put OI Added Strike    : {row['fresh_put_oi_added_strike']}")
        lines.append("")
        lines.append("Smart Money View:")
        lines.append(row["smart_money_view"])
        lines.append("")

        exp_deep = deep_df[deep_df["expiry"] == expiry]

        for section in [
            "TOP_CALL_WRITING",
            "TOP_PUT_WRITING",
            "TOP_BULLISH_STRIKES",
            "TOP_BEARISH_STRIKES",
        ]:
            part = exp_deep[exp_deep["section"] == section]

            if part.empty:
                continue

            lines.append(section)
            lines.append("Strike | Call OI Chg | Put OI Chg | Call Move | Put Move | Bias")

            for _, r in part.iterrows():
                lines.append(
                    f"{r['strike']} | "
                    f"{r['call_oi_chg']} | "
                    f"{r['put_oi_chg']} | "
                    f"{r['call_price_move']:.2f} | "
                    f"{r['put_price_move']:.2f} | "
                    f"{r['strike_bias']}"
                )

            lines.append("")

    lines.append("============================================================")
    lines.append("END OF REPORT")
    lines.append("============================================================")

    return "\n".join(lines)


# ============================================================
# 10. MAIN RUNNER
# ============================================================
def run_deep_option_chain_analysis():
    print("\nReading option-chain file...")
    df = read_option_chain(oc_file, sym)

    print("Adding derived metrics...")
    df = add_derived_metrics(df)

    print("Analyzing each expiry...")
    summary_rows = []

    for expiry, exp_df in df.groupby("expiry"):
        result = analyze_expiry(exp_df)
        summary_rows.append(result)

    summary_df = pd.DataFrame(summary_rows)

    deep_df = build_deep_strike_analysis(df)

    summary_df = summary_df.sort_values("expiry")
    deep_df = deep_df.sort_values(["expiry", "section", "strike"])

    summary_df.to_csv(output_summary_file, index=False)
    deep_df.to_csv(output_deep_file, index=False)

    text_report = build_text_report(summary_df, deep_df)

    with open(output_text_report, "w", encoding="utf-8") as f:
        f.write(text_report)

    print("\n============================================================")
    print("DEEP OPTION CHAIN ANALYSIS COMPLETED")
    print("============================================================")
    print(f"Summary CSV     : {output_summary_file}")
    print(f"Deep CSV        : {output_deep_file}")
    print(f"Text Report     : {output_text_report}")
    print("============================================================")

    print("\nSUMMARY PREVIEW")
    print(summary_df[
        [
            "expiry",
            "expiry_bias",
            "pcr_oi",
            "pcr_chg_oi",
            "max_call_oi_strike_resistance",
            "max_put_oi_strike_support",
            "fresh_call_oi_added_strike",
            "fresh_put_oi_added_strike",
        ]
    ].to_string(index=False))

    return summary_df, deep_df


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    run_deep_option_chain_analysis()