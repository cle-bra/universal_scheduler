"""Gebäude-Zeitschaltuhr integration."""

from __future__ import annotations

import os

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import CARD_FILENAME, CARD_URL, CARD_VERSION, DOMAIN, PLATFORMS
from .manager import SchedulerManager
from .services import async_register_services
from .websocket_api import async_register as async_register_ws


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Gebündelte Lovelace-Karte ausliefern und automatisch laden (nur einmal)."""
    flag = f"{DOMAIN}_card_registered"
    if hass.data.get(flag):
        return
    card_path = os.path.join(os.path.dirname(__file__), "frontend", CARD_FILENAME)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, card_path, cache_headers=False)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={CARD_VERSION}")
    hass.data[flag] = True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    manager = SchedulerManager(hass, entry)
    await manager.async_start()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = manager
    entry.async_on_unload(entry.add_update_listener(_async_update_options))
    async_register_ws(hass)
    async_register_services(hass)
    await _async_register_card(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Feiertags-/Urlaubskonfiguration nach Änderung der Options neu laden."""
    manager: SchedulerManager = hass.data[DOMAIN][entry.entry_id]
    manager.reload_calendar_config()
    manager.notify()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    manager: SchedulerManager = hass.data[DOMAIN][entry.entry_id]
    await manager.async_stop()
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded

