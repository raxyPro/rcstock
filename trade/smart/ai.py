"""smart - AI decision for one stock at the close of one hourly candle.

The master strategy (Strategy page) is the system prompt. Python sends the facts (candles, auto analysis,
your support / resistance levels and notes, the open trade) and the AI must answer through the `decide`
tool. Python then checks the answer against the hard rules (long only, stop below price, target above).

Model 'fake' = built-in simple rules, no API call - for testing without cost.
"""
import json
import time

import requests

import config

API_URL = "https://api.anthropic.com/v1/messages"

FRAME = """You are the trading decision engine of a personal cash-equity (NSE) trading desk.
You decide for ONE stock at the close of ONE hourly candle, following the trader's master strategy below.

Hard rules (always apply, the program also enforces them):
- Cash segment, LONG (buy) trades only. No short selling, no options.
- At most one open trade per stock.
- If there is NO open trade: answer BUY or WAIT. A BUY needs a stop loss below the current close and a
  target above it. The entry price is the close of the current candle.
- If there IS an open trade: answer HOLD, EXIT, or UPDATE (UPDATE = change stop loss and/or target;
  stop loss must stay below the current close, target above it).
- Use only the data given. When the setup is unclear, WAIT / HOLD.
- Give a short reason (max 3 sentences) that names the facts you used.

=== MASTER STRATEGY (from the trader) ===
"""

TOOL = {
    "name": "decide",
    "description": "Return the trading decision for this stock at this candle.",
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["BUY", "WAIT", "HOLD", "EXIT", "UPDATE"]},
            "stop_loss": {"type": ["number", "null"], "description": "BUY / UPDATE: stop loss price"},
            "target": {"type": ["number", "null"], "description": "BUY / UPDATE: target price"},
            "confidence": {"type": "integer", "minimum": 1, "maximum": 10},
            "reason": {"type": "string"},
        },
        "required": ["action", "reason"],
    },
}


