"""Report the health of every regulatory feed.

Prints agency, HTTP status, entry count and newest entry date for each feed.
In GitHub Actions, an empty or failing feed raises a warning annotation.
With --strict, any empty feed exits non-zero.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import feedparser

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tracker.sources import FEEDS, USER_AGENT  # noqa: E402


def newest(feed: feedparser.FeedParserDict) -> str:
    stamps = [
        e.get("published_parsed") or e.get("updated_parsed")
        for e in feed.entries
        if e.get("published_parsed") or e.get("updated_parsed")
    ]
    return time.strftime("%Y-%m-%d", max(stamps)) if stamps else "undated"


def main() -> int:
    strict = "--strict" in sys.argv
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    empty = []
    for agency, url in FEEDS:
        feed = feedparser.parse(url, agent=USER_AGENT)
        status = feed.get("status", "error")
        count = len(feed.entries)
        line = f"{agency:16} status={status!s:5} entries={count:3} newest={newest(feed):10} {url}"
        print(line)
        if count == 0:
            empty.append(url)
            if in_actions:
                print(f"::warning title=Empty feed::{agency} returned no entries ({status}) {url}")
    print(f"{len(FEEDS) - len(empty)} of {len(FEEDS)} feeds returned entries.")
    return 1 if strict and empty else 0


if __name__ == "__main__":
    sys.exit(main())
