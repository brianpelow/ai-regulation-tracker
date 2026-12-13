"""Regulatory feed sources for AI Regulation Tracker."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import feedparser
import httpx


@dataclass
class RegulatoryItem:
    """A single regulatory development."""
    title: str
    url: str
    agency: str
    summary: str = ""
    published: str = ""
    relevance_score: float = 0.0
    ai_relevant: bool = False


FEEDS = [
    ("OCC", "https://www.occ.gov/rss/occ_news.xml"),
    ("OCC", "https://www.occ.gov/rss/occ_bulletins.xml"),
    ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    ("CFPB", "https://www.consumerfinance.gov/about-us/newsroom/feed/"),
    # FDIC publishes its feeds through GovDelivery; the old fdic.gov rss.xml no longer serves.
    ("FDIC", "https://public.govdelivery.com/topics/USFDIC_26/feed.rss"),
    ("FDIC", "https://public.govdelivery.com/topics/USFDIC_19/feed.rss"),
    # SEC moved its press release feed; sec.gov also requires a declared User-Agent.
    ("SEC", "https://www.sec.gov/news/pressreleases.rss"),
    ("FCA", "https://www.fca.org.uk/news/rss.xml"),
    ("ECB", "https://www.ecb.europa.eu/rss/press.html"),
]

AI_KEYWORDS = [
    "artificial intelligence", "machine learning", "AI", "automated decision",
    "algorithmic", "model risk", "explainability", "model governance",
    "automated underwriting", "credit model", "fair lending algorithm",
    "AI governance", "model validation", "automated valuation",
    "predictive model", "neural network", "large language model", "LLM",
    "generative AI", "GenAI", "AI Act", "model risk management",
    "SR 11-7", "OCC 2011-12", "SR 26-2", "OCC 2026-13",
    "agentic", "AI agent", "AI agents",
    "automated system", "decision engine",
    "risk model", "compliance automation", "RegTech", "SupTech",
]

# Per-feed entry counts from the most recent fetch, so a digest can say which
# sources returned nothing instead of implying full coverage.
FEED_HEALTH: dict[str, int] = {}

# sec.gov rejects requests without a declared User-Agent that names the requester.
USER_AGENT = (
    "ai-regulation-tracker/0.3 (+https://github.com/brianpelow/ai-regulation-tracker; "
    "103862833+brianpelow@users.noreply.github.com)"
)


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    """Match a keyword as a whole term, never as a fragment of another word.

    Acronyms (all upper case, e.g. AI, LLM, RFI) match case-sensitively, so
    "AI" does not match "said" or "Chair". Phrases match case-insensitively.
    """
    flags = 0 if keyword.isupper() else re.IGNORECASE
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(keyword) + r"(?![A-Za-z0-9])", flags)


def _matches_any(text: str, keywords: list[str]) -> bool:
    return any(_keyword_pattern(kw).search(text) for kw in keywords)

HORIZON_KEYWORDS = [
    "proposed rule", "comment period", "request for information", "RFI",
    "advance notice", "ANPR", "notice of proposed", "final rule",
    "effective date", "compliance date", "examination guidance",
    "supervisory letter", "interagency", "consultation paper",
]


# Date formats feedparser cannot read, seen in live feeds, with the feed's local zone.
# FCA: "Friday, December 11, 2026 - 16:10", in UK local time.
_EXTRA_DATE_FORMATS = [("%A, %B %d, %Y - %H:%M", ZoneInfo("Europe/London"))]


def entry_datetime(entry: dict) -> datetime | None:
    """Publication time of a feed entry in UTC, or None if no date can be read."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc)
    raw = (entry.get("published") or entry.get("updated") or "").strip()
    for fmt, zone in _EXTRA_DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=zone).astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def _is_recent(entry: dict, cutoff: datetime) -> bool:
    """True when the entry was published on or after the cutoff.

    An entry with no readable date is excluded: a digest headed "New This
    Week" must not carry items whose age it cannot establish.
    """
    published_at = entry_datetime(entry)
    return published_at is not None and published_at >= cutoff


def fetch_feed(url: str, timeout: float = 20.0) -> feedparser.FeedParserDict:
    """Fetch and parse one feed with a hard timeout.

    feedparser.parse(url) sets no network timeout, so one slow feed can hang
    the whole run. Fetch with httpx, then parse the bytes. The HTTP status is
    recorded on the result as `status`; any network error yields an empty feed.
    """
    try:
        response = httpx.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            follow_redirects=True,
        )
    except httpx.HTTPError as exc:
        empty = feedparser.parse(b"")
        empty["status"] = f"error: {type(exc).__name__}"
        return empty
    feed = feedparser.parse(response.content)
    feed["status"] = response.status_code
    return feed


def fetch_all_feeds(max_age_days: int = 7) -> list[RegulatoryItem]:
    """Fetch items from all regulatory RSS feeds."""
    items = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    FEED_HEALTH.clear()
    for agency, url in FEEDS:
        FEED_HEALTH.setdefault(url, 0)
        try:
            feed = fetch_feed(url)
            FEED_HEALTH[url] = len(feed.entries)
            for entry in feed.entries[:15]:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                summary = entry.get("summary", entry.get("description", ""))[:600]
                published = entry.get("published", "")
                if not _is_recent(entry, cutoff):
                    continue

                if title and link:
                    items.append(RegulatoryItem(
                        title=title,
                        url=link,
                        agency=agency,
                        summary=summary,
                        published=published,
                    ))
        except Exception as e:
            print(f"[sources] Failed to fetch {agency}: {e}")
            continue

    return items


def fetch_eu_ai_act() -> list[RegulatoryItem]:
    """Fetch EU AI Act developments."""
    items = []
    try:
        with httpx.Client(timeout=15) as client:
            r = client.get(
                "https://hn.algolia.com/api/v1/search",
                params={
                    "query": "EU AI Act regulation enforcement",
                    "tags": "story",
                    "numericFilters": f"created_at_i>{int((datetime.now(timezone.utc) - timedelta(days=7)).timestamp())}",
                    "hitsPerPage": 5,
                }
            )
            if r.status_code == 200:
                for hit in r.json().get("hits", []):
                    title = hit.get("title", "")
                    url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
                    if title and _matches_any(title, ["AI Act", "EU AI", "artificial intelligence act"]):
                        items.append(RegulatoryItem(
                            title=title,
                            url=url,
                            agency="EU / HackerNews",
                            summary=f"HN points: {hit.get('points', 0)}",
                        ))
    except Exception as e:
        print(f"[sources] EU AI Act fetch failed: {e}")
    return items


def is_ai_relevant(item: RegulatoryItem) -> bool:
    """Check if an item is relevant to AI/ML governance."""
    return _matches_any(item.title + " " + item.summary, AI_KEYWORDS)


def is_horizon_item(item: RegulatoryItem) -> bool:
    """Check if an item is forward-looking (proposed rules, comment periods)."""
    return _matches_any(item.title + " " + item.summary, HORIZON_KEYWORDS)


def gather_all() -> tuple[list[RegulatoryItem], list[RegulatoryItem]]:
    """Gather all items, return (current, horizon) lists."""
    all_items = fetch_all_feeds() + fetch_eu_ai_act()
    ai_items = [i for i in all_items if is_ai_relevant(i)]
    horizon = [i for i in ai_items if is_horizon_item(i)]
    current = [i for i in ai_items if not is_horizon_item(i)]
    return current[:8], horizon[:4]