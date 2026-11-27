"""Envoi Discord via Webhooks : découpage en messages valides + gestion du rate-limit."""
from __future__ import annotations

import time

import requests

MAX_EMBEDS = 10
MAX_CHARS = 5500  # limite Discord : 6000 caractères cumulés par message


def embed_size(e: dict) -> int:
    n = len(e.get("title", "")) + len(e.get("description", "")) + len(e.get("footer", {}).get("text", ""))
    for f in e.get("fields", []):
        n += len(f["name"]) + len(f["value"])
    return n


def chunk_embeds(embeds: list) -> list:
    batches, cur, size = [], [], 0
    for e in embeds:
        s = embed_size(e)
        if cur and (len(cur) >= MAX_EMBEDS or size + s > MAX_CHARS):
            batches.append(cur)
            cur, size = [], 0
        cur.append(e)
        size += s
    if cur:
        batches.append(cur)
    return batches


def post_embeds(webhook: str, embeds: list, content: str | None = None,
                username: str = "Équipe de bots") -> int:
    sent = 0
    for i, batch in enumerate(chunk_embeds(embeds)):
        payload = {"username": username, "embeds": batch}
        if content and i == 0:
            payload["content"] = content[:1900]
        for attempt in range(4):
            resp = requests.post(webhook, json=payload, timeout=20)
            if resp.status_code == 429:
                time.sleep(float(resp.json().get("retry_after", 2)) + 0.5)
                continue
            resp.raise_for_status()
            break
        else:
            raise RuntimeError("Discord: trop de tentatives (rate limit)")
        sent += 1
        time.sleep(0.6)
    return sent
