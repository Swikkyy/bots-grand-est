"""Score de priorité (1-10) des opportunités PC & enchères, avec raisons lisibles."""
from __future__ import annotations

from datetime import date, datetime

from config import settings as S

REUSE_WORDS = ["reprise", "renouvellement", "déclassement", "declassement", "réforme", "reforme",
               "cession", "fin de vie", "fin de support", "remplacement", "obsolète", "obsolete"]
IT_WORDS = ["parc informatique", "micro-ordinateur", "ordinateur portable", "ordinateurs portables",
            "postes de travail", "pc portable", "matériel informatique", "materiel informatique"]
REFURB_WORDS = ["reconditionn", "occasion", "seconde vie", "réemploi", "reemploi", "deee"]


def _text(item: dict) -> str:
    d = item.get("data", {})
    return " ".join([item.get("title", ""), item.get("summary", ""), str(d.get("activite", ""))]).lower()


def _days_left(deadline):
    if not deadline:
        return None
    try:
        return (datetime.fromisoformat(str(deadline)[:10]).date() - date.today()).days
    except ValueError:
        return None


def score_item(item: dict) -> tuple[int, list]:
    kind = item.get("data", {}).get("kind", "news")
    text = _text(item)
    reasons, score = [], {"boamp": 4, "bodacc": 4, "enchere": 4}.get(kind, 3)

    def bump(points, reason):
        nonlocal score
        score += points
        reasons.append(f"{points:+d} {reason}")

    if any(w in text for w in REUSE_WORDS):
        bump(2, "mot-clé de renouvellement/reprise")
    if any(w in text for w in REFURB_WORDS):
        bump(2, "reconditionnement/réemploi explicitement visé")
    if any(w in text for w in IT_WORDS):
        bump(1, "parc informatique précisément ciblé")

    dep = item.get("data", {}).get("departement")
    if dep in S.DEPARTEMENTS:
        bump(1, f"zone cible confirmée ({S.DEPARTEMENTS[dep]})")

    if kind == "boamp":
        left = _days_left(item["data"].get("deadline"))
        if left is not None:
            if left < 0:
                bump(-4, "date limite dépassée (approche via le titulaire)")
            elif left >= 5:
                bump(1, f"{left} jours pour répondre")
            else:
                reasons.append("0 délai court")
    elif kind == "bodacc":
        if "liquidation" in text:
            bump(2, "liquidation judiciaire (actifs à vendre)")
        elif "redressement" in text:
            bump(1, "redressement judiciaire")
        if len(item["data"].get("activite", [])) >= 2:
            bump(1, "activité tertiaire probable (parc PC)")
    elif kind == "enchere":
        if any(w in text for w in ("lot", "lots")):
            bump(1, "vente en lot")
        if not item["data"].get("region_confirmee", True):
            bump(-2, "localisation non confirmée")
    return max(1, min(10, score)), reasons
