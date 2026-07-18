"""Configuration and options flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig

from .const import (
    CONF_CONDITION_ENTITIES,
    CONF_COUNTRY,
    CONF_POSTAL_CODE,
    CONF_SUBDIVISION,
    CONF_VACATIONS,
    DOMAIN,
)
from .models import VacationPeriod
from .plz import normalize_plz, resolve_subdivision

# Nur im Formular genutzt (Freitext), nicht persistiert.
CONF_VACATIONS_TEXT = "vacations_text"
CONF_CONDITION_TEXT = "condition_entities_text"


def _parse_condition_entities(text: str) -> list[dict[str, str]]:
    """Freitext -> Liste erlaubter Bedingungs-Entitäten.

    Ein Eintrag pro Zeile: ``entity_id = Label @ Raum`` (Label und Raum optional).
    """
    out: list[dict[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        area = ""
        if "@" in line:
            line, area = line.rsplit("@", 1)
        label = ""
        if "=" in line:
            line, label = line.split("=", 1)
        entity_id = line.strip()
        if "." not in entity_id:
            continue  # keine gültige entity_id
        out.append({"entity_id": entity_id, "label": label.strip(), "area": area.strip()})
    return out


def _condition_entities_to_text(items: list[dict[str, str]]) -> str:
    lines = []
    for it in items:
        s = it.get("entity_id", "")
        if it.get("label"):
            s += f" = {it['label']}"
        if it.get("area"):
            s += f" @ {it['area']}"
        lines.append(s)
    return "\n".join(lines)


def _parse_vacations(text: str) -> tuple[list[dict[str, str]], str | None]:
    """Freitext -> Liste von {start, end}. Ein Zeitraum pro Zeile.

    Erlaubt: "2026-07-20..2026-08-03" oder ein einzelnes Datum "2026-12-24".
    """
    periods: list[dict[str, str]] = []
    for line in text.replace(",", "\n").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.replace("..", "\n").splitlines() if p.strip()]
        start = parts[0]
        end = parts[1] if len(parts) > 1 else parts[0]
        try:
            VacationPeriod(start=start, end=end)  # validiert Format + Reihenfolge
        except ValueError:
            return [], "invalid_vacation"
        periods.append({"start": start, "end": end})
    return periods, None


def _vacations_to_text(vacations: list[dict[str, str]]) -> str:
    lines = []
    for item in vacations:
        start, end = item.get("start", ""), item.get("end", "")
        lines.append(start if start == end else f"{start}..{end}")
    return "\n".join(lines)


class UniversalSchedulerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="Gebäude-Zeitschaltuhr", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> "OptionsFlowHandler":
        return OptionsFlowHandler()


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Land, Bundesland und Urlaubszeiträume pflegen."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        current = self.config_entry.options

        if user_input is not None:
            raw_plz = user_input.get(CONF_POSTAL_CODE, "").strip()
            plz = normalize_plz(raw_plz)
            if raw_plz and plz is None:
                errors[CONF_POSTAL_CODE] = "invalid_plz"

            vacations, error = _parse_vacations(user_input.get(CONF_VACATIONS_TEXT, ""))
            if error:
                errors["base"] = error

            if not errors:
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_COUNTRY: user_input.get(CONF_COUNTRY, "").strip().upper(),
                        CONF_POSTAL_CODE: plz or "",
                        CONF_SUBDIVISION: user_input.get(CONF_SUBDIVISION, "").strip().upper(),
                        CONF_VACATIONS: vacations,
                        CONF_CONDITION_ENTITIES: _parse_condition_entities(
                            user_input.get(CONF_CONDITION_TEXT, "")
                        ),
                    },
                )

        schema = vol.Schema(
            {
                vol.Optional(CONF_COUNTRY, default=current.get(CONF_COUNTRY, "DE")): str,
                vol.Optional(CONF_POSTAL_CODE, default=current.get(CONF_POSTAL_CODE, "")): str,
                vol.Optional(CONF_SUBDIVISION, default=current.get(CONF_SUBDIVISION, "")): str,
                vol.Optional(
                    CONF_VACATIONS_TEXT,
                    default=_vacations_to_text(current.get(CONF_VACATIONS, [])),
                ): TextSelector(TextSelectorConfig(multiline=True)),
                vol.Optional(
                    CONF_CONDITION_TEXT,
                    default=_condition_entities_to_text(current.get(CONF_CONDITION_ENTITIES, [])),
                ): TextSelector(TextSelectorConfig(multiline=True)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