def ask_gemini(model, strategy_text, user_msg):
    """Google Gemini (generateContent, JSON reply). Paced for the free tier; one retry on 429."""
    key = config.env("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing - add it to trade\\smart\\.env")
    body = {
        "systemInstruction": {"parts": [{"text": FRAME + strategy_text}]},
        "contents": [{"role": "user", "parts": [{"text": user_msg + GEMINI_REPLY}]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": config.MAX_OUTPUT_TOKENS * 4},
    }
    for attempt in (1, 2):
        wait = config.GEMINI_GAP_SEC - (time.time() - _last_gemini[0])
        if wait > 0:
            time.sleep(wait)
        _last_gemini[0] = time.time()
        r = requests.post(GEMINI_URL.format(model=model), json=body, timeout=120,
                          headers={"x-goog-api-key": key, "content-type": "application/json"})
        if r.status_code == 429 and attempt == 1:
            time.sleep(config.GEMINI_RETRY_WAIT)
            continue
        break
    if r.status_code != 200:
        raise RuntimeError(f"Gemini API {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    except (KeyError, IndexError):
        raise RuntimeError(f"Gemini API: no answer ({str(data)[:200]})")
    dec = json_from(text, "Gemini")
    u = data.get("usageMetadata", {})
    pin, pout, _ = config.PRICES.get(model, (0, 0, 0))
    tin, tout = u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
    return dec, tin, tout, round((tin * pin + tout * pout) / 1e6, 5)


def json_from(text, who):
    a, b = (text or "").find("{"), (text or "").rfind("}")
    if a == -1 or b <= a:
        raise RuntimeError(f"{who}: no JSON in answer: {(text or '')[:200]}")
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError as e:
        raise RuntimeError(f"{who}: bad JSON in answer ({e}): {text[a:a + 200]}")


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_last_or = [0.0]


def ask_openrouter(model, strategy_text, user_msg):
    """OpenRouter (OpenAI-style chat API). model = 'or:' + OpenRouter model id. One retry on 429."""
    key = config.env("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY missing - add it to trade\\smart\\.env")
    body = {
        "model": model[3:],
        "messages": [{"role": "system", "content": FRAME + strategy_text},
                     {"role": "user", "content": user_msg + GEMINI_REPLY}],
        "max_tokens": config.MAX_OUTPUT_TOKENS * 4,
        "usage": {"include": True},
    }
    for attempt in (1, 2):
        wait = config.OPENROUTER_GAP_SEC - (time.time() - _last_or[0])
        if wait > 0:
            time.sleep(wait)
        _last_or[0] = time.time()
        r = requests.post(OPENROUTER_URL, json=body, timeout=180, headers={
            "Authorization": f"Bearer {key}", "content-type": "application/json", "X-Title": "rcstock smart"})
        if r.status_code == 429 and attempt == 1:
            time.sleep(config.OPENROUTER_RETRY_WAIT)
            continue
        break
    if r.status_code != 200:
        raise RuntimeError(f"OpenRouter {r.status_code}: {r.text[:300]}")
    data = r.json()
    if data.get("error"):
        raise RuntimeError(f"OpenRouter: {str(data['error'])[:300]}")
    try:
        text = data["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError):
        raise RuntimeError(f"OpenRouter: no answer ({str(data)[:200]})")
    dec = json_from(text, "OpenRouter")
    if data.get("model"):
        dec["_answered_by"] = data["model"]          # which model actually answered (openrouter/free picks one)
    u = data.get("usage", {})
    return dec, u.get("prompt_tokens", 0), u.get("completion_tokens", 0), round(float(u.get("cost") or 0), 5)


def build_user_msg(sym, bars, an, lv, notes, trade):
    rows = ["ts,open,high,low,close,volume"] + [
        f"{b['ts']},{b['opn']},{b['hgh']},{b['low']},{b['cls']},{b['vol'] or ''}" for b in bars[-config.PROMPT_BARS:]]
    lv_txt = "\n".join(f"- {'Support' if l['kind'] == 'S' else 'Resistance'} {l['price']}"
                       + (f" ({l['note']})" if l.get("note") else "") for l in lv) or "- none set"
    if trade:
        pos = (f"OPEN trade: bought {trade['qty']} at {trade['entry_px']} on {trade['entry_ts']}, "
               f"stop loss {trade['sl']}, target {trade['target']}.")
    else:
        pos = "No open trade."
    an_short = {k: an.get(k) for k in ("ts", "close", "day", "sma50", "slope", "rsi")}
    return f"""Stock: {sym}
Current candle (hourly, just closed): {an.get('ts')}  close {an.get('close')}

Position: {pos}

Auto analysis (computed by the program):
{json.dumps(an_short, indent=1)}

Support / resistance set by the trader:
{lv_txt}

Trader's own notes on this stock:
{notes or '- none'}

Last {min(len(bars), config.PROMPT_BARS)} hourly candles (oldest first):
{chr(10).join(rows)}"""


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_REPLY = """

Reply with ONLY one JSON object, no other text:
{"action": "BUY | WAIT | HOLD | EXIT | UPDATE", "stop_loss": number or null, "target": number or null,
 "confidence": 1-10, "reason": "max 3 sentences"}"""
_last_gemini = [0.0]


def ask(model, strategy_text, user_msg):
    """Returns (decision dict, in_tokens, out_tokens, cost_usd). Raises on API error."""
    if model.startswith("gemini"):
        return ask_gemini(model, strategy_text, user_msg)
    if model.startswith("or:"):
        return ask_openrouter(model, strategy_text, user_msg)
    key = config.env("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY missing - add it to libs\\.env (or use model 'fake')")
    body = {
        "model": model,
        "max_tokens": config.MAX_OUTPUT_TOKENS,
        "system": [{"type": "text", "text": FRAME + strategy_text, "cache_control": {"type": "ephemeral"}}],
        "tools": [TOOL],
        "tool_choice": {"type": "tool", "name": "decide"},
        "messages": [{"role": "user", "content": user_msg + "\n\nDecide now using the decide tool."}],
    }
    r = requests.post(API_URL, json=body, timeout=90, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"Claude API {r.status_code}: {r.text[:300]}")
    data = r.json()
    dec = next((c["input"] for c in data.get("content", []) if c.get("type") == "tool_use"), None)
    if not dec:
        raise RuntimeError("Claude API: no decision returned")
    u = data.get("usage", {})
    tin = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
    tcache = u.get("cache_read_input_tokens", 0)
    tout = u.get("output_tokens", 0)
    pin, pout, pcache = config.PRICES.get(model, (0, 0, 0))
    cost = (tin * pin + tcache * pcache + tout * pout) / 1e6
    return dec, tin + tcache, tout, round(cost, 5)


MANUAL_REPLY = """=== HOW TO ANSWER ===
Decide for EVERY stock above. Reply with ONLY this JSON (no other text):
{"decisions": [
  {"symbol": "RELIANCE", "action": "BUY", "stop_loss": 1380.5, "target": 1460, "confidence": 6, "reason": "..."},
  {"symbol": "TCS", "action": "WAIT", "stop_loss": null, "target": null, "confidence": 3, "reason": "..."}
]}
action: no open trade -> BUY or WAIT; open trade -> HOLD, EXIT or UPDATE (UPDATE = new stop_loss and/or target).
"""


def manual_prompt(strategy_text, rows):
    """One prompt for all waiting stocks - to copy into any AI chat (no API call, no token cost here)."""
    parts = [FRAME + strategy_text.rstrip(), ""]
    for i, p in enumerate(rows, 1):
        parts += [f"=== STOCK {i} of {len(rows)} ===", p["section"].strip(), ""]
    parts.append(MANUAL_REPLY)
    return "\n".join(parts)


def parse_manual(text):
    """Pasted AI reply -> {SYMBOL: decision}. Accepts code fences and text around the JSON."""
    t = (text or "").strip()
    if not t:
        raise ValueError("paste the AI reply first")
    a, b = t.find("{"), t.rfind("}")
    a2, b2 = t.find("["), t.rfind("]")
    cands = []
    if a != -1 and b > a:
        cands.append(t[a:b + 1])
    if a2 != -1 and b2 > a2:
        cands.append(t[a2:b2 + 1])
    data = None
    for c in cands:
        try:
            data = json.loads(c)
            break
        except json.JSONDecodeError:
            continue
    if data is None:
        raise ValueError("could not read JSON in the reply - paste the JSON part")
    if isinstance(data, dict):
        data = data.get("decisions", [data])
    out = {}
    for d in data:
        if isinstance(d, dict) and d.get("symbol"):
            out[str(d["symbol"]).strip().upper()] = d
    if not out:
        raise ValueError("no decisions with a symbol found in the reply")
    return out


def fake(an, lv, trade, bars):
    """Simple rules for testing (no AI): buy a fresh SMA50 cross with RSI 50-70; exit below SMA50 or RSI < 40."""
    close = an.get("close")
    sma, rs, sl_ = an.get("sma50", {}), an.get("rsi", {}), an.get("slope", {})
    if trade:
        if sma.get("value") and close < sma["value"]:
            return {"action": "EXIT", "reason": "fake rules: close below SMA50"}
        if rs.get("now") is not None and rs["now"] < 40:
            return {"action": "EXIT", "reason": "fake rules: RSI below 40"}
        return {"action": "HOLD", "reason": "fake rules: above SMA50"}
    fresh = sma.get("bars_since_cross") is not None and sma["bars_since_cross"] <= 1 and sma.get("above")
    if fresh and sl_.get("msg") != "Falling" and rs.get("now") and 50 <= rs["now"] <= 70:
        sup = [l["price"] for l in lv if l["kind"] == "S" and l["price"] < close]
        low5 = min(b["low"] for b in bars[-5:])
        sl = max(sup) if sup else low5
        if sl >= close:
            sl = round(close * 0.98, 2)
        res = [l["price"] for l in lv if l["kind"] == "R" and l["price"] > close]
        tgt = min(res) if res else round(close + 2 * (close - sl), 2)
        return {"action": "BUY", "stop_loss": round(sl, 2), "target": round(tgt, 2), "confidence": 5,
                "reason": "fake rules: fresh SMA50 cross, RSI 50-70"}
    return {"action": "WAIT", "reason": "fake rules: no fresh SMA50 cross with RSI 50-70"}
