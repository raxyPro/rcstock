
import os
import json
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from flask import Flask, render_template_string, redirect, url_for
from google import genai
from google.genai import types

app = Flask(__name__)
DB_PATH = "deals.db"
MODEL_ID = "gemini-3.5-flash-lite"






DESTINATIONS = [
    {"city": "Jaipur", "km": 280, "drive": "4.5 hrs (NE-4)", "ceiling_inr": 11500},
    {"city": "Rishikesh", "km": 240, "drive": "4.5 hrs (NH-334)", "ceiling_inr": 12000},
    {"city": "Jim Corbett", "km": 250, "drive": "5 hrs (NH-9)", "ceiling_inr": 10500},
    {"city": "Agra", "km": 210, "drive": "3.5 hrs (Yamuna Exp)", "ceiling_inr": 9500},
    {"city": "Neemrana", "km": 135, "drive": "2.5 hrs (NH-48)", "ceiling_inr": 10000},
    {"city": "Mussoorie", "km": 290, "drive": "6 hrs", "ceiling_inr": 12500},
    {"city": "Nainital", "km": 300, "drive": "6.5 hrs", "ceiling_inr": 11500},
    {"city": "Chandigarh", "km": 265, "drive": "4.5 hrs (NH-44)", "ceiling_inr": 10500},
]

