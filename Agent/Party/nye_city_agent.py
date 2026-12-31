import argparse
import csv
import os
import re
import time
from pathlib import Path
from google import genai
from google.genai import types

# Ensure GEMINI_API_KEY is set in your environment variables
client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

CITIES = [
    "Noida", "New Delhi", "Ghaziabad", "Faridabad", "Greater Noida",
    "Gurugram", "Dadri", "Hapur", "Bulandshahr", "Palwal", "Sonipat",
    "Meerut", "Bahadurgarh", "Rohtak", "Aligarh", "Panipat",
    "Muzaffarnagar", "Mathura", "Vrindavan", "Alwar", "Karnal",
    "Bharatpur", "Moradabad", "Agra", "Haridwar", "Bareilly",
    "Dehradun", "Rishikesh", "Chandigarh", "Jaipur", "Gwalior"
]

def safe_filename(name: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "_", name.strip().lower())

def search_city_nye(city: str) -> str:
    prompt = (
        f"Find New Year's Eve 2027 (December 31, 2026) parties, gala dinners, "
        f"and celebration events in {city}, India. List top 2-3 specific venues, "
        f"timings, ticket prices in INR, and booking platforms (BookMyShow, District, AllEvents). "
        f"Keep it concise in bullet points."
    )
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[{"google_search": {}}],
            temperature=0.2,
        ),
    )
    return response.text or ""

def main():
    parser = argparse.ArgumentParser(description="Scan NYE 2027 events per city with resume support.")
    parser.add_argument("run_name", help="Subfolder name under ./output (e.g., run1)")
    args = parser.parse_args()

    # Resolve paths relative to the script's own directory
    base_dir = Path(__file__).resolve().parent
    run_dir = base_dir / "output" / args.run_name
    cities_dir = run_dir / "cities"
    cities_dir.mkdir(parents=True, exist_ok=True)

    results = []
    skipped_count = 0
    scanned_count = 0

    for city in CITIES:
        city_file = cities_dir / f"{safe_filename(city)}.md"

        # Skip if already scanned and non-empty
        if city_file.exists() and city_file.stat().st_size > 0:
            print(f"[SKIP] {city} (already saved in {city_file.name})")
            summary = city_file.read_text(encoding="utf-8")
            results.append({"City": city, "Events": summary})
            skipped_count += 1
            continue

        print(f"[SCAN] Scanning NYE 2027 events in {city}...")
        try:
            summary = search_city_nye(city).strip()
            if summary:
                # Save immediately so progress is never lost
                city_file.write_text(summary, encoding="utf-8")
                results.append({"City": city, "Events": summary})
                scanned_count += 1
                print(f"  -> Saved ({len(summary)} chars)")
            else:
                print(f"  -> Empty response for {city}, not caching so it retries next run.")
                results.append({"City": city, "Events": "Empty response"})
        except Exception as e:
            # Do not write a file on error so restarting retries this city
            print(f"  -> Error for {city}: {e}")
            results.append({"City": city, "Events": f"Error: {e}"})

        time.sleep(1.5)  # Respect rate limits

    # Compile consolidated CSV report in output/<run_name>/
    csv_path = run_dir / "nye_2027_cities_report.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["City", "Events"])
        writer.writeheader()
        writer.writerows(results)

    print(f"\nFinished! Scanned: {scanned_count} | Skipped (cached): {skipped_count}")
    print(f"Individual files: {cities_dir}")
    print(f"Combined CSV:     {csv_path}")

if __name__ == "__main__":
    main()
