"""Storage for entity schedules (with migration from the old format)."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import STORAGE_KEY, STORAGE_VERSION
from .migration import migrate_v1_to_v2
from .models import EntitySchedule


class _SchedulerStoreBackend(Store):
    """Store mit Migration vom funktions-zentrierten Format (v1) auf v2."""

    async def _async_migrate_func(self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]):
        if old_major_version < 2:
            return migrate_v1_to_v2(old_data)
        return old_data


class SchedulerStore:
    def __init__(self, hass: HomeAssistant) -> None:
        self._store = _SchedulerStoreBackend(hass, STORAGE_VERSION, STORAGE_KEY)

    async def load(self) -> list[EntitySchedule]:
        data = await self._store.async_load() or {}
        # Defensive: falls doch noch altes Format ankommt.
        if "functions" in data and "schedules" not in data:
            data = migrate_v1_to_v2(data)
        return [EntitySchedule.from_dict(item) for item in data.get("schedules", [])]

    async def save(self, schedules: list[EntitySchedule]) -> None:
        await self._store.async_save({"schedules": [item.to_dict() for item in schedules]})
