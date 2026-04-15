from __future__ import annotations

import html
import os
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

BASE_DIR = r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading"

REQUIRED_COLUMNS = {
    "ic_sym", "expdt", "stk", "ltp_call", "ltp_put",
    "oi_call", "oi_put", "chnge_oi_call", "chnge_oi_put",
    "totbq_call", "totsq_call", "totbq_put", "totsq_put", "spot_price"
}


@dataclass
class Level:
    strike: float
    oi: float
    change_oi: float


@dataclass
class TradeSetup:
    name: str
    bias: str
    why: str
    condition: str


@dataclass
class AnalysisResult:
    file_name: str
    symbol: str
    instrument_bucket: str
    spot_price: float
    expiry_count: int
    pcr_oi: float
    pcr_change_oi: float
    max_pain_estimate: Optional[float]
    confidence_score: int
    signal_quality: str
    market_posture: str
    dealer_mood: str
    big_money_read: str
    levels: Dict[str, Any]
    positioning: Dict[str, Any]
    recommended_trade: Dict[str, Any]
    trade_setups: List[Dict[str, Any]]
    notes: List[str]
    raw_call_resistance: List[Dict[str, Any]]
    raw_put_support: List[Dict[str, Any]]


class OptionChainAnalyzer:
    def __init__(self, base_dir: str = BASE_DIR) -> None:
        self.base_dir = base_dir

    def load_file(self, file_name: str) -> pd.DataFrame:
        path = os.path.join(self.base_dir, file_name)
        if not os.path.exists(path):
            raise FileNotFoundError(f"File not found: {path}")

        df = pd.read_csv(path)
        missing = REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}")

        numeric_cols = [
            "stk", "ltp_call", "ltp_put", "oi_call", "oi_put",
            "chnge_oi_call", "chnge_oi_put", "totbq_call", "totsq_call",
            "totbq_put", "totsq_put", "spot_price",
        ]
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df = df.dropna(subset=["stk", "spot_price"]).copy()
        df["expdt"] = pd.to_datetime(df["expdt"], format="%d-%b-%Y", errors="coerce")
        df["dist_from_spot"] = (df["stk"] - df["spot_price"]).abs()
        return df

    def _top_levels(self, df: pd.DataFrame, oi_col: str, chg_col: str, top_n: int = 3) -> List[Level]:
        tmp = (
            df.groupby("stk", as_index=False)[[oi_col, chg_col]]
            .sum()
            .sort_values([oi_col, chg_col], ascending=[False, False])
            .head(top_n)
        )
        return [
            Level(float(row.stk), float(getattr(row, oi_col)), float(getattr(row, chg_col)))
            for row in tmp.itertuples(index=False)
        ]

    def _weighted_near_levels(self, df: pd.DataFrame, spot: float) -> Dict[str, Optional[float]]:
        chain = (
            df.groupby("stk", as_index=False)[["oi_call", "oi_put", "chnge_oi_call", "chnge_oi_put"]]
            .sum()
            .sort_values("stk")
            .copy()
        )
        if chain.empty:
            return {
                "immediate_support": None,
                "major_support": None,
                "immediate_resistance": None,
                "major_resistance": None,
            }

        chain["distance"] = (chain["stk"] - spot).abs()
        step_candidates = np.diff(np.sort(chain["stk"].unique()))
        step = float(np.median(step_candidates[step_candidates > 0])) if np.any(step_candidates > 0) else max(1.0, spot * 0.01)
        decay = max(step * 4, 1.0)
        chain["near_weight"] = np.exp(-chain["distance"] / decay)
        chain["call_score"] = chain["near_weight"] * (chain["oi_call"] + np.maximum(chain["chnge_oi_call"], 0) * 2)
        chain["put_score"] = chain["near_weight"] * (chain["oi_put"] + np.maximum(chain["chnge_oi_put"], 0) * 2)

        supports = chain[chain["stk"] <= spot].sort_values(["put_score", "oi_put"], ascending=[False, False])
        resistances = chain[chain["stk"] >= spot].sort_values(["call_score", "oi_call"], ascending=[False, False])

        immediate_support = float(supports.iloc[0]["stk"]) if not supports.empty else None
        immediate_resistance = float(resistances.iloc[0]["stk"]) if not resistances.empty else None

        major_support = float(chain.sort_values(["oi_put", "chnge_oi_put"], ascending=[False, False]).iloc[0]["stk"])
        major_resistance = float(chain.sort_values(["oi_call", "chnge_oi_call"], ascending=[False, False]).iloc[0]["stk"])

        return {
            "immediate_support": immediate_support,
            "major_support": major_support,
            "immediate_resistance": immediate_resistance,
            "major_resistance": major_resistance,
        }

    def _estimate_max_pain(self, df: pd.DataFrame) -> Optional[float]:
        chain = df.groupby("stk", as_index=False)[["oi_call", "oi_put"]].sum().sort_values("stk")
        strikes = chain["stk"].to_numpy(dtype=float)
        call_oi = chain["oi_call"].to_numpy(dtype=float)
        put_oi = chain["oi_put"].to_numpy(dtype=float)

        if len(strikes) == 0:
            return None

        pain_values = []
        for settle in strikes:
            call_pain = np.maximum(0.0, settle - strikes) * call_oi
            put_pain = np.maximum(0.0, strikes - settle) * put_oi
            pain_values.append((settle, float(call_pain.sum() + put_pain.sum())))

        pain_values.sort(key=lambda x: x[1])
        return pain_values[0][0]

    def _classify_bucket(self, file_name: str, symbol: str, expiry_count: int) -> str:
        name = file_name.lower()
        if "cnxban" in name or "bank" in symbol.lower():
            return "banknifty"
        if "week" in name or expiry_count <= 2:
            return "weekly_index"
        if "apr-to-dec" in name or expiry_count >= 4:
            return "monthly_index"
        return "stock_or_shortdated"

    def _pick_signal_quality(self, confidence: int) -> str:
        if confidence >= 75:
            return "high"
        if confidence >= 55:
            return "moderate"
        return "low to moderate"

    def _trade_setups(self, bucket: str, posture: str, levels: Dict[str, Any], max_pain: Optional[float]) -> List[TradeSetup]:
        s1 = levels.get("immediate_support") or levels.get("major_support")
        r1 = levels.get("immediate_resistance") or levels.get("major_resistance")
        pivot = max_pain or s1 or r1 or 0.0
        setups: List[TradeSetup] = []

        if bucket == "monthly_index":
            setups.append(TradeSetup(
                name=f"Monthly calendar near {pivot:.0f}",
                bias="neutral theta",
                why="Works best when price keeps gravitating toward a magnet strike / max pain area.",
                condition=f"Use while spot holds roughly between {s1:.0f} and {r1:.0f}."
            ))
            setups.append(TradeSetup(
                name="Defined-risk iron condor",
                bias="range-bound",
                why="Suitable when option writers are active on both sides and the market remains inside a contained zone.",
                condition=f"Better if spot remains below {r1:.0f} and above {s1:.0f}."
            ))
            if "bullish" in posture.lower():
                setups.append(TradeSetup(
                    name="Bull put spread",
                    bias="mild bullish",
                    why="Lets you align with support defense without naked downside exposure.",
                    condition=f"Only valid if {s1:.0f} continues to hold."
                ))
            elif "bearish" in posture.lower():
                setups.append(TradeSetup(
                    name="Bear call spread",
                    bias="mild bearish",
                    why="Fits a capped upside structure where calls are being sold overhead.",
                    condition=f"Only valid while spot struggles below {r1:.0f}."
                ))
        elif bucket == "weekly_index":
            setups.append(TradeSetup(
                name=f"Weekly iron fly around {pivot:.0f}",
                bias="weekly range",
                why="Weekly expiry rewards theta when price compresses near a center strike.",
                condition=f"Best when spot oscillates between {s1:.0f} and {r1:.0f}."
            ))
            setups.append(TradeSetup(
                name="Narrow iron condor",
                bias="short premium",
                why="Useful when the weekly range is clear and breakout risk is manageable.",
                condition=f"Prefer when spot keeps rejecting {r1:.0f} and finding bids near {s1:.0f}."
            ))
            if "bullish" in posture.lower():
                setups.append(TradeSetup(
                    name="Bull put spread",
                    bias="weekly bullish",
                    why="Cleaner than naked put selling in short-dated weekly structures.",
                    condition=f"Take only on sustained trade above {s1:.0f}."
                ))
            elif "bearish" in posture.lower():
                setups.append(TradeSetup(
                    name="Bear call spread",
                    bias="weekly bearish",
                    why="Lets you express a capped upside view with limited damage.",
                    condition=f"Take only if price keeps failing below {r1:.0f}."
                ))
        elif bucket == "banknifty":
            setups.append(TradeSetup(
                name="Wide-wing Bank Nifty iron condor",
                bias="neutral high-volatility",
                why="Bank Nifty expands quickly, so defined risk and wider buffers matter.",
                condition=f"Use only if the tape stays between {s1:.0f} and {r1:.0f}."
            ))
            setups.append(TradeSetup(
                name="Directional credit spread",
                bias="conditional",
                why="Better than naked selling when the index is volatile and gap-prone.",
                condition=f"Bullish above {s1:.0f}; bearish below {r1:.0f} depending on the posture shift."
            ))
        else:
            setups.append(TradeSetup(
                name="Defined-risk spread",
                bias="adaptive",
                why="Safer fallback for single-stock or short-dated chains.",
                condition=f"Build around {s1:.0f} support and {r1:.0f} resistance."
            ))
        return setups

    def analyze(self, file_name: str) -> AnalysisResult:
        df = self.load_file(file_name)

        symbol = str(df["ic_sym"].dropna().iloc[0])
        spot = float(df["spot_price"].dropna().median())
        expiry_count = int(df["expdt"].nunique(dropna=True))
        bucket = self._classify_bucket(file_name, symbol, expiry_count)

        total_call_oi = float(df["oi_call"].fillna(0).sum())
        total_put_oi = float(df["oi_put"].fillna(0).sum())
        total_call_chg = float(df["chnge_oi_call"].fillna(0).sum())
        total_put_chg = float(df["chnge_oi_put"].fillna(0).sum())

        pcr_oi = round(total_put_oi / total_call_oi, 3) if total_call_oi else np.nan
        pcr_change_oi = round(total_put_chg / total_call_chg, 3) if total_call_chg else np.nan

        call_resistance = self._top_levels(df, "oi_call", "chnge_oi_call")
        put_support = self._top_levels(df, "oi_put", "chnge_oi_put")
        max_pain = self._estimate_max_pain(df)
        weighted_levels = self._weighted_near_levels(df, spot)

        immediate_support = weighted_levels["immediate_support"] or spot
        immediate_resistance = weighted_levels["immediate_resistance"] or spot
        major_support = weighted_levels["major_support"] or immediate_support
        major_resistance = weighted_levels["major_resistance"] or immediate_resistance

        notes: List[str] = []
        bullish_score = 0
        bearish_score = 0
        confidence = 50

        if pcr_oi >= 1.15:
            bullish_score += 2
            confidence += 10
            notes.append(f"PCR OI {pcr_oi} shows a stronger put base than call base.")
        elif pcr_oi >= 1.0:
            bullish_score += 1
            confidence += 6
            notes.append(f"PCR OI {pcr_oi} is balanced to mildly supportive.")
        elif pcr_oi <= 0.85:
            bearish_score += 2
            confidence += 10
            notes.append(f"PCR OI {pcr_oi} shows heavier call-side positioning.")
        elif pcr_oi < 1.0:
            bearish_score += 1
            confidence += 6
            notes.append(f"PCR OI {pcr_oi} leans slightly defensive / bearish.")
        else:
            notes.append(f"PCR OI {pcr_oi} is broadly balanced.")

        if total_put_chg > total_call_chg and total_put_chg > 0:
            bullish_score += 1
            confidence += 7
            notes.append("Fresh put addition is stronger than fresh call addition.")
        elif total_call_chg > total_put_chg and total_call_chg > 0:
            bearish_score += 1
            confidence += 7
            notes.append("Fresh call addition is stronger than fresh put addition.")
        else:
            confidence -= 4
            notes.append("Fresh open-interest build is mixed, so conviction is moderate.")

        distance_to_support = abs(spot - immediate_support)
        distance_to_resistance = abs(immediate_resistance - spot)
        if distance_to_support < distance_to_resistance:
            bullish_score += 1
            confidence += 5
            notes.append(f"Spot is trading closer to support at {immediate_support:.0f} than resistance at {immediate_resistance:.0f}.")
        elif distance_to_resistance < distance_to_support:
            bearish_score += 1
            confidence += 5
            notes.append(f"Spot is trading closer to resistance at {immediate_resistance:.0f} than support at {immediate_support:.0f}.")
        else:
            notes.append("Spot is centered between immediate support and resistance, favoring mean reversion.")

        if max_pain is not None and abs(spot - max_pain) / max(spot, 1) < 0.015:
            confidence += 6
            notes.append(f"Spot is close to max pain at {max_pain:.0f}, which supports expiry gravitation / theta behavior.")

        score_diff = bullish_score - bearish_score
        if score_diff >= 2:
            posture = "Mild bullish"
            dealer_mood = "Supportive with downside defense"
            big_money = (
                f"Writers appear more comfortable defending downside near {immediate_support:.0f}. "
                f"Upside may stay capped near {immediate_resistance:.0f} unless calls start unwinding."
            )
        elif score_diff <= -2:
            posture = "Mild bearish"
            dealer_mood = "Capped upside with supply overhead"
            big_money = (
                f"Call-side supply looks heavier near {immediate_resistance:.0f}. "
                f"Unless price reclaims that zone, bigger money seems more interested in fading upside."
            )
        else:
            posture = "Neutral to mildly supportive" if pcr_oi >= 1.0 else "Neutral to mildly defensive"
            dealer_mood = "Range-bound / theta-friendly"
            big_money = (
                f"Positioning looks balanced overall. The market is likely to rotate between {immediate_support:.0f} and {immediate_resistance:.0f}, "
                f"with broader walls near {major_support:.0f} and {major_resistance:.0f}."
            )

        confidence = max(35, min(int(confidence), 88))
        signal_quality = self._pick_signal_quality(confidence)

        levels = {
            "immediate_support": round(immediate_support, 2),
            "major_support": round(major_support, 2),
            "immediate_resistance": round(immediate_resistance, 2),
            "major_resistance": round(major_resistance, 2),
            "magnet_strike": round(max_pain, 2) if max_pain is not None else None,
            "expected_near_term_range": [round(immediate_support, 2), round(immediate_resistance, 2)],
            "expected_broader_range": [round(major_support, 2), round(major_resistance, 2)],
        }

        setups = self._trade_setups(bucket, posture, levels, max_pain)
        setup_dicts = [asdict(x) for x in setups]
        primary_trade = setup_dicts[0] if setup_dicts else {
            "name": "Defined-risk spread",
            "bias": "neutral",
            "why": "Fallback structure.",
            "condition": "Use only with risk limits."
        }

        recommended_trade = {
            "best_structure": primary_trade["name"],
            "bias": primary_trade["bias"],
            "why": primary_trade["why"],
            "condition": primary_trade["condition"],
            "holding_period": "multi-session to monthly" if bucket == "monthly_index" else "1-5 sessions",
            "invalidation": [
                f"Bullish/range thesis weakens below {immediate_support:.0f} if put support starts unwinding.",
                f"Bearish/range thesis weakens above {immediate_resistance:.0f} if call resistance starts unwinding."
            ]
        }

        positioning = {
            "pcr_oi": float(pcr_oi) if pd.notna(pcr_oi) else np.nan,
            "pcr_change_oi": float(pcr_change_oi) if pd.notna(pcr_change_oi) else np.nan,
            "expiry_count": expiry_count,
            "max_pain_estimate": round(max_pain, 2) if max_pain is not None else None,
            "interpretation": notes[:],
        }

        return AnalysisResult(
            file_name=file_name,
            symbol=symbol,
            instrument_bucket=bucket,
            spot_price=round(spot, 2),
            expiry_count=expiry_count,
            pcr_oi=float(pcr_oi) if pd.notna(pcr_oi) else np.nan,
            pcr_change_oi=float(pcr_change_oi) if pd.notna(pcr_change_oi) else np.nan,
            max_pain_estimate=round(max_pain, 2) if max_pain is not None else None,
            confidence_score=confidence,
            signal_quality=signal_quality,
            market_posture=posture,
            dealer_mood=dealer_mood,
            big_money_read=big_money,
            levels=levels,
            positioning=positioning,
            recommended_trade=recommended_trade,
            trade_setups=setup_dicts,
            notes=notes,
            raw_call_resistance=[asdict(x) for x in call_resistance],
            raw_put_support=[asdict(x) for x in put_support],
        )


