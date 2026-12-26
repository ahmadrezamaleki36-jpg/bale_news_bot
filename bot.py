
import os
import re
import html
import json
import time
import threading
import mimetypes
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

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

INTERVAL = 15
SEEN_FILE = "seen_news.json"
seen = set()
session = requests.Session()

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()

def save_seen():
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen), f, ensure_ascii=False)

def send_text(text):
    r = session.post(
        API + "sendMessage",
        data={"chat_id": CHANNEL, "text": text[:4000]},
        timeout=30
    )
    result = r.json()
    print("متن:", result, flush=True)
    return result.get("ok", False)

def send_media(method, media_url, caption):
    try:
        r = session.get(media_url, timeout=30, stream=True)
        r.raise_for_status()

        content_type = r.headers.get("Content-Type", "").lower()
        if method == "sendPhoto" and not content_type.startswith("image/"):
            return False
        if method == "sendVideo" and not content_type.startswith("video/"):
            return False

        files = {
            "photo" if method == "sendPhoto" else "video":
            ("media", r.raw, content_type)
        }

        result = session.post(
            API + method,
            data={"chat_id": CHANNEL, "caption": caption[:1000]},
            files=files,
            timeout=90
        ).json()

        print("رسانه:", result, flush=True)
        return result.get("ok", False)

    except Exception as e:
        print("خطای رسانه:", e, flush=True)
        return False

def media_from_item(item):
    for enclosure in item.get("enclosures", []):
        url = enclosure.get("href", "")
        kind = enclosure.get("type", "").lower()

        if url and kind.startswith("image/"):
            return "sendPhoto", url

        if url and kind.startswith("video/"):
            return "sendVideo", url

    for media in item.get("media_content", []):
        url = media.get("url", "")
        kind = media.get("type", "").lower()

        if url and kind.startswith("image/"):
            return "sendPhoto", url

        if url and kind.startswith("video/"):
            return "sendVideo", url

    return None, None

def process_feed(source, feed_url):
    response = session.get(feed_url, timeout=25)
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

        caption = f"📰 {title}\n\n{summary}"

        method, media_url = media_from_item(item)

        if method and media_url:
            success = send_media(method, media_url, caption)
            if not success:
                success = send_text(caption)
        else:
            success = send_text(caption)

        if success:
            seen.add(news_id)
            save_seen()

        break

def news_loop():
    global seen
    seen = load_seen()

    print("ربات خبری شروع شد.", flush=True)

    while True:
        for source, url in FEEDS.items():
            try:
                print("بررسی:", source, flush=True)
                process_feed(source, url)
            except Exception as e:
                print("خطا در", source, e, flush=True)

        print("مکث ۱۵ ثانیه‌ای", flush=True)
        time.sleep(INTERVAL)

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
