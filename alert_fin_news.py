"""
alert_fin_news.py
24/7 Overnight Server Health-Check & Hourly Indian/Global Finance News Alert Bot.

Features:
1. Runs continuously 24/7 (including overnight and weekends) to verify server uptime.
2. Fetches the latest Indian & global finance headlines from live Economic Times RSS feeds
   (with automatic fallback across multiple feeds + Google News Finance RSS).
3. Tracks seen headlines in `alert_fin_news_state.json` so every hourly alert delivers
   fresh news (plus a heartbeat confirmation even if no new headlines appeared).
4. Sends mobile push notifications every hour via ntfy.sh (`rcstock_ram_alerts_9921`).

Prerequisites:
    pip install requests
"""

import json
import logging
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Set

import requests

# --- CONFIGURATION ---
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "rcstock_ram_alerts_9921")
INTERVAL_SECONDS = 3600  # 1 hour (3600 seconds)
STATE_FILE = "alert_fin_news_state.json"
LOG_FILE = "alert_fin_news.log"

RSS_FEEDS = [
    ("ET Top Stories", "https://economictimes.indiatimes.com/rssfeedstopstories.cms"),
    ("ET Markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"),
    ("ET Economy", "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms"),
    ("Google Finance IN", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) alert_fin_news/1.0"
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("alert_fin_news")


def load_seen_titles() -> Set[str]:
    if not os.path.exists(STATE_FILE):
        return set()
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data.get("seen_titles", []))
    except Exception as e:
        logger.warning(f"Could not read state file: {e}")
        return set()


def save_seen_titles(seen: Set[str]) -> None:
    # Keep only the most recent 300 headlines to prevent unbounded growth
    trimmed = list(seen)[-300:]
    tmp_file = f"{STATE_FILE}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(
            {
                "last_updated": datetime.now().isoformat(),
                "seen_titles": trimmed,
            },
            f,
            indent=2,
        )
    os.replace(tmp_file, STATE_FILE)


def clean_text(raw: str) -> str:
    text = re.sub(r"<[^>]+>", "", raw or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch_latest_finance_news(seen: Set[str], max_items: int = 5) -> List[Dict[str, str]]:
    fresh_items: List[Dict[str, str]] = []
    fallback_items: List[Dict[str, str]] = []

    for source_name, url in RSS_FEEDS:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=12)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)

            for item in root.findall(".//item")[:10]:
                title_el = item.find("title")
                link_el = item.find("link")
                if title_el is None or not title_el.text:
                    continue

                title = clean_text(title_el.text)
                link = clean_text(link_el.text) if link_el is not None and link_el.text else ""
                if not title:
                    continue

                entry = {"source": source_name, "title": title, "link": link}
                if len(fallback_items) < max_items and entry not in fallback_items:
                    fallback_items.append(entry)

                if title not in seen:
                    seen.add(title)
                    fresh_items.append(entry)
                    if len(fresh_items) >= max_items:
                        return fresh_items
        except Exception as e:
            logger.warning(f"Feed failed ({source_name}): {e}")

    return fresh_items if fresh_items else fallback_items[:max_items]


def send_ntfy_alert(title: str, body: str, priority: str = "default", tags: str = "newspaper,white_check_mark") -> bool:
    try:
        resp = requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=body.encode("utf-8"),
            headers={
                "Title": title,
                "Priority": priority,
                "Tags": tags,
            },
            timeout=15,
        )
        resp.raise_for_status()
        logger.info(f"Push sent successfully ({resp.status_code}): {title}")
        return True
    except Exception as e:
        logger.error(f"Failed to send ntfy alert: {e}")
        return False


def run_hourly_cycle(cycle_num: int, start_time: datetime) -> None:
    now = datetime.now()
    uptime_hrs = round((now - start_time).total_seconds() / 3600, 2)
    seen = load_seen_titles()
    news_items = fetch_latest_finance_news(seen, max_items=5)
    save_seen_titles(seen)

    time_label = now.strftime("%d-%b %I:%M %p")
    header = f"alert_fin_news | #{cycle_num} ({time_label})"

    if news_items:
        lines = [f"Server Alive (Uptime: {uptime_hrs}h) | Latest Finance Headlines:
"]
        for idx, item in enumerate(news_items, 1):
            lines.append(f"{idx}. [{item['source']}] {item['title']}")
        body = "
".join(lines)
    else:
        body = f"Server Alive (Uptime: {uptime_hrs}h) | Heartbeat OK (RSS feeds temporarily unreachable)."

    send_ntfy_alert(title=header, body=body, priority="default", tags="newspaper,white_check_mark")


def main() -> None:
    start_time = datetime.now()
    logger.info(f"Starting alert_fin_news daemon | Topic: {NTFY_TOPIC} | Interval: {INTERVAL_SECONDS}s")

    # Send immediate startup confirmation + first batch of headlines
    cycle = 1
    run_hourly_cycle(cycle, start_time)

    while True:
        try:
            time.sleep(INTERVAL_SECONDS)
            cycle += 1
            run_hourly_cycle(cycle, start_time)
        except KeyboardInterrupt:
            logger.info("alert_fin_news stopped manually.")
            send_ntfy_alert(
                title="alert_fin_news Stopped",
                body=f"Bot stopped manually at {datetime.now().strftime('%d-%b %I:%M %p')}.",
                priority="high",
                tags="octagonal_sign",
            )
            break
        except Exception as e:
            logger.exception(f"Unexpected error in main loop: {e}")
            time.sleep(60)


if __name__ == "__main__":
    main()
