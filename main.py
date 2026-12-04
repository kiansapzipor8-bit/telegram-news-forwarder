
import os
import json
import requests
import feedparser
from bs4 import BeautifulSoup, NavigableString, Tag
from urllib.parse import urlparse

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


def clean_text(text):
    text = text.replace("\xa0", " ")

    lines = []
    for line in text.splitlines():
        line = " ".join(line.split())

        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue

        if line.strip() == "Ali BK | EN/FA":
            continue

        lines.append(line)

    return "\n".join(lines).strip()


def get_entry_html(entry):
    if entry.get("description"):
        return entry.get("description")

    if entry.get("content"):
        return entry.content[0].value

    return entry.get("summary", "")


def extract_content(entry):
    soup = BeautifulSoup(
        get_entry_html(entry),
        "html.parser"
    )

    events = []
    buffer = []
    seen_media = set()

    def flush_text():
        text = clean_text("".join(buffer))
        buffer.clear()

        if text:
            events.append({
                "type": "text",
                "value": text
            })

    def walk(node):
        if isinstance(node, NavigableString):
            buffer.append(str(node))
            return

        if not isinstance(node, Tag):
            return

        name = node.name.lower()

        if name == "img":
            url = node.get("src")

            flush_text()

            if url and url not in seen_media:
                seen_media.add(url)
                events.append({
                    "type": "photo",
                    "value": url
                })

            return

        if name == "video":
            url = node.get("src")

            if not url:
                source = node.find("source")
                if source:
                    url = source.get("src")

            flush_text()

            if url and url not in seen_media:
                seen_media.add(url)
                events.append({
                    "type": "video",
                    "value": url
                })

            return

        if name == "br":
            buffer.append("\n")
            return

        block_tags = {
            "p", "div", "blockquote",
            "li", "h1", "h2", "h3"
        }

        if name in block_tags and buffer:
            if not buffer[-1].endswith("\n"):
                buffer.append("\n")

        for child in node.children:
            walk(child)

        if name in block_tags:
            buffer.append("\n")

    for child in soup.contents:
        walk(child)

    flush_text()

    return events


def send_text(text):
    while text:
        chunk = text[:4000]
        text = text[4000:]

        telegram_request(
            "sendMessage",
            {
                "chat_id": CHANNEL,
                "text": chunk
            }
        )

        print("Text sent successfully.")


def send_media(url, media_type):
    response = requests.get(url, timeout=90)
    response.raise_for_status()

    if len(response.content) > MAX_FILE_SIZE:
        raise Exception("Media file is too large")

    filename = urlparse(url).path.split("/")[-1]

    if media_type == "video":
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
            "chat_id": CHANNEL
        },
        {
            field: (filename or "media", response.content, content_type)
        }
    )

    print(media_type, "sent successfully.")


def publish(entry):
    events = extract_content(entry)

    if not events:
        print("Empty post. Skipping.")
        return False

    for event in events:
        if event["type"] == "text":
            send_text(event["value"])

        else:
            send_media(
                event["value"],
                event["type"]
            )

    print("Post published successfully.")
    return True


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
        print("Keeping previous history. No posts skipped.")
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

        except Exception as error:
            print("Post error:", error)
            break

    print("Finished.")


if __name__ == "__main__":
    main()
