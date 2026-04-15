from __future__ import annotations

import os
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException

# Change this to your actual local folder on Windows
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
class AnalysisResult:
    file_name: str
    symbol: str
    instrument_bucket: str
    spot_price: float
    expiry_count: int
    pcr_oi: float
    pcr_change_oi: float
    call_resistance: List[Dict[str, Any]]
    put_support: List[Dict[str, Any]]
    max_pain_estimate: Optional[float]
    price_zone: Dict[str, float]
    dealer_mood: str
    big_money_read: str
    recommended_trade: Dict[str, Any]
    notes: List[str]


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

        # Clean numeric columns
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
        return [Level(float(row.stk), float(getattr(row, oi_col)), float(getattr(row, chg_col))) for row in tmp.itertuples(index=False)]

    def _estimate_max_pain(self, df: pd.DataFrame) -> Optional[float]:
        # Aggregate by strike across expiries. This is approximate.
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

    def _suggest_trade(
        self,
        bucket: str,
        mood: str,
        spot: float,
        support: List[Level],
        resistance: List[Level],
        max_pain: Optional[float],
    ) -> Dict[str, Any]:
        support_strike = min([lvl.strike for lvl in support], default=spot)
        resistance_strike = max([lvl.strike for lvl in resistance], default=spot)
        anchor = max_pain if max_pain is not None else spot

        if bucket == "monthly_index":
            if "bullish" in mood.lower():
                return {
                    "style": "bull put spread or call diagonal",
                    "bias": "buy-on-dips bullish",
                    "example": f"Sell PE near {support_strike:.0f}, buy lower hedge PE 1-2 strikes below. Optional diagonal: buy next-month {anchor:.0f} CE, sell near-month higher CE around {resistance_strike:.0f}.",
                    "holding_period": "multi-session to monthly",
                }
            if "bearish" in mood.lower():
                return {
                    "style": "bear call spread or put diagonal",
                    "bias": "sell-on-rise bearish",
                    "example": f"Sell CE near {resistance_strike:.0f}, buy higher hedge CE 1-2 strikes above. Optional diagonal: buy next-month {anchor:.0f} PE, sell near-month lower PE near {support_strike:.0f}.",
                    "holding_period": "multi-session to monthly",
                }
            return {
                "style": "iron condor / short strangle with hedge",
                "bias": "range-bound theta",
                "example": f"Short premium around support {support_strike:.0f} and resistance {resistance_strike:.0f}, keep wings hedged. Monthly calendar around {anchor:.0f} is also reasonable.",
                "holding_period": "multi-session to monthly",
            }

        if bucket == "weekly_index":
            if "bullish" in mood.lower():
                return {
                    "style": "bull put spread",
                    "bias": "weekly bullish",
                    "example": f"Sell weekly PE close to {support_strike:.0f}, buy protective PE 1-2 strikes below. Add only if spot stays above {support_strike:.0f}.",
                    "holding_period": "1-5 sessions",
                }
            if "bearish" in mood.lower():
                return {
                    "style": "bear call spread",
                    "bias": "weekly bearish",
                    "example": f"Sell weekly CE near {resistance_strike:.0f}, buy hedge CE 1-2 strikes above. Add on failed bounce below {resistance_strike:.0f}.",
                    "holding_period": "1-5 sessions",
                }
            return {
                "style": "short iron fly / narrow iron condor",
                "bias": "weekly range",
                "example": f"Center around {anchor:.0f}; keep short strikes inside {support_strike:.0f}-{resistance_strike:.0f}, with wings outside the zone.",
                "holding_period": "1-4 sessions",
            }

        if bucket == "banknifty":
            if "bullish" in mood.lower():
                return {
                    "style": "banknifty bull put spread",
                    "bias": "bullish high-volatility",
                    "example": f"Use put credit spread above strong support {support_strike:.0f}; avoid naked short puts because Bank Nifty moves fast.",
                    "holding_period": "1-7 sessions",
                }
            if "bearish" in mood.lower():
                return {
                    "style": "banknifty bear call spread",
                    "bias": "bearish high-volatility",
                    "example": f"Use call credit spread below/near resistance {resistance_strike:.0f}; keep hedge tight because gap risk is high.",
                    "holding_period": "1-7 sessions",
                }
            return {
                "style": "banknifty iron condor with wide wings",
                "bias": "neutral high-volatility",
                "example": f"Sell defined-risk premium outside {support_strike:.0f}-{resistance_strike:.0f}; reduce size because Bank Nifty expands quickly.",
                "holding_period": "1-5 sessions",
            }

        # Single stock / fallback
        if "bullish" in mood.lower():
            style = "bull put spread"
            bias = "bullish"
        elif "bearish" in mood.lower():
            style = "bear call spread"
            bias = "bearish"
        else:
            style = "defined-risk strangle / calendar"
            bias = "neutral"
        return {
            "style": style,
            "bias": bias,
            "example": f"Trade around support {support_strike:.0f} and resistance {resistance_strike:.0f} with defined risk only.",
            "holding_period": "2-10 sessions",
        }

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

        strong_support = min([lvl.strike for lvl in put_support], default=spot)
        strong_resistance = max([lvl.strike for lvl in call_resistance], default=spot)

        # Mood heuristic
        notes: List[str] = []
        bullish_score = 0
        bearish_score = 0

        if pcr_oi >= 1.05:
            bullish_score += 2
            notes.append(f"PCR OI {pcr_oi} is above 1.05, showing stronger put base than call base.")
        elif pcr_oi <= 0.9:
            bearish_score += 2
            notes.append(f"PCR OI {pcr_oi} is below 0.90, showing heavier call-side positioning.")
        else:
            notes.append(f"PCR OI {pcr_oi} is near balanced.")

        if total_put_chg > total_call_chg:
            bullish_score += 1
            notes.append("Put OI addition is stronger than call OI addition.")
        elif total_call_chg > total_put_chg:
            bearish_score += 1
            notes.append("Call OI addition is stronger than put OI addition.")
        else:
            notes.append("Fresh OI build is balanced on both sides.")

        if spot > strong_support and spot < strong_resistance:
            notes.append("Spot is inside the major support/resistance OI zone, so range behavior is possible.")
        if spot >= strong_resistance:
            bullish_score += 1
            notes.append("Spot is near/above the highest call wall; breakout behavior is possible if it sustains.")
        if spot <= strong_support:
            bearish_score += 1
            notes.append("Spot is near/below the strongest put base; breakdown risk remains high if support fails.")

        if bullish_score - bearish_score >= 2:
            mood = "Bullish-to-neutral (smart money accumulating downside support)"
            big_money = f"Big money appears more comfortable defending the downside near {strong_support:.0f} while upside supply is concentrated near {strong_resistance:.0f}."
        elif bearish_score - bullish_score >= 2:
            mood = "Bearish-to-neutral (smart money selling upside)"
            big_money = f"Big money appears more interested in writing calls near {strong_resistance:.0f}; downside support near {strong_support:.0f} looks weaker by comparison."
        else:
            mood = "Neutral / range-bound (theta-friendly)"
            big_money = f"Big money looks balanced, likely expecting expiry gravitation between {strong_support:.0f} and {strong_resistance:.0f}."

        trade = self._suggest_trade(bucket, mood, spot, put_support, call_resistance, max_pain)

        return AnalysisResult(
            file_name=file_name,
            symbol=symbol,
            instrument_bucket=bucket,
            spot_price=round(spot, 2),
            expiry_count=expiry_count,
            pcr_oi=float(pcr_oi) if pd.notna(pcr_oi) else np.nan,
            pcr_change_oi=float(pcr_change_oi) if pd.notna(pcr_change_oi) else np.nan,
            call_resistance=[asdict(x) for x in call_resistance],
            put_support=[asdict(x) for x in put_support],
            max_pain_estimate=round(max_pain, 2) if max_pain is not None else None,
            price_zone={
                "support": round(strong_support, 2),
                "resistance": round(strong_resistance, 2),
            },
            dealer_mood=mood,
            big_money_read=big_money,
            recommended_trade=trade,
            notes=notes,
        )


analyzer = OptionChainAnalyzer()
app = FastAPI(title="Option Chain Big Money Mood API")


@app.get("/")
def home() -> Dict[str, Any]:
    return {
        "message": "Use /analyze/{file_name} to analyze one CSV file from BASE_DIR.",
        "base_dir": BASE_DIR,
    }


@app.get("/analyze/{file_name}")
def analyze_file(file_name: str) -> Dict[str, Any]:
    try:
        result = analyzer.analyze(file_name)
        return asdict(result)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
