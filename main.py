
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

MAX_FILE_SIZE = 49 * 1024 * 1024


def load_state():
    if not os.path.exists(STATE_FILE):
        return {"latest": None}

    with open(STATE_FILE, "r") as file:
        return json.load(file)


def save_state(state):
    with open(STATE_FILE, "w") as file:
        json.dump(state, file)


def send_text(text):
    chunks = [text[i:i + 4000] for i in range(0, len(text), 4000)]

    for chunk in chunks:
        response = requests.post(
            f"{API}/sendMessage",
            data={
                "chat_id": CHANNEL,
                "text": chunk
            },
            timeout=30
        )
        response.raise_for_status()

        if not response.json().get("ok"):
            raise Exception(response.text)


def extract_content(entry):
    description = entry.get("description", "")
    soup = BeautifulSoup(description, "html.parser")

    for element in soup.select(".rsshub-quote"):
        element.decompose()

    for element in soup.find_all("blockquote"):
        element.decompose()

    videos = [
        element.get("src")
        for element in soup.find_all("video")
        if element.get("src")
    ]

    images = [
        element.get("src")
        for element in soup.find_all("img")
        if element.get("src")
    ]

    text_elements = soup.get_text("\n", strip=True)
    text = "\n".join(
        line.strip()
        for line in text_elements.splitlines()
        if line.strip()
    )

    media = []
    for url in videos + images:
        if url not in media:
            media.append(url)

    return text, media


def send_media(url, caption=""):
    response = requests.get(
        url,
        timeout=60
    )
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
        content_type = response.headers.get(
            "Content-Type", "image/jpeg"
        )

    result = requests.post(
        f"{API}/{method}",
        data={
            "chat_id": CHANNEL,
            "caption": caption
        },
        files={
            field: (filename, response.content, content_type)
        },
        timeout=120
    )

    result.raise_for_status()

    if not result.json().get("ok"):
        raise Exception(result.text)


def publish(entry):
    text, media = extract_content(entry)

    link = entry.get("link", "")
    message = text

    if link:
        message += f"\n\nمنبع: {link}"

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
    feed = feedparser.parse(RSS)

    if not feed.entries:
        print("No RSS entries found")
        return

    entries = list(reversed(feed.entries))
    state = load_state()

    ids = [
        entry.get("id") or entry.get("link")
        for entry in entries
    ]

    latest_seen = state.get("latest")

    if latest_seen is None:
        latest = entries[-1]
        state["latest"] = (
            latest.get("id") or latest.get("link")
        )
        save_state(state)
        print("Initialized. Waiting for new posts.")
        return

    if latest_seen not in ids:
        print("Previous post not found. Skipping.")
        return

    new_entries = entries[ids.index(latest_seen) + 1:]

    for entry in new_entries:
        try:
            if publish(entry):
                state["latest"] = (
                    entry.get("id") or entry.get("link")
                )
                save_state(state)
                print("Post published successfully.")

        except Exception as error:
            print("Post error:", error)
            break

    print("Finished.")


if __name__ == "__main__":
    main()
