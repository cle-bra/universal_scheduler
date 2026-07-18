"""Enable switch je Zeitplan."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_SCHEDULE_ADDED
from .entity import SchedulerEntity
from .models import EntitySchedule


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    manager = hass.data[DOMAIN][entry.entry_id]

    @callback
    def _add(schedule: EntitySchedule) -> None:
        async_add_entities([ScheduleSwitch(manager, schedule)])

    for schedule in manager.schedules.values():
        _add(schedule)
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_SCHEDULE_ADDED, _add))


class ScheduleSwitch(SchedulerEntity, SwitchEntity):
    _attr_name = "Aktiv"

    @property
    def is_on(self) -> bool:
        return self.schedule.enabled

    async def async_turn_on(self, **kwargs) -> None:
        await self.manager.set_enabled(self.schedule.schedule_id, True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.manager.set_enabled(self.schedule.schedule_id, False)
