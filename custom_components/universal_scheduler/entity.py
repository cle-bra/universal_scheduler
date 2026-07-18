"""Shared scheduler entity (ein Gerät je Zeitplan)."""

from __future__ import annotations

from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, SIGNAL_SCHEDULE_REMOVED
from .manager import SchedulerManager
from .models import EntitySchedule


class SchedulerEntity(Entity):
    _attr_has_entity_name = True

    def __init__(self, manager: SchedulerManager, schedule: EntitySchedule) -> None:
        self.manager = manager
        self.schedule = schedule
        self._attr_unique_id = f"{schedule.schedule_id}_{self.__class__.__name__.lower()}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, schedule.schedule_id)},
            "name": schedule.name or schedule.entity_id,
            "manufacturer": "Universal Scheduler",
            "model": "Zeitplan",
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.add_listener(self.async_write_ha_state))
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_SCHEDULE_REMOVED, self._handle_removed)
        )

    def _handle_removed(self, schedule_id: str) -> None:
        if schedule_id == self.schedule.schedule_id:
            self.hass.async_create_task(self.async_remove(force_remove=True))
