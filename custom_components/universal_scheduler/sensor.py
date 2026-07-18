"""Status sensors: Kalenderstatus (global) + nächste/letzte Ausführung je Zeitplan."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_SCHEDULE_ADDED
from .entity import SchedulerEntity
from .models import EntitySchedule
from .plz import bundesland_name


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    manager = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CalendarStatusSensor(manager, entry.entry_id)])

    @callback
    def _add(schedule: EntitySchedule) -> None:
        async_add_entities([NextExecutionSensor(manager, schedule), LastExecutionSensor(manager, schedule)])

    for schedule in manager.schedules.values():
        _add(schedule)
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_SCHEDULE_ADDED, _add))


class NextExecutionSensor(SchedulerEntity, SensorEntity):
    _attr_name = "Nächste Ausführung"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        return self.manager.next_execution(self.schedule)


class LastExecutionSensor(SchedulerEntity, SensorEntity):
    _attr_name = "Letzte Ausführung"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        return self.schedule.last_execution

    @property
    def extra_state_attributes(self):
        return {"result": self.schedule.last_result}


class CalendarStatusSensor(SensorEntity):
    """Zeigt den heutigen Kalenderstatus: normal / Feiertag / Urlaub."""

    _attr_has_entity_name = True
    _attr_translation_key = "calendar_status"
    _attr_icon = "mdi:calendar-star"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["normal", "holiday", "vacation"]

    def __init__(self, manager, entry_id: str) -> None:
        self.manager = manager
        self._attr_unique_id = f"{entry_id}_calendar_status"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> str:
        if self.manager.is_vacation():
            return "vacation"
        if self.manager.is_holiday():
            return "holiday"
        return "normal"

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "is_holiday": self.manager.is_holiday(),
            "holiday_name": self.manager.holiday_name(),
            "is_vacation": self.manager.is_vacation(),
            "land": self.manager.country,
            "bundesland": self.manager.subdivision,
            "bundesland_name": bundesland_name(self.manager.subdivision),
        }
