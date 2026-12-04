
import os
import json
import requests
import feedparser
from bs4 import BeautifulSoup

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = "@JangWatch"

RSS = "https://rsshub.rss3.workers.dev/telegram/channel/Ali_bk_8"
API = f"https://api.telegram.org/bot{TOKEN}"

STATE_FILE = "sent_posts.json"
MAX_FILE_SIZE = 49 * 1024 * 1024


def load_state():
    if not os.path.exists(STATE_FILE):
        return {"latest": None}

    with open(STATE_FILE, "r") as file:
        return json.load(file)


def save_state(state):
    with open(STATE_FILE, "w") as file:
        json.dump(state, file)


def telegram_request(method, data=None, files=None):
    response = requests.post(
        f"{API}/{method}",
        data=data,
        files=files,
        timeout=120
    )

    response.raise_for_status()
    result = response.json()

    if not result.get("ok"):
        raise Exception(result.get("description", "Telegram error"))

    return result


def send_text(text):
    for start in range(0, len(text), 4000):
        telegram_request(
            "sendMessage",
            {
                "chat_id": CHANNEL,
                "text": text[start:start + 4000]
            }
        )


def extract_content(entry):
    soup = BeautifulSoup(
        entry.get("description", ""),
        "html.parser"
    )

    media = []

    for element in soup.find_all(["video", "img"]):
        url = element.get("src")

        if url and url not in media:
            media.append(url)

        element.decompose()

    text = soup.get_text("\n", strip=True)

    text = "\n".join(
        line.strip()
        for line in text.splitlines()
        if line.strip()
    )

    return text, media


def send_media(url, caption=""):
    response = requests.get(url, timeout=90)
    response.raise_for_status()

    if len(response.content) > MAX_FILE_SIZE:
        raise Exception("Media file is too large")

    filename = url.split("?")[0].split("/")[-1]

    if filename.lower().endswith(".mp4"):
        method = "sendVideo"
        field = "video"
        content_type = "video/mp4"
    else:
        method = "sendPhoto"
        field = "photo"
        content_type = "image/jpeg"

    telegram_request(
        method,
        {
            "chat_id": CHANNEL,
            "caption": caption[:1024]
        },
        {
            field: (filename, response.content, content_type)
        }
    )


def publish(entry):
    text, media = extract_content(entry)
    message = text.strip()

    if not message and not media:
        print("Empty post. Skipping.")
        return False

    if not media:
        send_text(message)
        return True

    caption = message if len(message) <= 1024 else ""

    if message and not caption:
        send_text(message)

    sent_media = 0

    for url in media:
        try:
            current_caption = caption if sent_media == 0 else ""
            send_media(url, current_caption)

            sent_media += 1
            print("Media sent successfully.")

        except Exception as error:
            print("Media error:", error)

    if sent_media == 0 and caption:
        send_text(message)

    return sent_media > 0 or bool(message)


def main():
    print("Checking RSS...")

    feed = feedparser.parse(RSS)

    if not feed.entries:
        print("No RSS entries found.")
        return

    entries = list(reversed(feed.entries))
    state = load_state()

    ids = [
        entry.get("id") or entry.get("link")
        for entry in entries
    ]

    latest = state.get("latest")

    if latest is None:
        state["latest"] = ids[-1]
        save_state(state)
        print("Initialized. Waiting for new posts.")
        return

    if latest not in ids:
        print("Previous post not found.")
        print("Updating baseline to newest post.")

        state["latest"] = ids[-1]
        save_state(state)
        return

    new_entries = entries[ids.index(latest) + 1:]

    if not new_entries:
        print("No new posts.")
        return

    for entry in new_entries:
        post_id = entry.get("id") or entry.get("link")

        try:
            if publish(entry):
                state["latest"] = post_id
                save_state(state)
                print("Post published successfully.")

        except Exception as error:
            print("Post error:", error)
            break

    print("Finished.")


if __name__ == "__main__":
    main()