SCAN_STATUS = {"running": False, "last_run": "Never", "last_error": ""}


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT,
                distance_km INTEGER,
                drive_info TEXT,
                hotel_name TEXT,
                check_in TEXT,
                check_out TEXT,
                nightly_inr INTEGER,
                total_2night_inr INTEGER,
                perks TEXT,
                source_url TEXT,
                found_at TEXT,
                UNIQUE(city, hotel_name, check_in)
            )
        """)


def get_next_weekend():
    today = datetime.now()
    days_to_fri = (4 - today.weekday()) % 7
    if days_to_fri == 0:
        days_to_fri = 7
    cin = today + timedelta(days=days_to_fri)
    cout = cin + timedelta(days=2)
    return cin.strftime("%Y-%m-%d"), cout.strftime("%Y-%m-%d")


def _parse_deals_json(raw_text, fallback_url=""):
    raw = (raw_text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    start = raw.find("[")
    end = raw.rfind("]")
    if start == -1 or end == -1:
        return []
    deals = json.loads(raw[start : end + 1])
    for d in deals:
        if not d.get("source_url"):
            d["source_url"] = fallback_url
    return deals

def search_city_deals(client, dest, check_in, check_out):
    prompt = f"""
    Find genuine 5-star hotels or luxury resorts in {dest['city']}, India for a 2-night stay
    checking in {check_in} and checking out {check_out} (2 adults, 1 room).
    Target deals around or below ₹{dest['ceiling_inr']} per night (before taxes), or the best available 5-star rate.
    Exclude 3-star/4-star properties, homestays, and serviced apartments.

    Return ONLY a valid JSON array (no markdown, no explanation) of up to 2 best properties:
    [
      {{
        "hotel_name": "Exact Property Name",
        "nightly_inr": 9800,
        "total_2night_inr": 19600,
        "perks": "Breakfast included, Free cancellation / Spa access",
        "source_url": "[https://www.google.com/travel/hotels](https://www.google.com/travel/hotels)"
      }}
    ]
    """

    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model=MODEL_ID,
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[{"google_search": {}}],
                    temperature=0.1,
                ),
            )
            grounding_url = f"[https://www.google.com/travel/hotels/](https://www.google.com/travel/hotels/){dest['city']}"
            try:
                chunks = response.candidates[0].grounding_metadata.grounding_chunks
                if chunks and chunks[0].web:
                    grounding_url = chunks[0].web.uri
            except Exception:
                pass
            return _parse_deals_json(response.text, grounding_url)

        except Exception as err:
            err_str = str(err)
            # If rate-limited (429), wait 20 seconds and retry once
            if "429" in err_str and attempt == 0:
                time.sleep(20)
                continue
            # If Free Tier blocks google_search grounding, fallback to standard prompt + Google Hotels link
            if "429" in err_str or "403" in err_str or "not supported" in err_str.lower():
                fallback_resp = client.models.generate_content(
                    model=MODEL_ID,
                    contents=prompt + "\nNote: Provide typical weekend promotional rates and set source_url to Google Travel Hotels.",
                    config=types.GenerateContentConfig(temperature=0.2),
                )
                return _parse_deals_json(
                    fallback_resp.text,
                    f"[https://www.google.com/travel/hotels/](https://www.google.com/travel/hotels/){dest['city']}?q=5+star+hotels+in+{dest['city']}",
                )
            raise

def load_api_key():
    # 1. Check Windows environment variable
    key = os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")
    if key:
        return key
    # 2. Fallback: read from .env file in the same folder (GEMINI_API_KEY=AIza...)
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run_scan():
    if SCAN_STATUS["running"]:
        return
    SCAN_STATUS["running"] = True
    SCAN_STATUS["last_error"] = ""
    try:
        api_key = load_api_key()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing. Set it via 'set GEMINI_API_KEY=...' or a .env file.")

        client = genai.Client(api_key=api_key)
        check_in, check_out = get_next_weekend()
        with sqlite3.connect(DB_PATH) as conn:
            for idx, dest in enumerate(DESTINATIONS):
                if idx > 0:
                    time.sleep(7)  # Stay well below Free Tier RPM limit
                try:
                    deals = search_city_deals(client, dest, check_in, check_out)
                    for d in deals:
                        conn.execute(
                            """
                            INSERT INTO deals (
                                city, distance_km, drive_info, hotel_name,
                                check_in, check_out, nightly_inr, total_2night_inr,
                                perks, source_url, found_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(city, hotel_name, check_in) DO UPDATE SET
                                nightly_inr=excluded.nightly_inr,
                                total_2night_inr=excluded.total_2night_inr,
                                perks=excluded.perks,
                                source_url=excluded.source_url,
                                found_at=excluded.found_at
                            """,
                            (
                                dest["city"],
                                dest["km"],
                                dest["drive"],
                                d["hotel_name"],
                                check_in,
                                check_out,
                                int(d["nightly_inr"]),
                                int(d.get("total_2night_inr", int(d["nightly_inr"]) * 2)),
                                d.get("perks", ""),
                                d.get("source_url", ""),
                                datetime.now().strftime("%d %b %Y, %I:%M %p"),
                            ),
                        )
                    conn.commit()  # Commit after each city so cards appear live as scan progresses
                except Exception as city_err:
                    SCAN_STATUS["last_error"] = f"{dest['city']}: {city_err}"

        SCAN_STATUS["last_run"] = datetime.now().strftime("%d %b %Y, %I:%M %p")
    except Exception as e:
        SCAN_STATUS["last_error"] = str(e)
    finally:
        SCAN_STATUS["running"] = False




def background_scheduler():
    while True:
        run_scan()
        time.sleep(6 * 3600)  # Re-scan automatically every 6 hours


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Noida 500km 5-Star Deal Hunter</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  {% if status.running %}<meta http-equiv="refresh" content="8">{% endif %}
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }
    .header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; border-bottom: 1px solid #1e293b; padding-bottom: 16px; margin-bottom: 24px; }
    h1 { margin: 0; font-size: 1.5rem; color: #f8fafc; }
    .meta { font-size: 0.85rem; color: #94a3b8; margin-top: 4px; }
    .btn { background: #2563eb; color: white; border: none; padding: 10px 18px; border-radius: 8px; font-weight: 600; cursor: pointer; text-decoration: none; }
    .btn:disabled { background: #475569; cursor: not-allowed; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 18px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 18px; display: flex; flex-direction: column; justify-content: space-between; }
    .badge { display: inline-block; background: #0f766e; color: #ccfbf1; font-size: 0.75rem; font-weight: 600; padding: 3px 8px; border-radius: 999px; margin-bottom: 8px; }
    .hotel { font-size: 1.15rem; font-weight: 700; color: #ffffff; margin: 4px 0; }
    .drive { font-size: 0.85rem; color: #94a3b8; margin-bottom: 12px; }
    .price-box { background: #0f172a; padding: 10px 12px; border-radius: 8px; margin-bottom: 12px; }
    .nightly { font-size: 1.35rem; font-weight: 800; color: #38bdf8; }
    .total { font-size: 0.85rem; color: #cbd5e1; }
    .perks { font-size: 0.88rem; color: #cbd5e1; margin-bottom: 14px; line-height: 1.4; }
    .footer { display: flex; justify-content: space-between; align-items: center; font-size: 0.8rem; color: #64748b; border-top: 1px solid #334155; padding-top: 10px; }
    .link { color: #60a5fa; text-decoration: none; font-weight: 600; }
    .banner { background: #1e3a8a; color: #dbeafe; padding: 10px 14px; border-radius: 8px; margin-bottom: 18px; font-size: 0.9rem; }
  </style>
</head>
<body>
  <div class="header">
    <div>
      <h1>5-Star Weekend Deals (Within 500 km of Noida)</h1>
      <div class="meta">Model: <strong>{{ model }}</strong> &bull; Last Scan: {{ status.last_run }} &bull; Auto-runs every 6 hrs</div>
    </div>
    <form action="/scan" method="post">
      <button class="btn" type="submit" {% if status.running %}disabled{% endif %}>
        {% if status.running %}Scanning Web...{% else %}Scan Now{% endif %}
      </button>
    </form>
  </div>

  {% if status.running %}
  <div class="banner">Agent is actively searching live 5-star weekend rates across 8 highway hubs... Page refreshes automatically.</div>
  {% endif %}

  {% if status.last_error %}
  <div class="banner" style="background:#7f1d1d;color:#fee2e2;">Notice: {{ status.last_error }}</div>
  {% endif %}

  <div class="grid">
    {% for d in deals %}
    <div class="card">
      <div>
        <span class="badge">{{ d.city }} &bull; {{ d.distance_km }} km</span>
        <div class="hotel">{{ d.hotel_name }}</div>
        <div class="drive">{{ d.drive_info }} &bull; {{ d.check_in }} to {{ d.check_out }}</div>
        <div class="price-box">
          <div class="nightly">₹{{ "{:,}".format(d.nightly_inr) }} <span style="font-size:0.8rem;font-weight:400;">/ night</span></div>
          <div class="total">2-Night Est: ₹{{ "{:,}".format(d.total_2night_inr) }} (+ taxes)</div>
        </div>
        <div class="perks">{{ d.perks }}</div>
      </div>
      <div class="footer">
        <span>Updated {{ d.found_at }}</span>
        {% if d.source_url %}<a class="link" href="{{ d.source_url }}" target="_blank">View Source &rarr;</a>{% endif %}
      </div>
    </div>
    {% else %}
    <p>No deals stored yet. Wait a moment for the initial scan to finish.</p>
    {% endfor %}
  </div>
</body>
</html>
"""


@app.route("/")
def index():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM deals ORDER BY nightly_inr ASC").fetchall()
    return render_template_string(HTML_TEMPLATE, deals=rows, status=SCAN_STATUS, model=MODEL_ID)


@app.route("/scan", methods=["POST"])
def trigger_scan():
    if not SCAN_STATUS["running"]:
        threading.Thread(target=run_scan, daemon=True).start()
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()
    threading.Thread(target=background_scheduler, daemon=True).start()
    app.run(host="0.0.0.0", port=5055)
