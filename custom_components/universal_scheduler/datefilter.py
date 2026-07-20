"""Feiertags- und Urlaubslogik sowie Tagesfilter je Zeiteintrag.

Reines Modul ohne Home-Assistant-Abhängigkeiten. ``python-holidays`` wird für
die Feiertagsberechnung genutzt (Land + optionales Bundesland). Der Urlaub
wird vom Nutzer als Liste von Zeiträumen gepflegt (siehe VacationPeriod).
"""

from __future__ import annotations

from datetime import date, datetime
import logging

try:  # holidays ist eine echte Laufzeitabhängigkeit (siehe manifest.json)
    import holidays as _holidays
except ImportError:  # pragma: no cover - nur wenn Requirement fehlt
    _holidays = None

from .models import (
    DAY_FILTER_NEVER,
    DAY_FILTER_ONLY,
    DAY_KEYS,
    VacationPeriod,
)

_LOGGER = logging.getLogger(__name__)

SUNDAY_KEY = "sun"


class HolidayProvider:
    """Beantwortet 'ist X ein Feiertag?' für ein Land/Bundesland."""

    def __init__(self, country: str | None = None, subdivision: str | None = None) -> None:
        self.country = (country or "").strip().upper() or None
        self.subdivision = (subdivision or "").strip().upper() or None
        self._calendar = self._build()

    def _build(self):
        if not self.country or _holidays is None:
            return None
        try:
            return _holidays.country_holidays(self.country, subdiv=self.subdivision)
        except (NotImplementedError, KeyError, TypeError) as err:
            _LOGGER.warning(
                "Feiertagskalender %s/%s konnte nicht geladen werden: %s",
                self.country, self.subdivision, err,
            )
            return None

    def is_holiday(self, day: date) -> bool:
        # python-holidays erweitert das Jahr bei Bedarf automatisch.
        return self._calendar is not None and day in self._calendar

    def name(self, day: date) -> str | None:
        if self._calendar is None:
            return None
        return self._calendar.get(day)


class VacationProvider:
    """Beantwortet 'ist X ein Urlaubstag?' anhand nutzerdefinierter Zeiträume."""

    def __init__(self, periods: list[VacationPeriod] | None = None) -> None:
        self.periods = list(periods or [])

    def is_vacation(self, day: date) -> bool:
        """Grober Tagesfilter (tagesgenau) – für Vorschau/Statusanzeige."""
        return any(period.contains(day) for period in self.periods)

    def is_vacation_at(self, moment: datetime) -> bool:
        """Zeitgenauer Filter – der Urlaub beginnt/endet zur hinterlegten Uhrzeit."""
        return any(period.contains_at(moment) for period in self.periods)

    def active_period(self, day: date) -> VacationPeriod | None:
        for period in self.periods:
            if period.contains(day):
                return period
        return None


def _passes_day_filter(mode: str, present: bool) -> bool:
    """Prüft einen einzelnen NUR/NIE/EGAL-Filter gegen 'Tag trifft zu?'."""
    if mode == DAY_FILTER_ONLY:
        return present
    if mode == DAY_FILTER_NEVER:
        return not present
    return True  # EGAL (ignore)


def entry_runs_on_day(
    *,
    weekdays: list[str],
    holidays_as_sunday: bool,
    holiday_mode: str,
    vacation_mode: str,
    enabled: bool,
    day: date,
    is_holiday: bool,
    is_vacation: bool,
) -> bool:
    """Läuft dieser Zeiteintrag am ``day`` überhaupt?

    Berücksichtigt Wochentage (optional Feiertag = Sonntag) sowie die
    NUR/NIE/EGAL-Filter für Feiertage und Urlaub. Uhrzeit/Bedingungen werden
    hier NICHT geprüft.
    """
    if not enabled:
        return False

    # 1) Wochentagsprüfung – Feiertag darf optional als Sonntag zählen.
    weekday_key = SUNDAY_KEY if (holidays_as_sunday and is_holiday) else DAY_KEYS[day.weekday()]
    if weekday_key not in weekdays:
        return False

    # 2) Feiertags- und Urlaubsfilter (EGAL/NUR/NIE).
    if not _passes_day_filter(holiday_mode, is_holiday):
        return False
    if not _passes_day_filter(vacation_mode, is_vacation):
        return False

    return True
