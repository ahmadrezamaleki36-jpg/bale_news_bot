
import feedparser
import requests
import time
import json
import os
import re
import html

TOKEN = "6567176:C9T-HgRnJfkPm99051tVE61WJfQd_AXN1tU"
CHANNEL = "@JANKEW"

API = f"https://tapi.bale.ai/bot{TOKEN}/"

FEEDS = {
    "مهر": "https://www.mehrnews.com/rss",
    "ایسنا": "https://www.isna.ir/rss",
    "تابناک": "https://www.tabnak.ir/fa/rss/allnews",
    "خبرآنلاین": "https://www.khabaronline.ir/rss"
}

SEEN_FILE = "seen_news.json"


def clean_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def get_media(item):
    image = None
    video = None

    for key in ["media_content", "media_thumbnail"]:
        for media in item.get(key, []):
            url = media.get("url", "")
            media_type = media.get("type", "")

            if media_type.startswith("video/"):
                video = url
            elif media_type.startswith("image/") or key == "media_thumbnail":
                image = image or url

    for link in item.get("links", []):
        url = link.get("href", "")
        media_type = link.get("type", "")

        if media_type.startswith("video/"):
            video = video or url
        elif media_type.startswith("image/"):
            image = image or url

    return image, video


def get_description(item):
    content = item.get("content", [])

    if content:
        return clean_text(content[0].get("value", ""))

    return clean_text(item.get("description", ""))


def send_request(method, data=None, files=None):
    response = requests.post(
        API + method,
        data=data,
        files=files,
        timeout=40
    )

    result = response.json()
    print(method, result)

    return result.get("ok", False)


def send_news(title, description, image, video):
    caption = f"📰 {title}"

    if description:
        caption += "\n\n" + description[:700]

    if video:
        try:
            if send_request(
                "sendVideo",
                data={
                    "chat_id": CHANNEL,
                    "video": video,
                    "caption": caption
                }
            ):
                return True
        except Exception as e:
            print("خطای ویدئو:", e)

    if image:
        try:
            if send_request(
                "sendPhoto",
                data={
                    "chat_id": CHANNEL,
                    "photo": image,
                    "caption": caption
                }
            ):
                return True
        except Exception as e:
            print("خطای عکس:", e)

    return send_request(
        "sendMessage",
        data={
            "chat_id": CHANNEL,
            "text": caption
        }
    )


def get_feed(url):
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()
    return feedparser.parse(response.content)


if os.path.exists(SEEN_FILE):
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        seen = set(json.load(f))
else:
    seen = set()

    for source, url in FEEDS.items():
        feed = get_feed(url)

        for item in feed.entries:
            link = item.get("link", "")
            if link:
                seen.add(source + ":" + link)

    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen), f, ensure_ascii=False)


print("ربات شروع شد.")

while True:
    try:
        for source, url in FEEDS.items():
            print("بررسی:", source)

            feed = get_feed(url)

            for item in reversed(feed.entries):
                title = clean_text(item.get("title", ""))
                link = item.get("link", "")

                if not title or not link:
                    continue

                news_id = source + ":" + link

                if news_id in seen:
                    continue

                description = get_description(item)
                image, video = get_media(item)

                success = send_news(
                    title,
                    description,
                    image,
                    video
                )

                if success:
                    seen.add(news_id)

                    with open(SEEN_FILE, "w", encoding="utf-8") as f:
                        json.dump(list(seen), f, ensure_ascii=False)

                    print("خبر ارسال شد.")

    except Exception as e:
        print("خطا:", e)

    print("۱۵ ثانیه تا بررسی بعدی...")
    time.sleep(15)
