
import os
import json
import requests
import feedparser
from bs4 import BeautifulSoup

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = "@JangWatch"

RSS = "https://rsshub.rss3.workers.dev/telegram/channel/Ali_bk_8"

STATE_FILE = "sent_posts.json"
API = f"https://api.telegram.org/bot{TOKEN}"


def load_state():
    if not os.path.exists(STATE_FILE):
        return {"latest": None}

    with open(STATE_FILE, "r") as file:
        return json.load(file)


def save_state(state):
    with open(STATE_FILE, "w") as file:
        json.dump(state, file)


def send_message(message):
    response = requests.post(
        f"{API}/sendMessage",
        data={
            "chat_id": CHANNEL,
            "text": message[:4096],
            "disable_web_page_preview": False
        },
        timeout=30
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise Exception(result)

    return True


def publish(entry):
    description = entry.get("description", "")
    soup = BeautifulSoup(description, "html.parser")

    text = soup.get_text("\n", strip=True)
    link = entry.get("link", "")

    message = f"{text}\n\nمنبع: {link}"

    return send_message(message)


def main():
    feed = feedparser.parse(RSS)

    if not feed.entries:
        print("No RSS entries found")
        return

    entries = list(reversed(feed.entries))
    state = load_state()

    latest_seen = state.get("latest")

    if latest_seen is None:
        latest = entries[-1]
        state["latest"] = latest.get("id") or latest.get("link")
        save_state(state)
        print("Initialized. Waiting for new posts.")
        return

    ids = [
        entry.get("id") or entry.get("link")
        for entry in entries
    ]

    if latest_seen not in ids:
        print("Previous post not found. Skipping.")
        return

    new_entries = entries[ids.index(latest_seen) + 1:]

    for entry in new_entries:
        if publish(entry):
            state["latest"] = entry.get("id") or entry.get("link")
            save_state(state)
            print("Post sent successfully.")

    print("Finished.")


if __name__ == "__main__":
    main()
