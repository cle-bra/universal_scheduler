"""WebSocket-API für die Lovelace-Karten (Overview- und Entity-Card)."""

from __future__ import annotations

from datetime import date as date_cls
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .astro import sun_curve
from .const import CONF_CONDITION_ENTITIES, DOMAIN
from .manager import SchedulerManager
from .models import COMPARATOR_ALIASES, WEEKDAY_PRESETS
from .plz import bundesland_name

_LOGGER = logging.getLogger(__name__)


def _manager(hass: HomeAssistant) -> SchedulerManager | None:
    for manager in hass.data.get(DOMAIN, {}).values():
        return manager
    return None


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_list)
    websocket_api.async_register_command(hass, ws_save)
    websocket_api.async_register_command(hass, ws_delete)
    websocket_api.async_register_command(hass, ws_set_enabled)
    websocket_api.async_register_command(hass, ws_run_now)
    websocket_api.async_register_command(hass, ws_sun_path)
    websocket_api.async_register_command(hass, ws_set_vacations)


def _calendar_info(manager: SchedulerManager) -> dict[str, Any]:
    return {
        "land": manager.country,
        "bundesland": manager.subdivision,
        "bundesland_name": bundesland_name(manager.subdivision),
        "is_holiday": manager.is_holiday(),
        "holiday_name": manager.holiday_name(),
        "is_vacation": manager.is_vacation(),
    }


@websocket_api.websocket_command({vol.Required("type"): "universal_scheduler/list"})
@websocket_api.async_response
async def ws_list(hass, connection, msg):
    manager = _manager(hass)
    if manager is None:
        connection.send_error(msg["id"], "not_ready", "Integration nicht geladen")
        return
    connection.send_result(
        msg["id"],
        {
            "schedules": manager.schedules_as_list(),
            "presets": WEEKDAY_PRESETS,
            "comparators": sorted(set(COMPARATOR_ALIASES)),
            "condition_pool": manager.entry.options.get(CONF_CONDITION_ENTITIES, []),
            "calendar": _calendar_info(manager),
            "vacations": manager.vacations_as_list(),
        },
    )


@websocket_api.websocket_command(
    {vol.Required("type"): "universal_scheduler/save", vol.Required("schedule"): dict}
)
@websocket_api.async_response
async def ws_save(hass, connection, msg):
    manager = _manager(hass)
    if manager is None:
        connection.send_error(msg["id"], "not_ready", "Integration nicht geladen")
        return
    try:
        saved = await manager.upsert_schedule(msg["schedule"])
    except (ValueError, KeyError, TypeError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(msg["id"], {"schedule": saved.to_dict()})


@websocket_api.websocket_command(
    {vol.Required("type"): "universal_scheduler/delete", vol.Required("schedule_id"): str}
)
@websocket_api.async_response
async def ws_delete(hass, connection, msg):
    manager = _manager(hass)
    if manager is None:
        connection.send_error(msg["id"], "not_ready", "Integration nicht geladen")
        return
    await manager.delete_schedule(msg["schedule_id"])
    connection.send_result(msg["id"], {"deleted": msg["schedule_id"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "universal_scheduler/set_enabled",
        vol.Required("schedule_id"): str,
        vol.Required("enabled"): bool,
    }
)
@websocket_api.async_response
async def ws_set_enabled(hass, connection, msg):
    manager = _manager(hass)
    if manager is None:
        connection.send_error(msg["id"], "not_ready", "Integration nicht geladen")
        return
    await manager.set_enabled(msg["schedule_id"], msg["enabled"])
    connection.send_result(msg["id"], {"schedule_id": msg["schedule_id"], "enabled": msg["enabled"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "universal_scheduler/run_now",
        vol.Required("schedule_id"): str,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_run_now(hass, connection, msg):
    manager = _manager(hass)
    if manager is None:
        connection.send_error(msg["id"], "not_ready", "Integration nicht geladen")
        return
    await manager.run_entry_now(msg["schedule_id"], msg.get("entry_id"))
    connection.send_result(msg["id"], {"ran": msg["schedule_id"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "universal_scheduler/set_vacations",
        vol.Required("vacations"): [
            {vol.Required("start"): str, vol.Required("end"): str}
        ],
    }
)
@websocket_api.async_response
async def ws_set_vacations(hass, connection, msg):
    """Urlaubszeiträume (Datum + Uhrzeit) aus der Übersichtskarte speichern."""
    manager = _manager(hass)
    if manager is None:
        connection.send_error(msg["id"], "not_ready", "Integration nicht geladen")
        return
    try:
        vacations = await manager.set_vacations(msg["vacations"])
    except (ValueError, KeyError, TypeError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(
        msg["id"], {"vacations": vacations, "calendar": _calendar_info(manager)}
    )


@websocket_api.websocket_command(
    {vol.Required("type"): "universal_scheduler/sun_path", vol.Optional("date"): str}
)
@websocket_api.async_response
async def ws_sun_path(hass, connection, msg):
    """Sonnenverlauf (Elevationskurve + Sonnenzeiten) für die Astro-Grafik."""
    tz = dt_util.get_default_time_zone()
    try:
        day = date_cls.fromisoformat(msg["date"]) if msg.get("date") else dt_util.now().date()
    except ValueError:
        connection.send_error(msg["id"], "invalid_date", "Ungültiges Datum")
        return
    lat = hass.config.latitude
    lon = hass.config.longitude
    curve = await hass.async_add_executor_job(sun_curve, day, lat, lon, tz)
    now = dt_util.now()
    connection.send_result(
        msg["id"],
        {
            "date": day.isoformat(),
            "latitude": lat,
            "longitude": lon,
            "now_minutes": now.hour * 60 + now.minute,
            **curve,
        },
    )
