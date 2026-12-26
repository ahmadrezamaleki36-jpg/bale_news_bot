
import os
import time
import re
import html
import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

import requests
import feedparser

TOKEN = os.environ.get("TOKEN")
CHANNEL = "@JANKEW"
API = f"https://tapi.bale.ai/bot{TOKEN}/" if TOKEN else ""

FEEDS = {
    "مهر": "https://www.mehrnews.com/rss",
    "ایسنا": "https://www.isna.ir/rss",
    "تابناک": "https://www.tabnak.ir/fa/rss/allnews",
    "خبرآنلاین": "https://www.khabaronline.ir/rss"
}

CHECK_INTERVAL = 15
SEEN_FILE = "seen_news.json"

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()

def save_seen():
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen), f, ensure_ascii=False)

seen = load_seen()

def send_news(title, summary, source):
    message = (
        f"📰 {title}\n\n"
        f"{summary}\n\n"
        f"منبع: {source}"
    )

    response = requests.post(
        API + "sendMessage",
        data={
            "chat_id": CHANNEL,
            "text": message[:4000]
        },
        timeout=30
    )

    result = response.json()
    print("پاسخ بله:", result, flush=True)

    return result.get("ok", False)

def news_loop():
    print("ربات خبری شروع شد.", flush=True)

    while True:
        for source, url in FEEDS.items():
            try:
                print("بررسی:", source, flush=True)

                response = requests.get(url, timeout=25)
                response.raise_for_status()
                feed = feedparser.parse(response.content)

                for item in reversed(feed.entries):
                    title = clean(item.get("title", ""))
                    summary = clean(
                        item.get("summary", item.get("description", ""))
                    )
                    link = item.get("link", "")

                    if not title or not link:
                        continue

                    news_id = source + ":" + link

                    if news_id in seen:
                        continue

                    if send_news(title, summary, source):
                        seen.add(news_id)
                        save_seen()

                    break

            except Exception as error:
                print("خطا در", source, error, flush=True)

        print("۱۵ ثانیه مکث...", flush=True)
        time.sleep(CHECK_INTERVAL)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

    def log_message(self, *args):
        pass

if not TOKEN:
    raise RuntimeError("TOKEN در Environment تنظیم نشده است.")

threading.Thread(target=news_loop, daemon=True).start()

port = int(os.environ.get("PORT", 10000))
server = HTTPServer(("0.0.0.0", port), Handler)

print("Web Service started on port", port, flush=True)
server.serve_forever()
