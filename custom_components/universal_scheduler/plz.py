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
_POINTS_FILE = os.path.join(os.path.dirname(__file__), "data", "plz_points.json")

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


# --- Reverse-Geocoding: Koordinaten -> Bundesland ---------------------------
# Tabelle `data/plz_points.json`: Liste von [lat, lon, ISO-Kürzel] (PLZ-Zentroide,
# offline aus GeoNames erzeugt). Ermöglicht die automatische Bestimmung des
# Bundeslands aus dem in Home Assistant hinterlegten Standort.


@lru_cache(maxsize=1)
def _points() -> list[tuple[float, float, str]]:
    try:
        with open(_POINTS_FILE, encoding="utf-8") as file:
            return [(float(a), float(b), c) for a, b, c in json.load(file)]
    except (OSError, ValueError):
        return []


def subdivision_from_coords(latitude: float | None, longitude: float | None) -> str | None:
    """Nächstgelegener PLZ-Zentroid -> Bundesland-Kürzel (z. B. 50.94/6.96 -> 'NW').

    Liefert None, wenn keine Koordinaten vorliegen, die Tabelle fehlt oder der
    Punkt weit außerhalb Deutschlands liegt (> ~2° vom nächsten Zentroid).
    """
    if latitude is None or longitude is None:
        return None
    points = _points()
    if not points:
        return None
    best_code: str | None = None
    best_dist = float("inf")
    # Längengrad-Verzerrung grob berücksichtigen (Deutschland ~ cos(51°) ≈ 0.63).
    import math

    lon_scale = math.cos(math.radians(latitude)) ** 2
    for plat, plon, code in points:
        d = (plat - latitude) ** 2 + ((plon - longitude) ** 2) * lon_scale
        if d < best_dist:
            best_dist = d
            best_code = code
    # Plausibilitätsgrenze: mehr als ~2 Grad entfernt -> außerhalb DE, kein Ergebnis.
    if best_dist > 4.0:
        return None
    return best_code
