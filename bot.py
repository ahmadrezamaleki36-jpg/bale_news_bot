
import os
import time
import json
import threading
import re
import html
from http.server import HTTPServer, BaseHTTPRequestHandler

import requests
import feedparser

TOKEN = os.environ.get("TOKEN")
CHANNEL = "@JANKEW"
API = f"https://tapi.bale.ai/bot{TOKEN}/"

FEEDS = {
    "مهر": "https://www.mehrnews.com/rss",
    "ایسنا": "https://www.isna.ir/rss",
    "تابناک": "https://www.tabnak.ir/fa/rss/allnews",
    "خبرآنلاین": "https://www.khabaronline.ir/rss"
}

SEEN_FILE = "seen_news.json"
CHECK_INTERVAL = 15


def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen), f, ensure_ascii=False)


def get_feed(url):
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    return feedparser.parse(response.content)


def send_news(title, summary, source):
    message = (
        f"📰 {title}\n\n"
        f"{summary}\n\n"
        f"منبع: {source}"
    )

    result = requests.post(
        API + "sendMessage",
        data={"chat_id": CHANNEL, "text": message[:4000]},
        timeout=30
    ).json()

    print("پاسخ بله:", result)
    return result.get("ok", False)


def initialize_seen():
    seen = set()

    for source, url in FEEDS.items():
        try:
            feed = get_feed(url)
            for item in feed.entries:
                link = item.get("link", "")
                if link:
                    seen.add(source + ":" + link)
        except Exception as e:
            print("خطا در ثبت خبرهای قبلی:", source, e)

    save_seen(seen)
    return seen


def load_seen():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass

    print("ثبت خبرهای فعلی؛ هنوز خبری ارسال نمی‌شود.")
    return initialize_seen()


def news_loop():
    seen = load_seen()
    print("ربات خبری شروع شد.")

    while True:
        for source, url in FEEDS.items():
            try:
                print("بررسی:", source)
                feed = get_feed(url)

                # فقط یک خبر جدید از هر منبع در هر چرخه
                for item in reversed(feed.entries):
                    title = clean_text(item.get("title", ""))
                    link = item.get("link", "")
                    summary = clean_text(
                        item.get("summary", item.get("description", ""))
                    )

                    if not title or not link:
                        continue

                    news_id = source + ":" + link

                    if news_id in seen:
                        continue

                    if send_news(title, summary, source):
                        seen.add(news_id)
                        save_seen(seen)

                    break

            except Exception as e:
                print("خطا در", source, ":", e)

        print("۱۵ ثانیه تا بررسی بعدی")
        time.sleep(CHECK_INTERVAL)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

    def log_message(self, *args):
        pass


if not TOKEN:
    raise RuntimeError("متغیر TOKEN در Render تنظیم نشده است.")

threading.Thread(target=news_loop, daemon=True).start()

port = int(os.environ.get("PORT", 10000))
server = HTTPServer(("0.0.0.0", port), HealthHandler)
print("Web Service started on port", port)
server.serve_forever()