analyzer = OptionChainAnalyzer()
app = FastAPI(title="Option Chain Big Money Mood HTML API")


def fmt_num(value: Any, decimals: int = 0) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "—"
    try:
        return f"{float(value):,.{decimals}f}"
    except Exception:
        return str(value)


def metric_card(label: str, value: str, tone: str = "") -> str:
    return f"""
    <div class=\"metric-card {tone}\">
      <div class=\"metric-label\">{html.escape(label)}</div>
      <div class=\"metric-value\">{html.escape(value)}</div>
    </div>
    """


def level_chip(label: str, value: Any) -> str:
    return f"""
    <div class=\"level-chip\">
      <span>{html.escape(label)}</span>
      <strong>{html.escape(fmt_num(value, 0))}</strong>
    </div>
    """


def render_table_rows(levels: List[Dict[str, Any]]) -> str:
    rows = []
    for item in levels:
        rows.append(
            f"<tr><td>{fmt_num(item.get('strike'), 0)}</td><td>{fmt_num(item.get('oi'), 0)}</td><td>{fmt_num(item.get('change_oi'), 0)}</td></tr>"
        )
    return "".join(rows)


def build_html(result: AnalysisResult) -> str:
    data = asdict(result)
    confidence_tone = "good" if result.confidence_score >= 65 else "warn" if result.confidence_score >= 50 else "muted"

    trade_cards = "".join(
        f"""
        <div class=\"setup-card\">
          <div class=\"setup-name\">{html.escape(item['name'])}</div>
          <div class=\"setup-bias\">{html.escape(item['bias'])}</div>
          <p>{html.escape(item['why'])}</p>
          <div class=\"setup-condition\">{html.escape(item['condition'])}</div>
        </div>
        """
        for item in result.trade_setups
    )

    notes_html = "".join(f"<li>{html.escape(note)}</li>" for note in result.notes)
    invalidation_html = "".join(
        f"<li>{html.escape(line)}</li>" for line in result.recommended_trade.get("invalidation", [])
    )

    call_rows = render_table_rows(result.raw_call_resistance)
    put_rows = render_table_rows(result.raw_put_support)

    bucket_nice = result.instrument_bucket.replace("_", " ").title()

    return f"""
<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
  <title>{html.escape(result.symbol)} Option Chain Analysis</title>
  <style>
    :root {{
      --bg: #0b1020;
      --panel: rgba(17, 24, 39, 0.78);
      --panel-2: rgba(30, 41, 59, 0.72);
      --text: #e5eefc;
      --muted: #98a6c7;
      --line: rgba(148, 163, 184, 0.16);
      --accent: #60a5fa;
      --accent-2: #22c55e;
      --warn: #f59e0b;
      --pink: #f472b6;
      --shadow: 0 20px 60px rgba(2, 6, 23, 0.35);
      --radius: 24px;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(96, 165, 250, 0.18), transparent 30%),
        radial-gradient(circle at top right, rgba(34, 197, 94, 0.15), transparent 28%),
        linear-gradient(180deg, #020617 0%, #0b1020 100%);
      min-height: 100vh;
    }}
    .shell {{ max-width: 1320px; margin: 0 auto; padding: 28px; }}
    .hero {{
      background: linear-gradient(135deg, rgba(59, 130, 246, 0.18), rgba(15, 23, 42, 0.85));
      border: 1px solid rgba(96, 165, 250, 0.16);
      box-shadow: var(--shadow);
      border-radius: 32px;
      padding: 28px;
      display: grid;
      grid-template-columns: 1.5fr 1fr;
      gap: 22px;
      backdrop-filter: blur(16px);
    }}
    .eyebrow {{ color: #93c5fd; text-transform: uppercase; letter-spacing: .14em; font-size: 12px; font-weight: 700; }}
    h1 {{ margin: 10px 0 8px; font-size: clamp(28px, 4vw, 48px); line-height: 1.05; }}
    .lede {{ color: var(--muted); font-size: 16px; line-height: 1.7; max-width: 70ch; }}
    .hero-side {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; align-content: start; }}
    .metric-card {{
      background: rgba(15, 23, 42, 0.7);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 18px;
      min-height: 112px;
    }}
    .metric-card.good {{ border-color: rgba(34, 197, 94, 0.35); }}
    .metric-card.warn {{ border-color: rgba(245, 158, 11, 0.35); }}
    .metric-card.muted {{ border-color: rgba(148, 163, 184, 0.28); }}
    .metric-label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .12em; }}
    .metric-value {{ margin-top: 10px; font-size: 28px; font-weight: 800; }}
    .grid {{ display: grid; grid-template-columns: 1.1fr .9fr; gap: 20px; margin-top: 20px; }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 22px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(18px);
    }}
    .panel h2 {{ margin: 0 0 14px; font-size: 22px; }}
    .subtle {{ color: var(--muted); }}
    .level-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    .level-chip {{
      background: linear-gradient(180deg, rgba(15, 23, 42, 0.8), rgba(30, 41, 59, 0.65));
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 16px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }}
    .level-chip span {{ color: var(--muted); font-size: 13px; }}
    .level-chip strong {{ font-size: 24px; }}
    .badge-row {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; }}
    .badge {{
      background: rgba(96, 165, 250, 0.12);
      color: #bfdbfe;
      border: 1px solid rgba(96, 165, 250, 0.2);
      border-radius: 999px;
      padding: 9px 14px;
      font-size: 13px;
      font-weight: 700;
    }}
    .setup-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; }}
    .setup-card {{
      background: var(--panel-2);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 18px;
      min-height: 200px;
    }}
    .setup-name {{ font-size: 19px; font-weight: 800; margin-bottom: 8px; }}
    .setup-bias {{ color: #93c5fd; font-size: 13px; text-transform: uppercase; letter-spacing: .12em; margin-bottom: 14px; }}
    .setup-card p {{ color: var(--muted); line-height: 1.65; }}
    .setup-condition {{ margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--line); color: #dbeafe; }}
    .split {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 20px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ padding: 12px 10px; border-bottom: 1px solid var(--line); text-align: left; }}
    th {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .12em; }}
    ul {{ margin: 0; padding-left: 20px; }}
    li {{ margin: 10px 0; color: var(--muted); line-height: 1.6; }}
    .kicker {{
      margin-top: 20px;
      background: linear-gradient(135deg, rgba(244, 114, 182, 0.12), rgba(96, 165, 250, 0.1));
      border: 1px solid rgba(244, 114, 182, 0.15);
      border-radius: 24px;
      padding: 22px;
    }}
    .kicker h3 {{ margin: 0 0 10px; font-size: 24px; }}
    .footer-code {{ margin-top: 18px; background: rgba(2, 6, 23, 0.66); border-radius: 18px; padding: 16px; overflow-x: auto; }}
    code, pre {{ color: #bfdbfe; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    @media (max-width: 980px) {{
      .hero, .grid, .split {{ grid-template-columns: 1fr; }}
      .hero-side {{ grid-template-columns: 1fr 1fr; }}
    }}
    @media (max-width: 640px) {{
      .shell {{ padding: 16px; }}
      .hero-side, .level-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class=\"shell\">
    <section class=\"hero\">
      <div>
        <div class=\"eyebrow\">Big Money Mood Dashboard</div>
        <h1>{html.escape(result.symbol)} · {html.escape(result.market_posture)}</h1>
        <p class=\"lede\">{html.escape(result.big_money_read)}</p>
        <div class=\"badge-row\">
          <div class=\"badge\">{html.escape(bucket_nice)}</div>
          <div class=\"badge\">Dealer mood: {html.escape(result.dealer_mood)}</div>
          <div class=\"badge\">Signal quality: {html.escape(result.signal_quality.title())}</div>
        </div>
      </div>
      <div class=\"hero-side\">
        {metric_card("Spot price", fmt_num(result.spot_price, 2))}
        {metric_card("Confidence", f"{result.confidence_score}/100", confidence_tone)}
        {metric_card("PCR OI", fmt_num(result.pcr_oi, 3))}
        {metric_card("Max pain", fmt_num(result.max_pain_estimate, 0))}
      </div>
    </section>

    <section class=\"grid\">
      <div class=\"panel\">
        <h2>Key levels</h2>
        <div class=\"level-grid\">
          {level_chip("Immediate support", result.levels.get("immediate_support"))}
          {level_chip("Immediate resistance", result.levels.get("immediate_resistance"))}
          {level_chip("Major support", result.levels.get("major_support"))}
          {level_chip("Major resistance", result.levels.get("major_resistance"))}
          {level_chip("Magnet strike", result.levels.get("magnet_strike"))}
          {level_chip("Expiries", result.expiry_count)}
        </div>
        <div class=\"kicker\">
          <h3>Primary trade</h3>
          <p><strong>{html.escape(result.recommended_trade['best_structure'])}</strong> · {html.escape(result.recommended_trade['bias'])}</p>
          <p class=\"subtle\">{html.escape(result.recommended_trade['why'])}</p>
          <p>{html.escape(result.recommended_trade['condition'])}</p>
        </div>
      </div>

      <div class=\"panel\">
        <h2>Positioning read</h2>
        <p class=\"subtle\">This section turns the option chain into a directional and volatility read that feels closer to a trader's dashboard than raw JSON.</p>
        <div class=\"badge-row\">
          <div class=\"badge\">Near-term range: {fmt_num(result.levels['expected_near_term_range'][0], 0)} - {fmt_num(result.levels['expected_near_term_range'][1], 0)}</div>
          <div class=\"badge\">Broader range: {fmt_num(result.levels['expected_broader_range'][0], 0)} - {fmt_num(result.levels['expected_broader_range'][1], 0)}</div>
        </div>
        <ul style=\"margin-top:16px\">{notes_html}</ul>
      </div>
    </section>

    <section class=\"panel\" style=\"margin-top:20px\">
      <h2>Suggested setups</h2>
      <div class=\"setup-grid\">{trade_cards}</div>
    </section>

    <section class=\"split\">
      <div class=\"panel\">
        <h2>Call resistance walls</h2>
        <table>
          <thead><tr><th>Strike</th><th>OI</th><th>Change in OI</th></tr></thead>
          <tbody>{call_rows}</tbody>
        </table>
      </div>
      <div class=\"panel\">
        <h2>Put support walls</h2>
        <table>
          <thead><tr><th>Strike</th><th>OI</th><th>Change in OI</th></tr></thead>
          <tbody>{put_rows}</tbody>
        </table>
      </div>
    </section>

    <section class=\"split\">
      <div class=\"panel\">
        <h2>Invalidation</h2>
        <ul>{invalidation_html}</ul>
      </div>
      <div class=\"panel\">
        <h2>File details</h2>
        <ul>
          <li><strong>File:</strong> {html.escape(result.file_name)}</li>
          <li><strong>Symbol:</strong> {html.escape(result.symbol)}</li>
          <li><strong>Bucket:</strong> {html.escape(bucket_nice)}</li>
          <li><strong>Holding period:</strong> {html.escape(result.recommended_trade['holding_period'])}</li>
          <li><strong>PCR change OI:</strong> {fmt_num(result.pcr_change_oi, 3)}</li>
        </ul>
      </div>
    </section>

    <section class=\"panel\" style=\"margin-top:20px\">
      <h2>JSON API</h2>
      <p class=\"subtle\">Need the raw payload too? Use the JSON endpoint and keep this HTML route for browser-friendly reporting.</p>
      <div class=\"footer-code\"><code>/api/analyze/{html.escape(result.file_name)}</code></div>
    </section>
  </div>
</body>
</html>
    """


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    sample_files = [
        "NIFTY_apr-to-dec-option-chain.csv",
        "NIFTY_nifty_weeks.csv",
        "CNXBAN_mar-to-jun-option-chain.csv",
    ]
    sample_links = "".join(
        f'<li><a href="/analyze/{html.escape(name)}">{html.escape(name)}</a></li>'
        for name in sample_files
    )
    return f"""
    <!DOCTYPE html>
    <html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">
    <title>Option Chain HTML Dashboard</title>
    <style>
      body {{ font-family: Inter, system-ui, sans-serif; background: #09111f; color: #e2e8f0; padding: 40px; }}
      .box {{ max-width: 880px; margin: 0 auto; background: #0f172a; border: 1px solid #1e293b; border-radius: 24px; padding: 28px; }}
      a {{ color: #93c5fd; text-decoration: none; }}
      code {{ background: #020617; padding: 3px 8px; border-radius: 8px; }}
      li {{ margin: 10px 0; }}
    </style></head>
    <body><div class=\"box\">
      <h1>Option Chain Big Money Mood</h1>
      <p>Browser view: <code>/analyze/{{file_name}}</code></p>
      <p>JSON view: <code>/api/analyze/{{file_name}}</code></p>
      <p>Base directory: <code>{html.escape(BASE_DIR)}</code></p>
      <ul>{sample_links}</ul>
    </div></body></html>
    """


@app.get("/api/analyze/{file_name}")
def analyze_api(file_name: str) -> JSONResponse:
    try:
        result = analyzer.analyze(file_name)
        return JSONResponse(content=asdict(result))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/analyze/{file_name}", response_class=HTMLResponse)
def analyze_html(file_name: str) -> str:
    try:
        result = analyzer.analyze(file_name)
        return build_html(result)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
