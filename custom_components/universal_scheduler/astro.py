"""Sonnenzeiten (Astro) für einen konkreten Tag.

Reines Modul ohne Home-Assistant-Abhängigkeiten, damit die Berechnung
eigenständig testbar bleibt. Benötigt nur ``astral`` (bei HA im Kern enthalten).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, tzinfo

from astral import Observer
from astral.sun import dawn, dusk, elevation as _elevation, noon, sunrise, sunset

# Zeitbasis-Schlüssel -> astral-Funktion.
_SOLAR_FUNCS = {
    "sunrise": sunrise,
    "sunset": sunset,
    "dawn": dawn,
    "dusk": dusk,
    "noon": noon,
}

SUPPORTED_EVENTS = frozenset(_SOLAR_FUNCS)


def solar_event(
    event: str,
    day: date,
    latitude: float,
    longitude: float,
    tz: tzinfo,
    elevation: float = 0.0,
) -> datetime | None:
    """Zeitpunkt eines Sonnenereignisses am ``day`` in der Zeitzone ``tz``.

    Gibt ``None`` zurück, wenn das Ereignis an diesem Tag/Ort nicht existiert
    (z. B. Polartag/Polarnacht) oder das Ereignis unbekannt ist.
    """
    func = _SOLAR_FUNCS.get(event)
    if func is None:
        return None
    observer = Observer(latitude=latitude, longitude=longitude, elevation=elevation)
    try:
        return func(observer, date=day, tzinfo=tz)
    except ValueError:
        # astral wirft ValueError, wenn die Sonne an diesem Tag nicht auf-/untergeht.
        return None


def sun_curve(
    day: date,
    latitude: float,
    longitude: float,
    tz: tzinfo,
    step_minutes: int = 15,
) -> dict:
    """Tagesverlauf der Sonnenhöhe (Elevation) + Sonnenzeiten für die Karte.

    Rückgabe:
        {
          "step": 15,
          "samples": [{"m": Minuten-ab-Mitternacht, "elev": Grad|None}, ...],
          "events": {"dawn": "HH:MM"|None, "sunrise": ..., "noon": ..., "sunset": ..., "dusk": ...},
        }
    """
    observer = Observer(latitude=latitude, longitude=longitude)
    base = datetime.combine(day, time(0, 0), tz)
    samples = []
    for minute in range(0, 24 * 60 + 1, step_minutes):
        moment = base + timedelta(minutes=minute)
        try:
            elev = round(_elevation(observer, moment), 2)
        except (ValueError, TypeError):
            elev = None
        samples.append({"m": minute, "elev": elev})

    events = {}
    for name in ("dawn", "sunrise", "noon", "sunset", "dusk"):
        moment = solar_event(name, day, latitude, longitude, tz)
        events[name] = moment.strftime("%H:%M") if moment else None

    return {"step": step_minutes, "samples": samples, "events": events}
