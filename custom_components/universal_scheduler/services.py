"""Dienste (Services) der Zeitschaltuhr für Automationen/Skripte."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
import homeassistant.helpers.config_validation as cv

from .const import DOMAIN, SERVICE_RELOAD, SERVICE_RUN_NOW, SERVICE_SET_ENABLED
from .manager import SchedulerManager


def _manager(hass: HomeAssistant) -> SchedulerManager | None:
    for manager in hass.data.get(DOMAIN, {}).values():
        return manager
    return None


def async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_RELOAD):
        return  # bereits registriert (Single-Instance)

    async def _set_enabled(call: ServiceCall) -> None:
        manager = _manager(hass)
        if manager:
            await manager.set_enabled(call.data["schedule_id"], call.data["enabled"])

    async def _run_now(call: ServiceCall) -> None:
        manager = _manager(hass)
        if manager:
            await manager.run_entry_now(call.data["schedule_id"], call.data.get("entry_id"))

    async def _reload(call: ServiceCall) -> None:
        manager = _manager(hass)
        if manager:
            manager.reload_calendar_config()
            manager.schedules = {s.schedule_id: s for s in await manager.store.load()}
            manager.notify()

    hass.services.async_register(
        DOMAIN, SERVICE_SET_ENABLED, _set_enabled,
        schema=vol.Schema({vol.Required("schedule_id"): cv.string, vol.Required("enabled"): cv.boolean}),
    )
    hass.services.async_register(
        DOMAIN, SERVICE_RUN_NOW, _run_now,
        schema=vol.Schema({vol.Required("schedule_id"): cv.string, vol.Optional("entry_id"): cv.string}),
    )
    hass.services.async_register(DOMAIN, SERVICE_RELOAD, _reload, schema=vol.Schema({}))
