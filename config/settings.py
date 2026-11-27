"""Configuration centrale : chemins, départements, identité commerciale."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
STATUS_DIR = DATA_DIR / "status"
HISTORY_FILE = DATA_DIR / "history.json"
BRIEF_FILE = DATA_DIR / "processed_brief.json"
RUN_REPORT_FILE = STATUS_DIR / "run_report.json"
ANALYST_STATUS_FILE = STATUS_DIR / "analyst.json"

TZ = ZoneInfo("Europe/Paris")
USER_AGENT = "Mozilla/5.0 (compatible; GrandEstBots/1.0)"
WORKER_TIMEOUT_S = 420
HISTORY_RETENTION_DAYS = 120

DEPARTEMENTS = {
    "08": "Ardennes", "10": "Aube", "51": "Marne", "52": "Haute-Marne",
    "54": "Meurthe-et-Moselle", "55": "Meuse", "57": "Moselle",
    "67": "Bas-Rhin", "68": "Haut-Rhin", "88": "Vosges",
}

# Ville -> département (détection de la zone géographique dans un texte libre)
CITY_TO_DEP = {
    "charleville-mézières": "08", "charleville-mezieres": "08", "sedan": "08", "rethel": "08", "revin": "08",
    "troyes": "10", "romilly-sur-seine": "10", "bar-sur-aube": "10", "la chapelle-saint-luc": "10",
    "reims": "51", "épernay": "51", "epernay": "51", "châlons-en-champagne": "51", "chalons-en-champagne": "51",
    "vitry-le-françois": "51", "tinqueux": "51",
    "chaumont": "52", "langres": "52", "saint-dizier": "52",
    "nancy": "54", "lunéville": "54", "luneville": "54", "toul": "54", "pont-à-mousson": "54",
    "longwy": "54", "vandœuvre": "54", "vandoeuvre": "54", "laxou": "54",
    "verdun": "55", "bar-le-duc": "55", "commercy": "55",
    "metz": "57", "thionville": "57", "forbach": "57", "sarreguemines": "57", "saint-avold": "57",
    "woippy": "57", "hayange": "57",
    "strasbourg": "67", "haguenau": "67", "schiltigheim": "67", "illkirch": "67", "saverne": "67",
    "sélestat": "67", "selestat": "67", "obernai": "67", "molsheim": "67",
    "mulhouse": "68", "colmar": "68", "saint-louis": "68", "guebwiller": "68", "thann": "68",
    "épinal": "88", "epinal": "88", "saint-dié": "88", "saint-die": "88", "remiremont": "88",
}

# Identité utilisée dans les brouillons d'emails (définissez-les en variables GitHub Actions)
def _env(name: str, default: str) -> str:
    return os.getenv(name) or default

BUSINESS_NAME = _env("BUSINESS_NAME", "[Nom de votre entreprise]")
SENDER_NAME = _env("SENDER_NAME", "[Votre nom]")
SENDER_EMAIL = _env("SENDER_EMAIL", "[votre@email.fr]")
SENDER_PHONE = _env("SENDER_PHONE", "[votre téléphone]")
