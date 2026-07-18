"""Postleitzahl → Bundesland (für die Feiertagsberechnung).

Reines Modul ohne Home-Assistant-Abhängigkeiten. Die Zuordnung liegt als
kompakte Tabelle `data/plz_bundesland.json` (PLZ → ISO-Kürzel wie "NW") bei;
Quelle: GeoNames-PLZ-Daten für Deutschland (offline erzeugt).
"""

from __future__ import annotations

import json
import os
from functools import lru_cache

_DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "plz_bundesland.json")

# ISO-3166-2:DE-Kürzel -> Klartext (für Anzeige/Logging).
BUNDESLAND_NAMES = {
    "BW": "Baden-Württemberg",
    "BY": "Bayern",
    "BE": "Berlin",
    "BB": "Brandenburg",
    "HB": "Bremen",
    "HH": "Hamburg",
    "HE": "Hessen",
    "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen",
    "NW": "Nordrhein-Westfalen",
    "RP": "Rheinland-Pfalz",
    "SL": "Saarland",
    "SN": "Sachsen",
    "ST": "Sachsen-Anhalt",
    "SH": "Schleswig-Holstein",
    "TH": "Thüringen",
}


@lru_cache(maxsize=1)
def _table() -> dict[str, str]:
    try:
        with open(_DATA_FILE, encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return {}


def normalize_plz(postal_code: str | None) -> str | None:
    """Auf 5-stellige deutsche PLZ normalisieren (führende Null wird ergänzt)."""
    if not postal_code:
        return None
    digits = "".join(ch for ch in str(postal_code) if ch.isdigit())
    if len(digits) in (4, 5):
        return digits.zfill(5)
    return None


def resolve_subdivision(postal_code: str | None) -> str | None:
    """PLZ -> Bundesland-Kürzel (z. B. '50667' -> 'NW') oder None."""
    plz = normalize_plz(postal_code)
    if plz is None:
        return None
    return _table().get(plz)


def bundesland_name(code: str | None) -> str | None:
    if not code:
        return None
    return BUNDESLAND_NAMES.get(code.upper())
