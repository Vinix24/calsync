"""Centrale configuratie voor calsync.

Persoonlijke waarden (client-id, tenant-id) en geheimen (tokens, credentials) staan
NIET in deze broncode, maar in een lokale .env, in data/ en in credentials.json. Die
worden niet meegeleverd (zie .gitignore). Kopieer .env.example naar .env en vul je
eigen waarden in.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def _load_dotenv(path: Path) -> None:
    """Minimale .env-lader: KEY=value per regel. Echte env-vars hebben voorrang."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")

# --- opslag ---
STATE_DB = DATA_DIR / "calsync.db"
GRAPH_TOKEN_CACHE = DATA_DIR / "graph_token_cache.json"
GOOGLE_CREDENTIALS = BASE_DIR / "credentials.json"   # download uit Google Cloud Console
GOOGLE_TOKEN = DATA_DIR / "google_token.json"

# --- Microsoft Graph (uit je eigen Entra app-registratie, via .env) ---
GRAPH_CLIENT_ID = os.environ.get("CALSYNC_GRAPH_CLIENT_ID", "")
GRAPH_TENANT = os.environ.get("CALSYNC_GRAPH_TENANT", "")
GRAPH_SCOPES = ["Calendars.ReadWrite"]

# --- Google ---
GOOGLE_CALENDAR_ID = os.environ.get("CALSYNC_GOOGLE_CALENDAR_ID", "primary")

# --- sync-venster ---
# Spiegel events vanaf WINDOW_DAYS_PAST dagen geleden tot WINDOW_DAYS_AHEAD dagen vooruit.
WINDOW_DAYS_PAST = int(os.environ.get("CALSYNC_WINDOW_PAST", "1"))
WINDOW_DAYS_AHEAD = int(os.environ.get("CALSYNC_WINDOW_AHEAD", "90"))

# --- markers ---
# Stabiele GUID voor de Graph extended property die clones markeert. Niet wijzigen.
GRAPH_EXT_GUID = "c7e9a1d2-3b4c-4d5e-8f60-718293a4b5c6"
ORIGIN_KEY = "calsync_origin"

# Titel van geblokkeerde tijd die vanuit Google naar Outlook gaat.
BUSY_TITLE = os.environ.get("CALSYNC_BUSY_TITLE", "Bezet")
