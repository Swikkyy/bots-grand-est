"""Contrat JSON partagé entre Ouvriers, Analyste et Manager."""
SCHEMA_VERSION = "1.0"
VALID_STATUS = ("ok", "partial", "error")
REQUIRED_TOP = ("schema_version", "worker", "category", "generated_at", "status", "items")
REQUIRED_ITEM = ("id", "title")


def validate_payload(payload) -> list:
    """Retourne la liste des problèmes (vide = fichier valide)."""
    problems = []
    if not isinstance(payload, dict):
        return ["la racine n'est pas un objet JSON"]
    for key in REQUIRED_TOP:
        if key not in payload:
            problems.append(f"clé manquante: {key}")
    if payload.get("status") not in VALID_STATUS:
        problems.append(f"status invalide: {payload.get('status')}")
    items = payload.get("items")
    if not isinstance(items, list):
        problems.append("items n'est pas une liste")
        return problems
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            problems.append(f"items[{i}] n'est pas un objet")
            continue
        for key in REQUIRED_ITEM:
            if not it.get(key):
                problems.append(f"items[{i}]: clé manquante {key}")
    return problems
