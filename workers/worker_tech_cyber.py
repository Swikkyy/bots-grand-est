"""Ouvrier Tech & Cyber : CERT-FR, BleepingComputer, hardware/OS, IA (flux RSS gratuits)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from common.base import make_item, run_worker
from common.feeds import entry_datetime, entry_text, fetch_feed, google_news_url

WORKER_NAME = "worker_tech_cyber"
CATEGORY = "tech_cyber"
WINDOW_H = 75  # vendredi 8h -> lundi 8h inclus

HW_RE = r"windows|ssd|\bram\b|dram|nand|processeur|cpu|gpu|nvidia|intel|amd|répar|repar|obsolescence|linux|laptop|pc portable|reconditionn"
AI_RE = r"\bia\b|\bai\b|intelligence artificielle|llm|openai|anthropic|mistral|gemini|claude|chatgpt|modèle|model"

FEEDS = [
    {"name": "CERT-FR Alertes", "url": "https://www.cert.ssi.gouv.fr/alerte/feed/", "topic": "cyber", "lang": "fr", "max": 8, "alert": True},
    {"name": "CERT-FR Avis", "url": "https://www.cert.ssi.gouv.fr/avis/feed/", "topic": "cyber", "lang": "fr", "max": 5},
    {"name": "BleepingComputer", "url": "https://www.bleepingcomputer.com/feed/", "topic": "cyber", "lang": "en", "max": 10},
    {"name": "The Hacker News", "url": "https://feeds.feedburner.com/TheHackersNews", "topic": "cyber", "lang": "en", "max": 6},
    {"name": "Next", "url": "https://next.ink/feed/", "topic": "hardware", "lang": "fr", "max": 6, "include": HW_RE},
    {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/index", "topic": "hardware", "lang": "en", "max": 6, "include": HW_RE},
    {"name": "Google News · fin de support Windows", "url": google_news_url("fin de support Windows when:7d"), "topic": "hardware", "lang": "fr", "max": 4},
    {"name": "Google News · prix SSD RAM", "url": google_news_url("prix SSD RAM hausse when:7d"), "topic": "hardware", "lang": "fr", "max": 4},
    {"name": "Google News · réparabilité", "url": google_news_url("indice de réparabilité ordinateurs when:14d"), "topic": "hardware", "lang": "fr", "max": 3},
    {"name": "Numerama", "url": "https://www.numerama.com/feed/", "topic": "ia", "lang": "fr", "max": 6, "include": AI_RE},
    {"name": "The Verge · IA", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "topic": "ia", "lang": "en", "max": 6},
    {"name": "Hugging Face Blog", "url": "https://huggingface.co/blog/feed.xml", "topic": "ia", "lang": "en", "max": 4},
]


def collect(ctx) -> list:
    limit = datetime.now(timezone.utc) - timedelta(hours=WINDOW_H)
    items, failures = [], 0
    for feed_cfg in FEEDS:
        try:
            feed = fetch_feed(feed_cfg["url"])
            if feed.bozo and not feed.entries:
                raise ValueError(f"flux illisible ({feed.bozo_exception})")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            ctx.warn(f"{feed_cfg['name']}: {exc}")
            continue
        taken = 0
        include = re.compile(feed_cfg["include"], re.I) if feed_cfg.get("include") else None
        for entry in feed.entries:
            if taken >= feed_cfg["max"]:
                break
            dt = entry_datetime(entry)
            if dt and dt < limit:
                continue
            title = entry.get("title", "").strip()
            content = entry_text(entry, 3000)
            if include and not include.search(f"{title} {content[:400]}"):
                continue
            taken += 1
            items.append(make_item(
                title=title, url=entry.get("link", ""), source=feed_cfg["name"],
                summary=content[:400], published_at=dt.isoformat() if dt else None,
                tags=[feed_cfg["topic"]], lang=feed_cfg["lang"],
                data={"topic": feed_cfg["topic"], "content": content,
                      "alert": bool(feed_cfg.get("alert"))}))
    if failures == len(FEEDS):
        raise RuntimeError("Tous les flux Tech/Cyber ont échoué")
    return items


if __name__ == "__main__":
    run_worker(WORKER_NAME, CATEGORY, collect, "Veille cyber, hardware/OS et IA (RSS)")
