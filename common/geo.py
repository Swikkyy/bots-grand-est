"""Détection d'un département du Grand Est dans un texte libre."""
import re

from config import settings as S

_CP = re.compile(r"\b(08|10|51|52|54|55|57|67|68|88)\d{3}\b")
_PAREN = re.compile(r"\((08|10|51|52|54|55|57|67|68|88)\)")


def detect_departement(text: str):
    """Retourne un code département Grand Est (ex: '51') ou None."""
    if not text:
        return None
    low = text.lower()
    m = _PAREN.search(low) or _CP.search(low)
    if m:
        return m.group(1)
    for code, name in S.DEPARTEMENTS.items():
        if name.lower() in low:
            return code
    for city, code in S.CITY_TO_DEP.items():
        if re.search(rf"\b{re.escape(city)}\b", low):
            return code
    if re.search(r"grand[ -]est|alsace|lorraine|champagne-ardenne", low):
        return "GE"  # région détectée mais département inconnu
    return None


def region_label(code) -> str:
    if code in S.DEPARTEMENTS:
        return f"{S.DEPARTEMENTS[code]} ({code})"
    return "Grand Est" if code == "GE" else ""
