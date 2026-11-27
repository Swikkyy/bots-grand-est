"""Ouvrier Composants d'occasion / reconditionnés (SSD, RAM, GPU, alims, cartes mères, pièces de portables).

Sources 100 % gratuites et publiques : flux RSS de bons plans + Google News RSS ciblé.
Volontairement PAS de scraping de Leboncoin / eBay / Vinted (CGU et protections anti-robots) :
les flux RSS sont la voie propre. Chaque source est isolée : un échec n'arrête jamais l'ouvrier.

Écrit uniquement data/raw/worker_composants_occasion.json (aucun envoi Discord).
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta, timezone

from common.base import make_item, run_worker, strip_html
from common.feeds import entry_datetime, entry_text, fetch_feed, google_news_url

WORKER_NAME = "worker_composants_occasion"
CATEGORY = "composants_occasion"
WINDOW_H = 75        # vendredi 8h -> lundi 8h inclus
MAX_ITEMS = 40       # on garde les mieux notés

# "optional": True -> un échec est journalisé mais ne dégrade pas le statut (URL non garantie)
FEEDS = [
    {"name": "Dealabs · nouveautés", "url": "https://www.dealabs.com/rss/nouveaux", "max": 80, "optional": True},
    {"name": "Dealabs · hot", "url": "https://www.dealabs.com/rss/hot", "max": 50, "optional": True},
    {"name": "Dealabs · composants PC", "url": "https://www.dealabs.com/rss/groupe/composants-pc", "max": 50, "optional": True},
    {"name": "GN · SSD reconditionné", "url": google_news_url("SSD NVMe OR SATA reconditionné OR occasion bon plan when:7d"), "max": 15},
    {"name": "GN · RAM lot", "url": google_news_url("barrette RAM DDR4 OR DDR5 SO-DIMM lot OR occasion OR reconditionné when:7d"), "max": 15},
    {"name": "GN · GPU occasion", "url": google_news_url("carte graphique occasion OR reconditionnée prix when:7d"), "max": 15},
    {"name": "GN · pièces portables pro", "url": google_news_url("batterie OR chargeur OR dalle ThinkPad OR Latitude OR EliteBook when:14d"), "max": 15},
    {"name": "GN · bons plans composants", "url": google_news_url("bon plan SSD OR RAM OR alimentation 1 To OR 2 To OR 32 Go when:7d"), "max": 15},
]

# ---------------------------------------------------------------- classification
EXCLUDE_RE = re.compile(r"batterie externe|power ?bank|batterie (de )?voiture|démarreur|trottinette|vélo|"
                        r"\bebike\b|chargeur (sans fil|voiture|téléphone|smartphone)|\bpowerstation\b", re.I)

# Ordre important : pièces de portables d'abord, le premier motif qui matche gagne.
COMPONENTS = [
    ("Batterie portable", re.compile(r"batterie.*(portable|laptop|\bpc\b|macbook|thinkpad|latitude|elitebook)|(thinkpad|latitude|elitebook).*batterie", re.I)),
    ("Chargeur portable", re.compile(r"chargeur.*(portable|laptop|\bpc\b|macbook|usb-?c|\b\d{2,3} ?w\b)|adaptateur secteur", re.I)),
    ("Dalle / écran portable", re.compile(r"\bdalle\b|écran (de remplacement|pour (pc )?portable)|lcd portable", re.I)),
    ("Pièce portable", re.compile(r"charnière|nappe|connecteur (dc|usb|jack)|clavier (pour )?(pc )?portable|pièces? détachées?", re.I)),
    ("SSD", re.compile(r"\bssd\b|nvme|\bm\.2\b", re.I)),
    ("Disque dur", re.compile(r"disques? durs?|\bhdd\b|ultrastar|\bexos\b|ironwolf", re.I)),
    ("RAM", re.compile(r"\bram\b|\bddr[345]l?\b|so-?dimm|\budimm\b|\becc\b|barrettes? (de )?(mémoire|ram)|mémoire vive", re.I)),
    ("GPU", re.compile(r"carte graphique|\bgpu\b|geforce|\brtx\b|\bgtx\b|radeon|\brx ?\d{3,4}\b|quadro", re.I)),
    ("Alimentation", re.compile(r"alimentation|\bpsu\b|\b80 ?plus\b", re.I)),
    ("Carte mère", re.compile(r"carte m[èe]re|motherboard|\bam[45]\b|\blga ?\d{3,4}\b", re.I)),
    ("Refroidissement", re.compile(r"ventirad|watercooling|\baio\b|ventilateur cpu|pâte thermique", re.I)),
]

RECO_RE = re.compile(r"reconditionn|refurb|remis à neuf|\bgrade ?[abc]\b", re.I)
USED_RE = re.compile(r"occasion|seconde main|\bused\b|open ?box|déclassé|déstockage pro", re.I)
LOT_WORD_RE = re.compile(r"\blots?\b|palette|en gros|wholesale|\bbulk\b|\bvrac\b", re.I)
LOT_QTY_RE = re.compile(r"\blots?\s*(?:de|d['’])?\s*(\d{1,4})\b|\b(\d{1,4})\s*(?:pièces|pieces|pcs|unités|unites)\b", re.I)

FLEET_RE = re.compile(r"thinkpad|thinkcentre|latitude|optiplex|precision|elitebook|probook|prodesk|elitedesk|zbook", re.I)
RARE_RE = re.compile(r"ddr3l?\b|\becc\b|carte m[èe]re (pour )?(pc )?portable|\bdalle\b|charnière|nappe", re.I)

PRICE_RE = re.compile(r"(\d{1,3}(?:[ \u202f\u00a0.]\d{3})+(?:[,.]\d{1,2})?|\d+(?:[,.]\d{1,2})?)\s?(?:€|eur\b|euros?\b)", re.I)
OLD_PRICE_RE = re.compile(r"(?:au lieu de|prix habituel|prix neuf|était à)\s*:?\s*(\d[\d \u202f\u00a0.,]*?)\s?(?:€|eur)", re.I)
DISC_RE = re.compile(r"-\s?(\d{1,2})\s?%")
KIT_RE = re.compile(r"\b(\d{1,2})\s?x\s?(\d{1,4})\s?(go|gb|to|tb)\b", re.I)
CAP_RE = re.compile(r"\b(\d{1,4}(?:[.,]\d)?)\s?(go|gb|to|tb)\b", re.I)


def _to_float(raw: str) -> float | None:
    s = raw.replace("\u202f", "").replace("\u00a0", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _capacity_gb(text: str) -> float | None:
    m = KIT_RE.search(text)
    if m:
        value, unit = int(m.group(1)) * float(m.group(2)), m.group(3).lower()
    else:
        m = CAP_RE.search(text)
        if not m:
            return None
        value, unit = float(m.group(1).replace(",", ".")), m.group(2).lower()
    return value * 1000 if unit in ("to", "tb") else value


def _specs(component: str, text: str) -> dict:
    low = text.lower()
    if component == "RAM":
        ddr = re.search(r"ddr([345])", low)
        return {"ddr": int(ddr.group(1)) if ddr else None,
                "format": "SO-DIMM" if "so-dimm" in low or "sodimm" in low else ("UDIMM" if "udimm" in low else None),
                "ecc": bool(re.search(r"\becc\b", low))}
    if component == "SSD":
        return {"interface": "NVMe" if re.search(r"nvme|m\.2", low) else ("SATA" if "sata" in low else None)}
    return {}


def score_offer(info: dict) -> tuple[int, list]:
    score, reasons = 3, []

    def bump(points, why):
        nonlocal score
        score += points
        reasons.append(f"{points:+d} {why}")

    qty = info["quantity"]
    if info["condition"] == "lot" or (qty and qty > 1):
        bump(3 if (qty or 0) >= 10 else 2 if (qty or 0) >= 5 else 1, f"achat en lot{f' ({qty} pièces)' if qty else ''}")
    if info["condition"] in ("reconditionné", "occasion"):
        bump(1, f"état {info['condition']}")
    d = info["discount_pct"]
    if d is not None:
        if d >= 50:
            bump(3, f"baisse de prix {d:.0f} %")
        elif d >= 30:
            bump(2, f"baisse de prix {d:.0f} %")
        elif d >= 15:
            bump(1, f"baisse de prix {d:.0f} %")
    if info["fleet_models"]:
        bump(2, "compatible flottes pro (" + ", ".join(info["fleet_models"][:3]) + ")")
    if info["rare"]:
        bump(1, "pièce rare/recherchée")
    if info["component"] in ("SSD", "RAM"):
        bump(1, "forte rotation en reconditionnement")
    return max(1, min(10, score)), reasons


def analyse_offer(title: str, text: str, source: str, url: str, published_at: str | None):
    """Retourne un item standard ou None si l'offre n'est pas pertinente."""
    title = strip_html(title)
    blob = f"{title} {text[:600]}"
    if EXCLUDE_RE.search(blob):
        return None
    component = next((name for name, rx in COMPONENTS if rx.search(title) or rx.search(blob)), None)
    if not component:
        return None

    qty_m = LOT_QTY_RE.search(blob)
    qty = int(next(g for g in qty_m.groups() if g)) if qty_m else None
    is_lot = bool(LOT_WORD_RE.search(blob)) or (qty is not None and qty > 1)
    if RECO_RE.search(blob):
        condition = "reconditionné"
    elif USED_RE.search(blob):
        condition = "occasion"
    elif is_lot:
        condition = "lot"
    else:
        condition = "neuf"

    prices = [_to_float(p) for p in PRICE_RE.findall(title)] or [_to_float(p) for p in PRICE_RE.findall(blob)]
    prices = [p for p in prices if p]
    price = prices[0] if prices else None
    old_m = OLD_PRICE_RE.search(blob)
    old_price = _to_float(old_m.group(1)) if old_m else None
    discount = None
    if price and old_price and old_price > price:
        discount = round((1 - price / old_price) * 100, 1)
    elif (m := DISC_RE.search(blob)):
        discount = float(m.group(1))

    fleet = sorted({m.lower() for m in FLEET_RE.findall(blob)})
    portable_part = component in ("Batterie portable", "Chargeur portable", "Dalle / écran portable", "Pièce portable")
    # Pertinence : occasion/reconditionné/lot, grosse promo (>= 30 %) sur du neuf,
    # ou pièce de rechange neuve pour un modèle de flotte pro (approvisionnement atelier)
    if condition == "neuf" and not ((discount and discount >= 30) or (portable_part and fleet)):
        return None

    capacity = _capacity_gb(title) if component in ("SSD", "Disque dur", "RAM") else None
    per_gb = round(price / capacity, 3) if price and capacity and not (qty and qty > 1) else None
    info = {
        "component": component, "condition": condition, "quantity": qty, "discount_pct": discount,
        "fleet_models": fleet,
        "rare": bool(RARE_RE.search(blob)),
    }
    score, reasons = score_offer(info)
    bits = [component, condition]
    if price:
        bits.append(f"{price:g} €" + (f" (-{discount:.0f} %)" if discount else ""))
    if per_gb:
        bits.append(f"{per_gb:.3f} €/Go")
    if qty:
        bits.append(f"lot de {qty}")
    return make_item(
        title=title, url=url, source=source, summary=" · ".join(bits), published_at=published_at,
        tags=["composants", component.lower(), condition],
        data={"kind": "composant", **info, "price_eur": price, "old_price_eur": old_price,
              "capacity_gb": capacity, "price_per_gb": per_gb, "specs": _specs(component, blob),
              "interest_score": score, "interest_reasons": reasons})


def collect(ctx) -> list:
    limit = datetime.now(timezone.utc) - timedelta(hours=WINDOW_H)
    items, seen_titles, failures = [], set(), 0
    for cfg in FEEDS:
        try:
            feed = fetch_feed(cfg["url"])
            if feed.bozo and not feed.entries:
                raise ValueError(f"flux illisible ({feed.bozo_exception})")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            if cfg.get("optional"):
                print(f"[INFO][{WORKER_NAME}] source facultative ignorée {cfg['name']}: {exc}", file=sys.stderr)
            else:
                ctx.warn(f"{cfg['name']}: {exc}")
            continue
        for entry in feed.entries[: cfg["max"]]:
            dt = entry_datetime(entry)
            if dt and dt < limit:
                continue
            title = entry.get("title", "")
            src = (entry.get("source") or {}).get("title") or cfg["name"]
            try:
                item = analyse_offer(title, entry_text(entry, 1200), src, entry.get("link", ""),
                                     dt.isoformat() if dt else None)
            except Exception as exc:  # noqa: BLE001
                ctx.warn(f"analyse ignorée ({cfg['name']}): {exc}")
                continue
            if not item:
                continue
            key = re.sub(r"[^a-z0-9]", "", item["title"].lower())[:70]
            if key in seen_titles:
                continue
            seen_titles.add(key)
            items.append(item)
    if failures == len(FEEDS):
        raise RuntimeError("Toutes les sources composants ont échoué")
    items.sort(key=lambda i: i["data"]["interest_score"], reverse=True)
    return items[:MAX_ITEMS]


if __name__ == "__main__":
    run_worker(WORKER_NAME, CATEGORY, collect, "Composants informatiques d'occasion / reconditionnés : offres, lots, baisses de prix")
