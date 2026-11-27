"""Ouvrier PC Grand Est : BOAMP (marchés publics) + BODACC (liquidations) + flux RSS locaux.

Écrit uniquement data/raw/worker_pc_grand_est.json — aucune communication Discord.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from common.base import http_get, make_item, run_worker
from common.feeds import entry_datetime, entry_text, fetch_feed, google_news_url
from common.geo import detect_departement, region_label
from config import settings as S

WORKER_NAME = "worker_pc_grand_est"
CATEGORY = "business_pc"
LOOKBACK_DAYS = 4  # couvre le week-end

BOAMP_API = ("https://boamp-datadila.opendatasoft.com/api/explore/v2.1/"
             "catalog/datasets/boamp/records")
BOAMP_KEYWORDS = ["parc informatique", "ordinateurs portables", "micro-ordinateurs",
                  "matériel informatique", "reconditionné", "DEEE informatique",
                  "renouvellement postes de travail"]

BODACC_API = ("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/"
              "catalog/datasets/annonces-commerciales/records")
TERTIARY_KEYWORDS = ["informatique", "conseil", "bureau", "cabinet", "agence", "assurance",
                     "logiciel", "numérique", "numerique", "communication", "comptab",
                     "immobilier", "formation", "ingénierie", "ingenierie", "télécom",
                     "telecom", "marketing", "audit", "services aux entreprises", "web",
                     "e-commerce", "édition", "edition", "intérim", "interim"]

RSS_QUERIES = [
    "reprise parc informatique Grand Est when:7d",
    "renouvellement ordinateurs mairie OR lycée OR hôpital Alsace OR Lorraine OR Champagne-Ardenne when:7d",
    "liquidation judiciaire informatique Strasbourg OR Metz OR Nancy OR Reims OR Troyes OR Mulhouse when:7d",
    "don ordinateurs reconditionnés Grand Est when:14d",
]


def _flat(value) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value if v not in (None, "")]
    return [str(value)] if value != "" else []


def _since() -> str:
    return (datetime.now(S.TZ) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")


# ----------------------------------------------------------------------------- BOAMP
def _boamp_fetch(where: str, offset: int = 0) -> list:
    params = {"where": where, "limit": 100, "offset": offset, "order_by": "dateparution desc"}
    return http_get(BOAMP_API, params=params).json().get("results", [])


def _boamp_dept(rec: dict):
    values = []
    for key in ("code_departement", "code_departement_prestation"):
        values += [v.strip().zfill(2) for v in _flat(rec.get(key))]
    if values:
        for v in values:
            if v in S.DEPARTEMENTS:
                return v
        return None
    return detect_departement(json.dumps(rec, ensure_ascii=False))


def _boamp_matches(rec: dict) -> bool:
    text = (rec.get("objet") or "").lower()
    return any(k.lower() in text for k in BOAMP_KEYWORDS)


def collect_boamp(ctx) -> list:
    since = _since()
    records = {}
    try:
        for kw in BOAMP_KEYWORDS:
            where = f'search(objet, "{kw}") and dateparution >= date\'{since}\''
            for rec in _boamp_fetch(where):
                records[rec.get("idweb") or rec.get("id") or json.dumps(rec)[:80]] = rec
    except Exception as exc:  # noqa: BLE001
        ctx.warn(f"BOAMP: recherche par mot-clé indisponible ({exc}); filtrage local activé")
        records = {}
        for page in range(10):
            batch = _boamp_fetch(f"dateparution >= date'{since}'", offset=page * 100)
            for rec in batch:
                if _boamp_matches(rec):
                    records[rec.get("idweb") or rec.get("id") or json.dumps(rec)[:80]] = rec
            if len(batch) < 100:
                break

    items = []
    for ref, rec in records.items():
        dept = _boamp_dept(rec)
        if not dept:
            continue
        objet = rec.get("objet") or rec.get("intitule") or "Avis BOAMP"
        buyer = rec.get("nomacheteur") or "Acheteur public"
        idweb = rec.get("idweb") or ref
        url = rec.get("url_avis") or f"https://www.boamp.fr/pages/avis/?q=idweb:{idweb}"
        items.append(make_item(
            title=objet, url=url, source="BOAMP", summary=f"{buyer} — {objet}",
            published_at=rec.get("dateparution"), region=region_label(dept),
            tags=["boamp", "marché public"],
            data={"kind": "boamp", "organisme": buyer, "departement": dept,
                  "deadline": rec.get("datelimitereponse"), "reference": str(idweb),
                  "type_marche": rec.get("type_marche")}))
    return items


# ----------------------------------------------------------------------------- BODACC
def collect_bodacc(ctx) -> list:
    since = _since()
    items, failures = [], 0
    for dep in S.DEPARTEMENTS:
        where = (f'numerodepartement="{dep}" and familleavis="collective" '
                 f"and dateparution >= date'{since}'")
        try:
            results = http_get(BODACC_API, params={"where": where, "limit": 100,
                                                   "order_by": "dateparution desc"}
                               ).json().get("results", [])
        except Exception as exc:  # noqa: BLE001
            failures += 1
            if failures == 1:
                ctx.warn(f"BODACC dép. {dep}: {exc}")
            continue
        for rec in results:
            blob = json.dumps(rec, ensure_ascii=False).lower()
            if "liquidation" in blob:
                procedure = "Liquidation judiciaire"
            elif "redressement" in blob:
                procedure = "Redressement judiciaire"
            else:
                continue
            matched = sorted({k for k in TERTIARY_KEYWORDS if k in blob})
            if not matched:
                continue
            name = rec.get("commercant") or "Entreprise"
            ville = rec.get("ville") or ""
            url = rec.get("url_complete") or (
                "https://www.bodacc.fr/pages/annonces-commerciales-detail/?q.id=id:" + str(rec.get("id", "")))
            items.append(make_item(
                title=f"{name} — {procedure}", url=url, source="BODACC",
                summary=f"{procedure} · {ville} ({dep}) · activité détectée: {', '.join(matched[:4])}",
                published_at=rec.get("dateparution"), region=region_label(dep),
                tags=["bodacc", procedure.lower()], uid=f"bodacc|{rec.get('id') or name + ville}",
                data={"kind": "bodacc", "organisme": name, "ville": ville, "departement": dep,
                      "procedure": procedure, "activite": matched, "tribunal": rec.get("tribunal")}))
    if failures >= len(S.DEPARTEMENTS):
        raise RuntimeError("BODACC injoignable pour tous les départements")
    if failures > 1:
        ctx.warn(f"BODACC: {failures} départements en échec")
    return items


# ----------------------------------------------------------------------------- RSS
def collect_rss(ctx) -> list:
    items, failures = [], 0
    limit = datetime.now(timezone.utc) - timedelta(days=7)
    for query in RSS_QUERIES:
        try:
            feed = fetch_feed(google_news_url(query))
        except Exception as exc:  # noqa: BLE001
            failures += 1
            ctx.warn(f"RSS « {query[:40]}… »: {exc}")
            continue
        for entry in feed.entries[:8]:
            dt = entry_datetime(entry)
            if dt and dt < limit:
                continue
            title = entry.get("title", "")
            text = entry_text(entry, 600)
            dep = detect_departement(f"{title} {text}")
            src = (entry.get("source") or {}).get("title", "Presse locale")
            items.append(make_item(
                title=title, url=entry.get("link", ""), source=f"RSS · {src}", summary=text,
                published_at=dt.isoformat() if dt else None, region=region_label(dep),
                tags=["rss", "presse"],
                data={"kind": "news", "organisme": src, "departement": dep}))
    if failures == len(RSS_QUERIES):
        raise RuntimeError("Tous les flux RSS ont échoué")
    return items


def collect(ctx) -> list:
    items = []
    for fn in (collect_boamp, collect_bodacc, collect_rss):
        try:
            items += fn(ctx)
        except Exception as exc:  # noqa: BLE001
            ctx.warn(f"{fn.__name__}: {exc}")
    return items


if __name__ == "__main__":
    run_worker(WORKER_NAME, CATEGORY, collect,
               "Opportunités de reprise/rachat de PC dans le Grand Est")
