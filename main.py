import os
import time
import sqlite3
import requests
import feedparser
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = "@JangWatch"
RSS_URL = "https://rsshub.app/telegram/channel/Ali_bk_8"

db = sqlite3.connect("sent.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS sent (id TEXT PRIMARY KEY)")
db.commit()

def send(method, data):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    return requests.post(url, data=data, timeout=30).json()

def publish(entry):
    soup = BeautifulSoup(entry.get("description", ""), "html.parser")
    text = soup.get_text("\n", strip=True)
    link = entry.get("link", "")
    text = (text[:3500] + "\n\n" if text else "") + f"منبع: {link}"

    image = soup.find("img")
    video = soup.find("video")

    if video and video.get("src"):
        result = send("sendVideo", {
            "chat_id": CHANNEL,
            "video": urljoin(link, video["src"]),
            "caption": text[:1000]
        })
    elif image and image.get("src"):
        result = send("sendPhoto", {
            "chat_id": CHANNEL,
            "photo": urljoin(link, image["src"]),
            "caption": text[:1000]
        })
    else:
        result = send("sendMessage", {
            "chat_id": CHANNEL,
            "text": text,
            "disable_web_page_preview": False
        })

    if not result.get("ok"):
        print("Telegram error:", result)
        return False
    return True

while True:
    try:
        feed = feedparser.parse(RSS_URL)
        for entry in reversed(feed.entries):
            post_id = entry.get("id") or entry.get("link")
            exists = db.execute(
                "SELECT 1 FROM sent WHERE id=?", (post_id,)
            ).fetchone()

            if not exists and publish(entry):
                db.execute("INSERT INTO sent VALUES (?)", (post_id,))
                db.commit()

        print("RSS checked")
    except Exception as error:
        print("Error:", error)

    time.sleep(300)
