#!/usr/bin/env python3
"""Daily digest of new videos from YouTube channels, using public RSS feeds only.

No API keys and no external packages: standard library only.
Edit channels.txt to change the list (one @handle or UC... channel id per line).
"""

import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ATOM = {"a": "http://www.w3.org/2005/Atom"}
CHANNEL_ID = re.compile(r'"channelId":"(UC[\w-]{22})"')
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; daily-digest/1.0)"}
WINDOW_HOURS = int(os.environ.get("WINDOW_HOURS", "48"))


def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def channel_id(entry):
    if entry.startswith("UC") and len(entry) == 24:
        return entry
    handle = entry.lstrip("@")
    match = CHANNEL_ID.search(get("https://www.youtube.com/@" + handle))
    return match.group(1) if match else None


def recent_videos(cid, since):
    root = ET.fromstring(get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid))
    found = []
    for entry in root.findall("a:entry", ATOM):
        published = entry.findtext("a:published", default="", namespaces=ATOM)
        try:
            when = datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            continue
        if when < since:
            continue
        found.append({
            "channel": entry.findtext("a:author/a:name", default="?", namespaces=ATOM),
            "title": entry.findtext("a:title", default="", namespaces=ATOM),
            "when": when,
            "link": entry.findtext("a:link", default="", namespaces=ATOM),
        })
    return found


def main():
    since = datetime.now(timezone.utc) - timedelta(hours=WINDOW_HOURS)
    with open("channels.txt", encoding="utf-8") as fh:
        entries = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

    rows, notes = [], []
    for entry in entries:
        try:
            cid = channel_id(entry)
            if not cid:
                notes.append(entry + ": could not resolve the channel id")
                continue
            videos = recent_videos(cid, since)
            if not videos:
                notes.append(entry + ": no new videos in the last " + str(WINDOW_HOURS) + "h")
                continue
            rows.extend(videos)
        except Exception as exc:
            notes.append(entry + ": " + type(exc).__name__ + ": " + str(exc))

    rows.sort(key=lambda v: v["when"], reverse=True)
    now = datetime.now(timezone.utc)
    lines = [
        "# Channel digest - " + now.strftime("%Y-%m-%d %H:%M") + " UTC",
        "",
        "Window: last " + str(WINDOW_HOURS) + " hours. Channels checked: " + str(len(entries)) + ".",
        "",
    ]
    if rows:
        lines.append("| Channel | Video | Published (UTC) |")
        lines.append("| --- | --- | --- |")
        for v in rows:
            lines.append("| " + v["channel"] + " | [" + v["title"] + "](" + v["link"] + ") | " + v["when"].strftime("%Y-%m-%d %H:%M") + " |")
    else:
        lines.append("No new videos in this window.")
    if notes:
        lines.extend(["", "## Notes", ""] + ["- " + note for note in notes])
    lines.append("")

    report = "\n".join(lines)
    os.makedirs("reports", exist_ok=True)
    with open("reports/latest.md", "w", encoding="utf-8") as fh:
        fh.write(report)
    with open("reports/" + now.strftime("%Y-%m-%d") + ".md", "w", encoding="utf-8") as fh:
        fh.write(report)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
