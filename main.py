import os
import json
import requests
import feedparser
from bs4 import BeautifulSoup

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = "@JangWatch"
RSS = "https://rsshub.app/telegram/channel/Ali_bk_8"
STATE_FILE = "sent_posts.json"

API = f"https://api.telegram.org/bot{TOKEN}"

def send_message(text):
    r = requests.post(
        f"{API}/sendMessage",
        data={
            "chat_id": CHANNEL,
            "text": text[:4096],
            "disable_web_page_preview": False
        },
        timeout=30
    )
    r.raise_for_status()
    return r.json()["ok"]

def main():
    feed = feedparser.parse(RSS)

    if not feed.entries:
        print("No RSS entries found")
        return

    # اولین اجرا: فقط آخرین شناسه را ثبت کن؛
    # خبرهای قدیمی را منتشر نکن.
    if not os.path.exists(STATE_FILE):
        latest = feed.entries[0].get("id") or feed.entries[0].get("link")
        with open(STATE_FILE, "w") as f:
            json.dump({"latest": latest}, f)
        print("Initialized without posting old news")
        return

    with open(STATE_FILE) as f:
        state = json.load(f)

    latest_seen = state.get("latest")
    entries = list(reversed(feed.entries))
    ids = [e.get("id") or e.get("link") for e in entries]

    if latest_seen not in ids:
        print("Previous post not found; skipping to avoid duplicates")
        return

    new_entries = entries[ids.index(latest_seen) + 1:]

    for entry in new_entries:
        description = entry.get("description", "")
        soup = BeautifulSoup(description, "html.parser")
        text = soup.get_text("\n", strip=True)
        link = entry.get("link", "")

        message = f"{text}\n\nمنبع: {link}" if text else f"منبع: {link}"

        if send_message(message):
            state["latest"] = entry.get("id") or link
            with open(STATE_FILE, "w") as f:
                json.dump(state, f)

    print("Finished")

if __name__ == "__main__":
    main()
