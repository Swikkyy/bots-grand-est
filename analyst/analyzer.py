"""NIVEAU 2 — Analyste & Rédacteur : lit data/raw/, déduplique, enrichit, écrit data/processed_brief.json."""
from __future__ import annotations

import json
import sys
import time
import traceback
from datetime import date, datetime, timedelta

from analyst import nlp, pedagogy
from analyst.scoring import score_item
from analyst.templates import build_pitch
from common.base import now_iso, write_json_atomic
from common.schema import validate_payload
from config import settings as S

MAX_PER_TOPIC = 8
TOPICS = ("cyber", "hardware", "ia")


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def load_payloads() -> list:
    payloads = []
    for f in sorted(S.RAW_DIR.glob("*.json")):
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"[analyst] {f.name} illisible: {exc}", file=sys.stderr)
            continue
        problems = validate_payload(p)
        if problems:
            print(f"[analyst] {f.name} invalide: {problems[:3]}", file=sys.stderr)
            continue
        payloads.append(p)
    return payloads


def prune_history(history: dict) -> dict:
    limit = (date.today() - timedelta(days=S.HISTORY_RETENTION_DAYS)).isoformat()
    return {k: v for k, v in history.items() if v.get("first_seen", "9999") >= limit}


def enrich_business(item: dict) -> dict:
    d = item.get("data", {})
    score, reasons = score_item(item)
    return {
        "id": item["id"], "kind": d.get("kind", "news"), "title": item["title"], "url": item["url"],
        "source": item["source"], "organisme": d.get("organisme", ""), "region": item.get("region", ""),
        "departement": d.get("departement"), "published_at": item.get("published_at"),
        "deadline": d.get("deadline"), "score": score, "score_reasons": reasons,
        "pitch": build_pitch(item),
    }


def enrich_tech(item: dict) -> dict:
    d = item.get("data", {})
    lang = item.get("lang", "fr")
    source_text = d.get("content") or item.get("summary") or ""
    summary = nlp.summarize(source_text, lang=lang, n=2)
    title_fr, summary_fr = item["title"], summary
    if lang != "fr":
        title_fr = nlp.translate_to_fr(item["title"])
        summary_fr = nlp.translate_to_fr(summary) if summary else ""
    return {
        "id": item["id"], "topic": d.get("topic", "autre"), "title_fr": title_fr,
        "title_original": item["title"], "summary_fr": summary_fr, "url": item["url"],
        "source": item["source"], "published_at": item.get("published_at"), "alert": bool(d.get("alert")),
    }


def enrich_composant(item: dict) -> dict:
    d = item.get("data", {})
    return {
        "id": item["id"], "title": item["title"], "url": item["url"], "source": item["source"],
        "published_at": item.get("published_at"), "component": d.get("component", ""),
        "condition": d.get("condition", ""), "price_eur": d.get("price_eur"),
        "old_price_eur": d.get("old_price_eur"), "discount_pct": d.get("discount_pct"),
        "quantity": d.get("quantity"), "capacity_gb": d.get("capacity_gb"),
        "price_per_gb": d.get("price_per_gb"), "specs": d.get("specs", {}),
        "fleet_models": d.get("fleet_models", []), "score": d.get("interest_score", 3),
        "score_reasons": d.get("interest_reasons", []),
    }


def enrich_other(item: dict) -> dict:
    return {"id": item["id"], "title": item["title"], "url": item["url"], "source": item["source"],
            "summary": item.get("summary", ""), "published_at": item.get("published_at"), "tags": item.get("tags", [])}


def run() -> dict:
    today = date.today()
    history = prune_history(load_json(S.HISTORY_FILE, {}))
    payloads = load_payloads()

    business, encheres, composants, other = [], [], [], {}
    tech_candidates = {t: [] for t in TOPICS}
    assets = []
    seen_ids, new_history = set(), {}
    stats = {"by_worker": {}, "duplicates_skipped": 0}

    for p in payloads:
        w, cat = p["worker"], p["category"]
        stats["by_worker"][w] = {"status": p["status"], "raw_items": len(p["items"]), "new_items": 0}
        for item in p["items"]:
            iid = item["id"]
            if item.get("dedupe", True) and (iid in history or iid in seen_ids):
                stats["duplicates_skipped"] += 1
                continue
            seen_ids.add(iid)
            stats["by_worker"][w]["new_items"] += 1
            record = {"first_seen": today.isoformat(), "title": item["title"][:100], "worker": w}
            if cat == "business_pc":
                business.append(enrich_business(item)); new_history[iid] = record
            elif cat == "encheres":
                encheres.append(enrich_business(item)); new_history[iid] = record
            elif cat == "composants_occasion":
                composants.append(enrich_composant(item)); new_history[iid] = record
            elif cat == "tech_cyber":
                topic = item.get("data", {}).get("topic", "")
                tech_candidates.setdefault(topic, []).append((item, record))
            elif cat == "bourse":
                assets.append(item["data"])
            else:
                other.setdefault(cat, []).append(enrich_other(item))
                if item.get("dedupe", True):
                    new_history[iid] = record

    tech = {}
    for topic, entries in tech_candidates.items():
        entries.sort(key=lambda e: (e[0].get("data", {}).get("alert", False), e[0].get("published_at") or ""), reverse=True)
        tech[topic] = []
        for item, record in entries[:MAX_PER_TOPIC]:
            try:
                tech[topic].append(enrich_tech(item))
                new_history[item["id"]] = record
            except Exception as exc:  # noqa: BLE001
                print(f"[analyst] tech item ignoré ({exc})", file=sys.stderr)

    for lst in (business, encheres, composants):
        lst.sort(key=lambda x: x["score"], reverse=True)

    for a in assets:
        a["explanations"] = pedagogy.explain_asset(a)["lines"]

    brief = {
        "generated_at": now_iso(),
        "date": today.isoformat(),
        "business": {"opportunities": business, "encheres": encheres},
        "composants": composants,
        "tech": tech,
        "bourse": {"weather": pedagogy.market_weather(assets), "assets": assets,
                   "lesson": pedagogy.concept_of_the_day(today)} if assets else None,
        "other": other,
        "stats": stats,
    }
    history.update(new_history)
    write_json_atomic(S.HISTORY_FILE, history)
    write_json_atomic(S.BRIEF_FILE, brief)
    return brief


def main() -> int:
    started = time.time()
    status = {"status": "ok", "started_at": now_iso(), "error": None}
    code = 0
    try:
        brief = run()
        status["new_items"] = sum(v["new_items"] for v in brief["stats"]["by_worker"].values())
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        status.update(status="error", error=f"{type(exc).__name__}: {exc}"[:500])
        code = 1
    status["duration_s"] = round(time.time() - started, 1)
    write_json_atomic(S.ANALYST_STATUS_FILE, status)
    print(f"[analyst] {status}")
    return code


if __name__ == "__main__":
    sys.exit(main())
