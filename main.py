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

def publish(entry):
    description = entry.get("description", "")
    soup = BeautifulSoup(description, "html.parser")
    text = soup.get_text("\n", strip=True)
    link = entry.get("link", "")
    message = f"{text}\n\nمنبع: {link}" if text else f"منبع: {link}"
    return send_message(message)

def main():
    feed = feedparser.parse(RSS)

    if not feed.entries:
        print("No RSS entries found")
        return

    entries = list(reversed(feed.entries))

    if not os.path.exists(STATE_FILE):
        latest = entries[-1].get("id") or entries[-1].get("link")
        with open(STATE_FILE, "w") as f:
            json.dump({"latest": latest}, f)
        print("Initialized")
        return

    with open(STATE_FILE) as f:
        state = json.load(f)

    latest_seen = state.get("latest")
    ids = [e.get("id") or e.get("link") for e in entries]

    if latest_seen is None:
        entry = entries[-1]
        if publish(entry):
            state["latest"] = ids[-1]
            with open(STATE_FILE, "w") as f:
                json.dump(state, f)
        return

    if latest_seen not in ids:
        print("Previous post not found; skipping")
        return

    new_entries = entries[ids.index(latest_seen) + 1:]

    for entry in new_entries:
        if publish(entry):
            state["latest"] = entry.get("id") or entry.get("link")
            with open(STATE_FILE, "w") as f:
                json.dump(state, f)

    print("Finished")

if __name__ == "__main__":
    main()
