"""Scheduling engine (entitäts-zentriert, ab 0.4.0)."""

from __future__ import annotations

import hashlib
from datetime import date, datetime, time, timedelta
import logging
import random
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.util import dt as dt_util

from .astro import solar_event
from .conditions import condition_set_allows
from .const import (
    CONF_COUNTRY,
    CONF_POSTAL_CODE,
    CONF_SUBDIVISION,
    CONF_VACATIONS,
    EVENT_EXECUTED,
    EVENT_SKIPPED,
    SIGNAL_SCHEDULE_ADDED,
    SIGNAL_SCHEDULE_REMOVED,
)
from .datefilter import HolidayProvider, VacationProvider, entry_runs_on_day
from .models import (
    CLOCK_MODE,
    TRIGGER_WINDOW,
    EntitySchedule,
    ScheduleEntry,
    VacationPeriod,
    conditional_should_fire,
)
from .plz import resolve_subdivision, subdivision_from_coords
from .storage import SchedulerStore

_LOGGER = logging.getLogger(__name__)
LOOKAHEAD_DAYS = 8


class SchedulerManager:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store = SchedulerStore(hass)
        self.schedules: dict[str, EntitySchedule] = {}
        self.holidays = HolidayProvider()
        self.vacations = VacationProvider()
        self.country: str | None = None
        self.subdivision: str | None = None
        self._executed: set[str] = set()
        self._cond_state: dict[str, bool | None] = {}  # Kantenerkennung je bedingter Zeile
        self._remove_listener = None
        self._remove_state_listener = None
        self.listeners: list[callback] = []

    async def async_start(self) -> None:
        self.schedules = {item.schedule_id: item for item in await self.store.load()}
        self.reload_calendar_config()
        self._remove_listener = async_track_time_change(self.hass, self._tick, second=0)
        self._setup_condition_listeners()

    async def async_stop(self) -> None:
        if self._remove_listener:
            self._remove_listener()
        if self._remove_state_listener:
            self._remove_state_listener()
        await self.store.save(list(self.schedules.values()))

    # --- Kalender-Konfiguration ------------------------------------------

    def reload_calendar_config(self) -> None:
        options = self.entry.options
        # Land: manuelle Angabe > in HA hinterlegtes Land.
        self.country = (
            (options.get(CONF_COUNTRY) or self.hass.config.country or "").strip().upper()
            or None
        )
        # Bundesland: manueller Override > PLZ (Altbestand) > Standort in HA.
        override = (options.get(CONF_SUBDIVISION) or "").strip().upper() or None
        self.subdivision = (
            override
            or resolve_subdivision(options.get(CONF_POSTAL_CODE))
            or subdivision_from_coords(self.hass.config.latitude, self.hass.config.longitude)
            or None
        )
        self.holidays = HolidayProvider(self.country, self.subdivision)
        periods: list[VacationPeriod] = []
        for raw in options.get(CONF_VACATIONS, []):
            try:
                periods.append(VacationPeriod.from_dict(raw))
            except (ValueError, KeyError) as err:
                _LOGGER.warning("Urlaubszeitraum %s ist ungültig: %s", raw, err)
        self.vacations = VacationProvider(periods)

    def is_holiday(self, day: date | None = None) -> bool:
        return self.holidays.is_holiday(day or dt_util.now().date())

    def holiday_name(self, day: date | None = None) -> str | None:
        return self.holidays.name(day or dt_util.now().date())

    def is_vacation(self, moment: date | datetime | None = None) -> bool:
        """Urlaub? Ohne Argument zeitgenau für jetzt; mit ``date`` tagesgenau."""
        if moment is None:
            return self.vacations.is_vacation_at(dt_util.now())
        if isinstance(moment, datetime):
            return self.vacations.is_vacation_at(moment)
        return self.vacations.is_vacation(moment)

    # --- Urlaub lesen/schreiben (WebSocket-Karte) ------------------------

    def vacations_as_list(self) -> list[dict[str, str]]:
        return [{"start": p.start, "end": p.end} for p in self.vacations.periods]

    async def set_vacations(self, raw_list: list[dict[str, Any]]) -> list[dict[str, str]]:
        """Urlaubszeiträume in den Options speichern (validiert Datum/Uhrzeit)."""
        periods: list[dict[str, str]] = []
        for raw in raw_list or []:
            vp = VacationPeriod.from_dict(raw)  # validiert Format + Reihenfolge
            periods.append({"start": vp.start, "end": vp.end})
        new_options = {**self.entry.options, CONF_VACATIONS: periods}
        self.hass.config_entries.async_update_entry(self.entry, options=new_options)
        # Sofort übernehmen (der Update-Listener lädt zusätzlich neu – idempotent).
        self.reload_calendar_config()
        self.notify()
        return self.vacations_as_list()

    # --- Listener/Persistenz ---------------------------------------------

    def add_listener(self, listener: callback) -> callback:
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)

    @callback
    def notify(self) -> None:
        for listener in list(self.listeners):
            listener()

    async def save(self) -> None:
        await self.store.save(list(self.schedules.values()))
        self._setup_condition_listeners()
        self.notify()

    # --- Zustands-Listener für Fenster/Nachführung -----------------------

    def _setup_condition_listeners(self) -> None:
        """Auf Zustandsänderungen aller Bedingungs-Entitäten (Fenster/Nachführung) hören."""
        if self._remove_state_listener:
            self._remove_state_listener()
            self._remove_state_listener = None
        entities: set[str] = set()
        for schedule in self.schedules.values():
            for entry in schedule.entries:
                if entry.is_conditional:
                    entities.update(entry.condition_entities())
        if entities:
            self._remove_state_listener = async_track_state_change_event(
                self.hass, sorted(entities), self._on_condition_change
            )

    @callback
    def _on_condition_change(self, event) -> None:
        self.hass.async_create_task(self._evaluate_conditional(dt_util.now()))

    # --- CRUD (vom WebSocket-API / Services genutzt) ---------------------

    async def upsert_schedule(self, data: dict[str, Any]) -> EntitySchedule:
        item = EntitySchedule.from_dict(data)
        is_new = item.schedule_id not in self.schedules
        self.schedules[item.schedule_id] = item
        await self.save()
        if is_new:
            async_dispatcher_send(self.hass, SIGNAL_SCHEDULE_ADDED, item)
        return item

    async def delete_schedule(self, schedule_id: str) -> None:
        if self.schedules.pop(schedule_id, None) is not None:
            await self.save()
            async_dispatcher_send(self.hass, SIGNAL_SCHEDULE_REMOVED, schedule_id)

    async def set_enabled(self, schedule_id: str, enabled: bool) -> None:
        if schedule_id in self.schedules:
            self.schedules[schedule_id].enabled = enabled
            await self.save()

    def schedules_as_list(self) -> list[dict[str, Any]]:
        return [item.to_dict() for item in self.schedules.values()]

    # --- Zeitberechnung ---------------------------------------------------

    def scheduled_datetime(self, entry: ScheduleEntry, day: date) -> datetime | None:
        spec = entry.schedule
        tz = dt_util.get_default_time_zone()
        if spec.time_mode == CLOCK_MODE:
            base = datetime.combine(day, time.fromisoformat(spec.time), tz)
        else:
            event = solar_event(
                spec.time_mode, day,
                self.hass.config.latitude, self.hass.config.longitude,
                tz, self.hass.config.elevation or 0.0,
            )
            if event is None:
                return None
            base = event + timedelta(minutes=spec.solar_offset_minutes)

        spread = spec.random_offset_minutes
        if spread:
            seed = hashlib.sha256(f"{entry.entry_id}:{day.isoformat()}".encode()).digest()
            base += timedelta(minutes=random.Random(seed).randint(-spread, spread))
        return base

    def _runs_on_day(self, entry: ScheduleEntry, day: date, is_holiday: bool, is_vacation: bool) -> bool:
        return entry_runs_on_day(
            weekdays=entry.schedule.weekdays,
            holidays_as_sunday=entry.holidays_as_sunday,
            holiday_mode=entry.holiday_mode,
            vacation_mode=entry.vacation_mode,
            enabled=entry.enabled,
            day=day, is_holiday=is_holiday, is_vacation=is_vacation,
        )

    def next_execution(self, schedule: EntitySchedule) -> datetime | None:
        if not schedule.enabled:
            return None
        now = dt_util.now()
        candidates: list[datetime] = []
        for offset in range(LOOKAHEAD_DAYS):
            day = now.date() + timedelta(days=offset)
            is_h = self.holidays.is_holiday(day)
            for entry in schedule.entries:
                when = self.scheduled_datetime(entry, day)
                if when is None:
                    continue
                is_v = self.vacations.is_vacation_at(when)  # zeitgenau
                if not self._runs_on_day(entry, day, is_h, is_v):
                    continue
                if when > now:
                    candidates.append(when)
        return min(candidates, default=None)

    # --- Ausführung -------------------------------------------------------

    async def _tick(self, now: datetime) -> None:
        today = now.date()
        prefix = today.isoformat()
        self._executed = {key for key in self._executed if key.startswith(prefix)}
        is_h = self.holidays.is_holiday(today)
        for schedule in self.schedules.values():
            if not schedule.enabled:
                continue
            for entry in schedule.entries:
                if entry.is_conditional:
                    continue  # Fenster/Nachführung laufen über Zustandsänderungen, nicht über die Uhr
                key = f"{prefix}:{entry.entry_id}"
                if key in self._executed:
                    continue
                when = self.scheduled_datetime(entry, today)
                if when is None:
                    continue
                is_v = self.vacations.is_vacation_at(when)  # zeitgenau
                if not self._runs_on_day(entry, today, is_h, is_v):
                    continue
                if 0 <= (now - when).total_seconds() < 60:
                    self._executed.add(key)
                    await self._execute(schedule, entry, now)
        # Fenster/Nachführung ebenfalls beim Takt prüfen (Fensterbeginn erkennen).
        await self._evaluate_conditional(now)

    async def _evaluate_conditional(self, now: datetime) -> None:
        """Bedingte Zeilen (Fenster/Nachführung) über Kantenerkennung auslösen."""
        today = now.date()
        prefix = today.isoformat()
        is_h = self.holidays.is_holiday(today)
        for schedule in self.schedules.values():
            if not schedule.enabled:
                continue
            for entry in schedule.entries:
                if not entry.is_conditional:
                    continue
                key = f"{schedule.schedule_id}:{entry.entry_id}"
                # Läuft die Zeile heute, und ist das Fenster (ab Startzeit) offen?
                start = self.scheduled_datetime(entry, today)
                is_v = self.vacations.is_vacation_at(start) if start else False  # zeitgenau
                in_window = (
                    start is not None
                    and self._runs_on_day(entry, today, is_h, is_v)
                    and now >= start
                )
                if not in_window:
                    self._cond_state[key] = None  # vor dem Fenster zurücksetzen
                    continue
                cond_true = condition_set_allows(self.hass, entry.conditions)[0]
                prev = self._cond_state.get(key)
                self._cond_state[key] = cond_true
                day_key = f"{prefix}:{entry.entry_id}"
                if not conditional_should_fire(
                    prev, cond_true, entry.condition_trigger, day_key in self._executed
                ):
                    continue
                if entry.condition_trigger == TRIGGER_WINDOW:
                    self._executed.add(day_key)  # Fenster: nur einmal pro Tag
                await self._execute(schedule, entry, now)

    async def _execute(self, schedule: EntitySchedule, entry: ScheduleEntry, now: datetime) -> None:
        allowed, reason = condition_set_allows(self.hass, entry.conditions)
        if not allowed:
            schedule.last_execution = now.isoformat()
            schedule.last_result = f"übersprungen: {reason}"
            await self.save()
            self.hass.bus.async_fire(
                EVENT_SKIPPED,
                {"schedule_id": schedule.schedule_id, "entity_id": schedule.entity_id,
                 "entry_id": entry.entry_id, "reason": reason},
            )
            return

        domain, service = entry.action.service.split(".", 1)
        target = {"entity_id": schedule.entity_id, **entry.action.extra_target}
        await self.hass.services.async_call(domain, service, entry.action.data, target=target, blocking=True)
        schedule.last_execution = now.isoformat()
        schedule.last_result = f"ausgeführt: {entry.action.service} → {schedule.entity_id}"
        await self.save()
        self.hass.bus.async_fire(
            EVENT_EXECUTED,
            {"schedule_id": schedule.schedule_id, "entity_id": schedule.entity_id,
             "entry_id": entry.entry_id, "result": schedule.last_result},
        )

    async def run_entry_now(self, schedule_id: str, entry_id: str | None = None) -> None:
        """Einen Zeitplan/Eintrag sofort ausführen (Service run_now)."""
        schedule = self.schedules.get(schedule_id)
        if schedule is None:
            return
        now = dt_util.now()
        for entry in schedule.entries:
            if entry_id in (None, entry.entry_id):
                await self._execute(schedule, entry, now)
