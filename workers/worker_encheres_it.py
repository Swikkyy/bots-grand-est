"""Ouvrier Enchères IT : ventes publiques de matériel informatique dans le Grand Est.

Deux stratégies complémentaires (le scraping de sites est fragile par nature, d'où le double filet) :
  1. extraction des liens pertinents sur des pages de listing (SOURCES, à ajuster librement) ;
  2. requêtes Google News RSS ciblées « site: ».
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from common.base import http_get, make_item, run_worker
from common.feeds import entry_datetime, entry_text, fetch_feed, google_news_url
from common.geo import detect_departement, region_label

WORKER_NAME = "worker_encheres_it"
CATEGORY = "encheres"

SOURCES = [  # best-effort : adaptez les URLs si un site change
    {"name": "Interencheres", "url": "https://www.interencheres.com/materiel-informatique/"},
    {"name": "Agorastore", "url": "https://www.agorastore.fr/recherche?term=ordinateur+portable"},
    {"name": "Ventes Domaniales", "url": "https://www.encheres-domaine.gouv.fr/hermes/"},
]

RSS_QUERIES = [
    ("Interencheres", "site:interencheres.com (informatique OR ordinateurs) (Strasbourg OR Metz OR Nancy OR Reims OR Troyes OR Mulhouse OR Colmar OR Épinal) when:14d"),
    ("Agorastore", "site:agorastore.fr (ordinateurs OR informatique) Grand Est when:14d"),
    ("Ventes Domaniales", "vente domaniale matériel informatique Grand Est when:30d"),
    ("Presse", "vente aux enchères matériel informatique Grand Est liquidation when:14d"),
]

IT_RE = re.compile(r"informatique|ordinateur|pc portable|portables?\b|micro-?ordinateur|serveur|"
                   r"laptop|thinkpad|macbook|imprimante|photocopieur|écran|ecran|lot de pc|postes? de travail", re.I)


def scrape_listing(src: dict, ctx) -> list:
    html = http_get(src["url"]).text
    soup = BeautifulSoup(html, "html.parser")
    seen, items = set(), []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        label = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if href.startswith(("javascript:", "#", "mailto:")) or len(label) < 12:
            continue
        card = a.find_parent(["article", "li", "div"])
        card_text = re.sub(r"\s+", " ", card.get_text(" ", strip=True))[:500] if card else label
        blob = f"{label} {card_text}"
        if not IT_RE.search(blob):
            continue
        dep = detect_departement(blob)
        if not dep:
            continue
        url = urljoin(src["url"], href)
        if url in seen:
            continue
        seen.add(url)
        items.append(make_item(
            title=label, url=url, source=src["name"], summary=card_text, region=region_label(dep),
            tags=["enchères", src["name"].lower()],
            data={"kind": "enchere", "plateforme": src["name"], "departement": dep,
                  "organisme": src["name"], "region_confirmee": True}))
    return items[:25]


def collect_rss(ctx) -> list:
    limit = datetime.now(timezone.utc) - timedelta(days=30)
    items, failures = [], 0
    for platform, query in RSS_QUERIES:
        try:
            feed = fetch_feed(google_news_url(query))
        except Exception as exc:  # noqa: BLE001
            failures += 1
            ctx.warn(f"RSS enchères « {platform} »: {exc}")
            continue
        for entry in feed.entries[:8]:
            dt = entry_datetime(entry)
            if dt and dt < limit:
                continue
            title = entry.get("title", "")
            text = entry_text(entry, 500)
            dep = detect_departement(f"{title} {text}")
            items.append(make_item(
                title=title, url=entry.get("link", ""), source=f"{platform} (RSS)", summary=text,
                published_at=dt.isoformat() if dt else None, region=region_label(dep),
                tags=["enchères", "rss"],
                data={"kind": "enchere", "plateforme": platform, "departement": dep,
                      "organisme": platform, "region_confirmee": bool(dep)}))
    if failures == len(RSS_QUERIES):
        raise RuntimeError("Tous les flux RSS enchères ont échoué")
    return items


def collect(ctx) -> list:
    items, scrape_ok = [], 0
    for src in SOURCES:
        try:
            items += scrape_listing(src, ctx)
            scrape_ok += 1
        except Exception as exc:  # noqa: BLE001
            ctx.warn(f"Scraping {src['name']}: {exc}")
    try:
        items += collect_rss(ctx)
    except Exception as exc:  # noqa: BLE001
        ctx.warn(f"collect_rss: {exc}")
    return items


if __name__ == "__main__":
    run_worker(WORKER_NAME, CATEGORY, collect,
               "Enchères publiques de matériel informatique (Grand Est)")
