"""Outils RSS/Atom (feedparser) + Google News RSS."""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote_plus

import feedparser

from common.base import http_get, strip_html


def fetch_feed(url: str):
    resp = http_get(url)
    return feedparser.parse(resp.content)


def google_news_url(query: str, lang: str = "fr", country: str = "FR") -> str:
    return (f"https://news.google.com/rss/search?q={quote_plus(query)}"
            f"&hl={lang}&gl={country}&ceid={country}:{lang}")


def entry_datetime(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return datetime(*value[:6], tzinfo=timezone.utc)
    return None


def entry_text(entry, limit: int = 3000) -> str:
    content = ""
    if entry.get("content"):
        content = entry["content"][0].get("value", "")
    content = content or entry.get("summary", "") or entry.get("description", "")
    return strip_html(content)[:limit]
