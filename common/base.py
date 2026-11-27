"""Briques communes : HTTP robuste, items standardisés, exécution sécurisée d'un ouvrier."""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from common.schema import SCHEMA_VERSION
from config import settings as S

_SESSION = None


def get_session() -> requests.Session:
    global _SESSION
    if _SESSION is None:
        s = requests.Session()
        retry = Retry(total=3, backoff_factor=1.5,
                      status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET", "POST"))
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.mount("http://", HTTPAdapter(max_retries=retry))
        s.headers.update({"User-Agent": S.USER_AGENT,
                          "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5"})
        _SESSION = s
    return _SESSION


def http_get(url: str, **kwargs) -> requests.Response:
    kwargs.setdefault("timeout", 25)
    resp = get_session().get(url, **kwargs)
    resp.raise_for_status()
    return resp


def strip_html(text: str) -> str:
    text = re.sub(r"<(script|style).*?</\1>", " ", text or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def now_iso() -> str:
    return datetime.now(S.TZ).isoformat(timespec="seconds")


def make_item(*, title: str, url: str = "", source: str = "", summary: str = "",
              published_at: str | None = None, region: str = "", tags: list | None = None,
              lang: str = "fr", data: dict | None = None, uid: str | None = None,
              dedupe: bool = True) -> dict:
    """Crée un item conforme au schéma standard."""
    title = re.sub(r"\s+", " ", title or "").strip()
    raw_id = uid or f"{source}|{url or title}"
    return {
        "id": hashlib.sha1(raw_id.encode("utf-8")).hexdigest()[:16],
        "title": title[:300],
        "url": url or "",
        "source": source,
        "summary": (summary or "")[:1200],
        "published_at": published_at,
        "region": region,
        "tags": tags or [],
        "lang": lang,
        "dedupe": dedupe,
        "data": data or {},
    }


def write_json_atomic(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


class Context:
    """Permet à un ouvrier de signaler des erreurs partielles sans tout interrompre."""

    def __init__(self, worker: str):
        self.worker = worker
        self.errors: list[str] = []

    def warn(self, message) -> None:
        print(f"[WARN][{self.worker}] {message}", file=sys.stderr)
        self.errors.append(str(message)[:300])


def run_worker(name: str, category: str, collect, description: str = "") -> None:
    """Exécute collect(ctx) -> list[item] et écrit data/raw/<name>.json (jamais de Discord ici)."""
    ctx = Context(name)
    started = time.time()
    items, status, code = [], "ok", 0
    try:
        items = collect(ctx) or []
        if ctx.errors:
            status = "partial"
        if not items and ctx.errors:
            status, code = "error", 1
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        ctx.errors.append(f"{type(exc).__name__}: {exc}"[:300])
        items, status, code = [], "error", 1
    payload = {
        "schema_version": SCHEMA_VERSION,
        "worker": name,
        "category": category,
        "description": description,
        "generated_at": now_iso(),
        "duration_s": round(time.time() - started, 1),
        "status": status,
        "errors": ctx.errors,
        "items": items,
    }
    write_json_atomic(S.RAW_DIR / f"{name}.json", payload)
    print(f"[{name}] status={status} items={len(items)} erreurs={len(ctx.errors)}")
    sys.exit(code)
